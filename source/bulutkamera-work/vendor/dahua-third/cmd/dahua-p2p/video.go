package main

import (
	"context"
	"crypto/subtle"
	"errors"
	"fmt"
	"io"
	"net"
	"net/http"
	"net/url"
	"strconv"
	"strings"
	"time"

	"github.com/bluenviron/gortsplib/v5"
	"github.com/bluenviron/gortsplib/v5/pkg/base"
	"github.com/bluenviron/gortsplib/v5/pkg/description"
	"github.com/bluenviron/gortsplib/v5/pkg/format"
	"github.com/bluenviron/gortsplib/v5/pkg/format/rtph264"
	"github.com/bluenviron/gortsplib/v5/pkg/format/rtph265"
	"github.com/bluenviron/mediacommon/v2/pkg/codecs/h264"
	"github.com/bluenviron/mediacommon/v2/pkg/codecs/h265"
	"github.com/bluenviron/mediacommon/v2/pkg/formats/mpegts"
	tscodecs "github.com/bluenviron/mediacommon/v2/pkg/formats/mpegts/codecs"
	"github.com/pion/rtp"
)

const videoPort = 18081
const maxVideoAU = 4 << 20
const videoQueueLength = 4

type videoFrame struct {
	nalus [][]byte
	pts int64
}

type videoMux struct {
	hevc bool
	vps, sps, pps []byte
	started bool
	origin int64
	h264DTS *h264.DTSExtractor
	h265DTS *h265.DTSExtractor
	track *mpegts.Track
	writer *mpegts.Writer
}

func newVideoMux(out io.Writer, hevc bool, vps, sps, pps []byte) (*videoMux,error) {
	track := &mpegts.Track{Codec: &tscodecs.H264{}}
	if hevc { track.Codec=&tscodecs.H265{} }
	w:=&mpegts.Writer{W:out, Tracks:[]*mpegts.Track{track}}
	if err:=w.Initialize();err!=nil {return nil,err}
	return &videoMux{hevc:hevc,vps:vps,sps:sps,pps:pps,track:track,writer:w},nil
}

// Write parameter sets before every random-access unit. Never publish
// an undecodable delta frame or start before codec initialization data.
func (m *videoMux) write(frame videoFrame) (bool,error) {
	var payload [][]byte
	vcl:=false
	for _,n:=range frame.nalus {
		if len(n)==0 || (m.hevc && len(n)<2) {continue}
		if m.hevc {
			typ:=(n[0]>>1)&63
			switch typ {
			case 32: m.vps=n;continue
			case 33: m.sps=n;continue
			case 34: m.pps=n;continue
			case 35: continue
			}
			if typ<=31 {vcl=true}
		} else {
			typ:=n[0]&31
			switch typ {
			case 7: m.sps=n;continue
			case 8: m.pps=n;continue
			case 9: continue
			}
			if typ>=1 && typ<=5 {vcl=true}
		}
		payload=append(payload,n)
	}
	if !vcl {return false,nil}
	key:=false
	if m.hevc {key=h265.IsRandomAccess(payload)} else {key=h264.IsRandomAccess(payload)}
	if !m.started && !key {return false,nil}
	if key {
		if len(m.sps)==0 || len(m.pps)==0 || (m.hevc && len(m.vps)==0) {return false,nil}
		params:=[][]byte{m.sps,m.pps}
		if m.hevc {params=[][]byte{m.vps,m.sps,m.pps}}
		payload=append(params,payload...)
	}
	if !m.started {
		m.origin=frame.pts
		if m.hevc {m.h265DTS=&h265.DTSExtractor{};m.h265DTS.Initialize()} else {
			m.h264DTS=&h264.DTSExtractor{};m.h264DTS.Initialize()
		}
		m.started=true
	}
	// RTP clock is 90 kHz for both codecs. Derive DTS instead of assuming
	// PTS==DTS (B pictures may be transmitted out of display order).
	pts:=frame.pts-m.origin+90000
	if m.hevc {
		dts,err:=m.h265DTS.Extract(payload,pts)
		if err!=nil {return false,err}
		return true,m.writer.WriteH265(m.track,pts,dts,payload)
	}
	dts,err:=m.h264DTS.Extract(payload,pts)
	if err!=nil {return false,err}
	return true,m.writer.WriteH264(m.track,pts,dts,payload)
}

func validVideoToken(token string) bool {
	if len(token)!=64 {return false}
	for _,r:=range token {if !strings.ContainsRune("0123456789abcdef",r) {return false}}
	return true
}

func videoRequest(r *http.Request,cfg androidConfig) (int,int,int,int) {
	if r.Method!=http.MethodGet || r.URL.Path!="/video.ts" {return 0,0,0,http.StatusNotFound}
	if !validVideoToken(cfg.VideoToken) || subtle.ConstantTimeCompare([]byte(r.Header.Get("X-BK-Video")),[]byte(cfg.VideoToken))!=1 {
		return 0,0,0,http.StatusUnauthorized
	}
	q:=r.URL.Query()
	if len(q)!=3 || len(q["port"])!=1 || len(q["channel"])!=1 || len(q["subtype"])!=1 {
		return 0,0,0,http.StatusBadRequest
	}
	port,e1:=strconv.Atoi(q.Get("port"))
	channel,e2:=strconv.Atoi(q.Get("channel"))
	sub,e3:=strconv.Atoi(q.Get("subtype"))
	if e1!=nil || e2!=nil || e3!=nil || port<1554 || port>=1554+cfg.Streams || channel<1 || channel>256 || sub<0 || sub>1 {
		return 0,0,0,http.StatusBadRequest
	}
	return port,channel,sub,0
}

func videoStatus(res *base.Response) int {
	if res!=nil {
		switch res.StatusCode {
		case base.StatusUnauthorized: return http.StatusUnauthorized
		case base.StatusForbidden: return http.StatusForbidden
		}
	}
	return http.StatusBadGateway
}

func copyVideoAU(au [][]byte) ([][]byte,error) {
	size:=0
	for _,n:=range au {size+=len(n);if size>maxVideoAU {return nil,errors.New("oversized access unit")}}
	out:=make([][]byte,len(au))
	for i,n:=range au {out[i]=append([]byte(nil),n...)}
	return out,nil
}

// The HTTP endpoint is private to the Android process via a randomized
// capability. Device access still uses the real RTSP credentials and
// upstream Digest authentication. No URL/credentials are accepted from HTTP.
func videoHandler(cfg androidConfig) http.Handler {
	slots:=make(chan struct{},cfg.Streams)
	return http.HandlerFunc(func(w http.ResponseWriter,r *http.Request) {
		port,channel,sub,status:=videoRequest(r,cfg)
		if status!=0 {http.Error(w,http.StatusText(status),status);return}
		select {case slots<-struct{}{}:defer func(){<-slots}();default:http.Error(w,"stream capacity",http.StatusServiceUnavailable);return}
		serveVideo(w,r,cfg,port,channel,sub)
	})
}

type boundedChunkWriter struct {
	w http.ResponseWriter
	started bool
}
func (b *boundedChunkWriter) Write(p []byte) (int,error) {
	rc:=http.NewResponseController(b.w)
	if err:=rc.SetWriteDeadline(time.Now().Add(8*time.Second));err!=nil {return 0,err}
	b.started=true
	return b.w.Write(p)
}

func serveVideo(w http.ResponseWriter,r *http.Request,cfg androidConfig,port,channel,sub int) {
	addr:=net.JoinHostPort("127.0.0.1",strconv.Itoa(port))
	u,err:=base.ParseURL((&url.URL{Scheme:"rtsp",Host:addr,User:url.UserPassword(cfg.Username,cfg.Password),
		Path:"/cam/realmonitor",RawQuery:fmt.Sprintf("channel=%d&subtype=%d",channel,sub)}).String())
	if err!=nil {http.Error(w,"RTSP configuration",http.StatusBadGateway);return}
	tcp:=gortsplib.ProtocolTCP
	c:=&gortsplib.Client{Scheme:u.Scheme,Host:u.Host,Protocol:&tcp,ReadTimeout:25*time.Second,WriteTimeout:8*time.Second,
		DialContext:func(ctx context.Context,network,target string)(net.Conn,error){
			// Never follow an RTSP redirect to an unrelated host/port.
			if target!=addr {return nil,errors.New("RTSP redirect outside local tunnel")}
			return (&net.Dialer{Timeout:8*time.Second}).DialContext(ctx,"tcp4",addr)
		},
	}
	if err=c.Start();err!=nil {http.Error(w,"RTSP start failed",http.StatusBadGateway);return}
	// Close is idempotent in gortsplib; cancel the RTSP session even during
	// DESCRIBE/SETUP, and ensure its TEARDOWN/connection cleanup on return.
	done:=make(chan struct{})
	go func(){select{case <-r.Context().Done():c.Close();case <-done:}}()
	defer func(){close(done);c.Close()}()
	desc,res,err:=c.Describe(u)
	if err!=nil {http.Error(w,"RTSP DESCRIBE failed",videoStatus(res));return}

	var media *description.Media
	var selected format.Format
	var decode func(*rtp.Packet)([][]byte,error)
	var hevc bool
	var vps,sps,pps []byte
	// Select one video track; no additional audio/backchannel realms.
	var avc *format.H264
	var hvc *format.H265
	if media=desc.FindFormat(&avc);media!=nil {
		selected=avc;sps=avc.SPS;pps=avc.PPS
		var d *rtph264.Decoder
		d,err=avc.CreateDecoder()
		if err==nil {decode=d.Decode}
	} else if media=desc.FindFormat(&hvc);media!=nil {
		hevc=true;selected=hvc;vps=hvc.VPS;sps=hvc.SPS;pps=hvc.PPS
		var d *rtph265.Decoder
		d,err=hvc.CreateDecoder()
		if err==nil {decode=d.Decode}
	}
	if media==nil || decode==nil {http.Error(w,"unsupported video track",http.StatusUnsupportedMediaType);return}
	if res,err=c.Setup(desc.BaseURL,media,0,0);err!=nil {http.Error(w,"RTSP SETUP failed",videoStatus(res));return}

	frames:=make(chan videoFrame,videoQueueLength)
	fault:=make(chan struct{},1)
	c.OnPacketRTP(media,selected,func(pkt *rtp.Packet){
		pts,ok:=c.PacketPTS(media,pkt)
		au,err:=decode(pkt)
		if err!=nil || !ok || len(au)==0 {return}
		copied,err:=copyVideoAU(au)
		if err!=nil {select{case fault<-struct{}{}:default:};return}
		select{case frames<-videoFrame{copied,pts}:default:select{case fault<-struct{}{}:default:}}
	})
	if res,err=c.Play(nil);err!=nil {http.Error(w,"RTSP PLAY failed",videoStatus(res));return}
	exited:=make(chan struct{})
	go func(){_ =c.Wait();close(exited)}()
	w.Header().Set("Content-Type","video/mp2t")
	w.Header().Set("Cache-Control","no-store")
	w.Header().Set("X-Content-Type-Options","nosniff")
	out:=&boundedChunkWriter{w:w}
	mux,err:=newVideoMux(out,hevc,vps,sps,pps)
	if err!=nil {http.Error(w,"video mux failed",http.StatusBadGateway);return}
	timeout:=time.NewTimer(25*time.Second)
	defer timeout.Stop()
	fail:=func(){if !out.started {http.Error(w,"RTSP video unavailable",http.StatusGatewayTimeout)}}
	for {
		select {
		case <-r.Context().Done():return
		case <-exited:fail();return
		case <-fault:fail();return
		case <-timeout.C:fail();return
		case frame:=<-frames:
			wrote,err:=mux.write(frame)
			if err!=nil {fail();return}
			if wrote {
				if err=http.NewResponseController(w).Flush();err!=nil {return}
				if !timeout.Stop(){select{case <-timeout.C:default:}}
				timeout.Reset(20*time.Second)
			}
		}
	}
}
