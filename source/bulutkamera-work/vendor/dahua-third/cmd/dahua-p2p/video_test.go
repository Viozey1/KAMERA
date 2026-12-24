package main

import (
	"bytes"
	"context"
	"io"
	"net"
	"net/http"
	"net/http/httptest"
	"os/exec"
	"strings"
	"testing"
	"time"

	"github.com/bluenviron/gortsplib/v5"
	"github.com/bluenviron/gortsplib/v5/pkg/auth"
	"github.com/bluenviron/gortsplib/v5/pkg/base"
	"github.com/bluenviron/gortsplib/v5/pkg/description"
	"github.com/bluenviron/gortsplib/v5/pkg/format"
	"github.com/bluenviron/gortsplib/v5/pkg/format/rtph264"
	"github.com/bluenviron/gortsplib/v5/pkg/format/rtph265"
	"github.com/bluenviron/gortsplib/v5/pkg/liberrors"
	"github.com/bluenviron/mediacommon/v2/pkg/codecs/h264"
	"github.com/pion/rtp"
)

func testVideoConfig() androidConfig {
	return androidConfig{Username:"synthetic-user",Password:"synthetic-test-password",Streams:1,VideoToken:strings.Repeat("a",64)}
}
func videoTestRequest(url string,cfg androidConfig) *http.Request {
	r,_:=http.NewRequest("GET",url+"/video.ts?port=1554&channel=4&subtype=1",nil)
	r.Header.Set("X-BK-Video",cfg.VideoToken)
	return r
}
func TestVideoEndpointAuthorizationAndBounds(t *testing.T) {
	cfg:=testVideoConfig()
	for _,tc:=range []struct{query,token string;status int}{
		{"port=1554&channel=4&subtype=1",cfg.VideoToken,0},
		{"port=1554&channel=4&subtype=1","",401},
		{"port=18080&channel=4&subtype=1",cfg.VideoToken,400},
		{"port=1554&channel=0&subtype=1",cfg.VideoToken,400},
		{"port=1554&channel=4&subtype=2",cfg.VideoToken,400},
		{"port=1554&channel=4&subtype=1&host=other",cfg.VideoToken,400},
	}{
		r:=httptest.NewRequest("GET","/video.ts?"+tc.query,nil);r.Header.Set("X-BK-Video",tc.token)
		_,_,_,status:=videoRequest(r,cfg)
		if status!=tc.status {t.Fatalf("status %d want %d",status,tc.status)}
	}
}
func TestVideoMuxWaitsForKeyframeAndParameterSets(t *testing.T) {
	for _,hevc:=range []bool{false,true}{
		var out bytes.Buffer
		m,err:=newVideoMux(&out,hevc,nil,nil,nil);if err!=nil {t.Fatal(err)}
		n:=[]byte{0x65,0x80};if hevc {n=[]byte{0x26,1,0x80}}
		wrote,err:=m.write(videoFrame{nalus:[][]byte{n},pts:0})
		if wrote || err!=nil || out.Len()!=0 {t.Fatal("published uninitialized stream")}
	}
}

type videoFixtureServer struct{stream *gortsplib.ServerStream}
func (s *videoFixtureServer) OnDescribe(c *gortsplib.ServerHandlerOnDescribeCtx)(*base.Response,*gortsplib.ServerStream,error){
	if !c.Conn.VerifyCredentials(c.Request,"synthetic-user","synthetic-test-password"){
		return &base.Response{StatusCode:base.StatusUnauthorized},nil,liberrors.ErrServerAuth{}
	}
	return &base.Response{StatusCode:base.StatusOK},s.stream,nil
}
func (s *videoFixtureServer) OnSetup(c *gortsplib.ServerHandlerOnSetupCtx)(*base.Response,*gortsplib.ServerStream,error){
	if !c.Conn.VerifyCredentials(c.Request,"synthetic-user","synthetic-test-password"){
		return &base.Response{StatusCode:base.StatusUnauthorized},nil,liberrors.ErrServerAuth{}
	}
	return &base.Response{StatusCode:base.StatusOK},s.stream,nil
}
func (s *videoFixtureServer) OnPlay(_ *gortsplib.ServerHandlerOnPlayCtx)(*base.Response,error){
	return &base.Response{StatusCode:base.StatusOK},nil
}

// Actual software-encoded video -> fragmented RTP -> Digest-protected RTSP
// -> native HTTP MPEG-TS -> FFmpeg decoder. No external camera or secrets.
func TestVideoDigestRTSPToDecodableTS(t *testing.T) {
	if _,err:=exec.LookPath("ffmpeg");err!=nil {t.Fatal("ffmpeg required for video integration tests")}
	for _,tc:=range []struct{codec,encoder,format string;hevc bool}{
		{"h264","libx264","h264",false},{"hevc","libx265","hevc",true},
	}{
		t.Run(tc.codec,func(t *testing.T){
			ctx,cancel:=context.WithTimeout(context.Background(),45*time.Second);defer cancel()
			args:=[]string{"-hide_banner","-loglevel","error","-f","lavfi","-i","testsrc2=size=160x120:rate=10","-frames:v","1","-c:v",tc.encoder,"-threads","1","-preset","ultrafast"}
			if tc.hevc {args=append(args,"-x265-params","pools=1:frame-threads=1:keyint=1:log-level=error")}else{args=append(args,"-x264-params","keyint=1")}
			args=append(args,"-f",tc.format,"pipe:1")
			raw,err:=exec.CommandContext(ctx,"ffmpeg",args...).Output();if err!=nil {t.Fatal("encode video fixture:",err)}
			var au h264.AnnexB
			if err=au.Unmarshal(raw);err!=nil {t.Fatal(err)}
			var f format.Format
			var encode func([][]byte)([]*rtp.Packet,error)
			if tc.hevc {
				h:=&format.H265{PayloadTyp:96}
				for _,n:=range au {if len(n)>1{switch (n[0]>>1)&63{case 32:h.VPS=n;case 33:h.SPS=n;case 34:h.PPS=n}}}
				f=h;e:=&rtph265.Encoder{PayloadType:96,PayloadMaxSize:300};if err=e.Init();err!=nil{t.Fatal(err)};encode=e.Encode
			}else{
				h:=&format.H264{PayloadTyp:96,PacketizationMode:1}
				for _,n:=range au {if len(n)>0{switch n[0]&31{case 7:h.SPS=n;case 8:h.PPS=n}}}
				f=h;e:=&rtph264.Encoder{PayloadType:96,PayloadMaxSize:300,PacketizationMode:1};if err=e.Init();err!=nil{t.Fatal(err)};encode=e.Encode
			}
			// Pin only the test listener to the same loopback port used in Android.
			l,err:=net.Listen("tcp4","127.0.0.1:1554");if err!=nil{t.Fatal(err)}
			defer l.Close()
			h:=&videoFixtureServer{}
			server:=&gortsplib.Server{Handler:h,RTSPAddress:l.Addr().String(),AuthMethods:[]auth.VerifyMethod{auth.VerifyMethodDigestMD5},
				Listen:func(string,string)(net.Listener,error){return l,nil}}
			if err=server.Start();err!=nil{t.Fatal(err)};defer server.Close()
			media:=&description.Media{Type:description.MediaTypeVideo,Formats:[]format.Format{f}}
			h.stream=&gortsplib.ServerStream{Server:server,Desc:&description.Session{Medias:[]*description.Media{media}}}
			if err=h.stream.Initialize();err!=nil{t.Fatal(err)};defer h.stream.Close()
			writerCtx,stop:=context.WithCancel(ctx)
			writerDone:=make(chan struct{})
			go func(){
				defer close(writerDone)
				ticker:=time.NewTicker(100*time.Millisecond);defer ticker.Stop()
				var ts uint32
				for {select {case <-writerCtx.Done():return;case <-ticker.C:
					packets,e:=encode(au);if e!=nil{return}
					for _,p:=range packets{p.Timestamp=ts;_ = h.stream.WritePacketRTP(media,p)}
					ts+=9000
				}}
			}()
			defer func(){stop();<-writerDone}()
			cfg:=testVideoConfig()
			bad:=cfg;bad.Password="wrong-test-password"
			badHTTP:=httptest.NewServer(videoHandler(bad))
			req:=videoTestRequest(badHTTP.URL,bad).WithContext(ctx)
			resp,err:=http.DefaultClient.Do(req);if err!=nil{badHTTP.Close();t.Fatal(err)}
			resp.Body.Close();badHTTP.Close()
			if resp.StatusCode!=http.StatusUnauthorized{t.Fatalf("upstream denial returned %d",resp.StatusCode)}
			httpServer:=httptest.NewServer(videoHandler(cfg));defer httpServer.Close()
			req=videoTestRequest(httpServer.URL,cfg).WithContext(ctx)
			resp,err=http.DefaultClient.Do(req);if err!=nil{t.Fatal(err)}
			defer resp.Body.Close()
			if resp.StatusCode!=200{t.Fatalf("video returned HTTP %d",resp.StatusCode)}
			buf:=make([]byte,188*100)
			if _,err=io.ReadFull(resp.Body,buf);err!=nil{t.Fatal("read MPEG-TS:",err)}
			resp.Body.Close()
			probe:=exec.CommandContext(ctx,"ffprobe","-v","error","-f","mpegts","-select_streams","v:0","-show_entries","stream=codec_name","-of","default=nw=1:nk=1","pipe:0")
			probe.Stdin=bytes.NewReader(buf);out,err:=probe.Output()
			if err!=nil || !strings.Contains(string(out),tc.codec){t.Fatalf("codec %s: %s %v",tc.codec,out,err)}
			decode:=exec.CommandContext(ctx,"ffmpeg","-v","error","-f","mpegts","-i","pipe:0","-frames:v","1","-f","rawvideo","-pix_fmt","yuv420p","pipe:1")
			decode.Stdin=bytes.NewReader(buf)
			pixels,err:=decode.Output();if err!=nil || len(pixels)!=160*120*3/2{t.Fatalf("decoded pixels=%d: %v",len(pixels),err)}
		})
	}
}
