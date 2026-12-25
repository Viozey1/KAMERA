package com.bulut.kamera;

import java.io.ByteArrayOutputStream;
import java.io.DataInputStream;
import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.net.Socket;
import java.net.SocketTimeoutException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.Locale;
import java.util.concurrent.TimeUnit;

/*
 * DVR2 message framing and digest interoperability adapted from
 * https://github.com/wojciehm/open-dahua-h5a/blob/main/open_dahua/protocol.py
 * Copyright (c) 2026 Wojciech Marusiak
 * MIT License: Permission is hereby granted, free of charge, to any person
 * obtaining a copy of this software and associated documentation files (the
 * "Software"), to deal in the Software without restriction, including without
 * limitation the rights to use, copy, modify, merge, publish, distribute,
 * sublicense, and/or sell copies of the Software, and to permit persons to
 * whom the Software is furnished to do so, subject to the following conditions:
 * The above copyright notice and this permission notice shall be included in
 * all copies or substantial portions of the Software.
 * THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
 * IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
 * FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
 * AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
 * LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
 * OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN
 * THE SOFTWARE.
 */

/** Read-only channel metadata over the existing unified P2P loopback tunnel.
 * No discovery, relay, device settings, streaming or credential persistence.
 */
final class DahuaPrivateChannelQuery {
    private static final int HEADER = 32, MAX = 256 * 1024, MAX_FRAMES = 64;
    private static final int PRIVATE_LOOPBACK_PORT = 13777;
    private static final String BASE62 = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz";

    static final class Denied extends IOException {
        Denied() { super("AUTHORIZATION_DENIED: Dahua cihaz oturumu reddedildi"); }
    }

    static String query(String username, String password) throws IOException {
        return queryAtLoopback(PRIVATE_LOOPBACK_PORT, username, password);
    }

    // Package-private so tests can use an isolated local mock.
    static String queryAtLoopback(int port, String username, String password) throws IOException {
        if (username.isEmpty() || password.isEmpty() || username.contains("&&") ||
                username.indexOf(0) >= 0 || username.length() > 256)
            throw new Denied();
        long deadline = System.nanoTime() + TimeUnit.SECONDS.toNanos(15);
        try (Socket socket = new Socket()) {
            socket.connect(new InetSocketAddress("127.0.0.1", port), remaining(deadline));
            socket.setTcpNoDelay(true);
            DataInputStream in = new DataInputStream(socket.getInputStream());
            OutputStream out = socket.getOutputStream();
            send(out, loginHeader(false, 0), new byte[0]);
            Frame challenge = read(socket, in, deadline);
            if (challenge.header[0] != (byte)0xb0) throw new IOException("Dahua cihaz sorgusu: desteklenmeyen yanıt");
            String realm = "", random = "";
            for (String line : new String(challenge.body, StandardCharsets.UTF_8).split("\\r?\\n")) {
                if (line.startsWith("Realm:")) realm = line.substring(6).trim();
                else if (line.startsWith("Random:")) random = line.substring(7).trim();
            }
            if (realm.isEmpty() || random.isEmpty() || realm.length() > 1024 || random.length() > 1024)
                throw new IOException("Dahua cihaz sorgusu: geçersiz kimlik doğrulama isteği");
            byte[] response = (username + "&&" + digest(username, password, realm, random))
                    .getBytes(StandardCharsets.UTF_8);
            send(out, loginHeader(true, response.length), response);
            Frame login = read(socket, in, deadline);
            if (login.header[0] != (byte)0xb0 || login.header[8] != 0 || getInt(login.header,16) == 0)
                throw new Denied();
            int session = getInt(login.header,16);
            try {
                // Fixed read-only method; callers cannot supply arbitrary RPCs.
                return rpc(socket, in, out, deadline, session, 256,
                        "configManager.getConfig", "{\"name\":\"ChannelTitle\"}");
            } finally {
                // Logout is best effort. Closing the socket also releases the session.
                try { sendRpc(out, session, 512, "global.logout", "null"); } catch (IOException ignored) {}
            }
        }
    }

    private static int remaining(long deadline) throws SocketTimeoutException {
        long ms = TimeUnit.NANOSECONDS.toMillis(deadline - System.nanoTime());
        if (ms <= 0) throw new SocketTimeoutException("Dahua cihaz sorgusu zaman aşımı");
        return (int)Math.min(ms + 1, 5000);
    }

    private static byte[] loginHeader(boolean second, int len) {
        byte[] h = new byte[HEADER];
        h[0]=(byte)0xa0; h[1]=5; h[3]=0x60;
        putInt(h,4,len);
        h[24]=1; h[25]=2; h[27]=(byte)(second ? 8 : 1);
        h[28]=(byte)(second ? 0 : 0x3c); h[30]=(byte)0xa1; h[31]=(byte)0xaa;
        return h;
    }

    private static String digest(String username, String password, String realm, String random) {
        byte[] raw = md5(password);
        StringBuilder shortHash = new StringBuilder(8);
        for (int i=0; i<16; i+=2)
            shortHash.append(BASE62.charAt(((raw[i]&255)+(raw[i+1]&255))%62));
        return hex(md5(username+":"+random+":"+hex(md5(username+":"+realm+":"+password))))
                + hex(md5(username+":"+random+":"+shortHash));
    }
    private static byte[] md5(String s) {
        try { return MessageDigest.getInstance("MD5").digest(s.getBytes(StandardCharsets.UTF_8)); }
        catch (NoSuchAlgorithmException e) { throw new IllegalStateException("MD5 unavailable"); }
    }
    private static String hex(byte[] b) {
        StringBuilder s = new StringBuilder(32);
        for (byte v : b) s.append(String.format(Locale.ROOT, "%02X", v&255));
        return s.toString();
    }
    private static int getInt(byte[] a,int off) {
        return ByteBuffer.wrap(a).order(ByteOrder.LITTLE_ENDIAN).getInt(off);
    }
    private static void putInt(byte[] a,int off,int value) {
        ByteBuffer.wrap(a).order(ByteOrder.LITTLE_ENDIAN).putInt(off,value);
    }
    private static void send(OutputStream out,byte[] head,byte[] body) throws IOException {
        out.write(head); out.write(body); out.flush();
    }
    private static byte[] readBytes(Socket socket,DataInputStream in,long deadline,int length) throws IOException {
        if (length < 0 || length > MAX) throw new IOException("Dahua cihaz sorgusu: paket boyutu geçersiz");
        byte[] result = new byte[length];
        int offset=0;
        while(offset<length) {
            socket.setSoTimeout(remaining(deadline));
            int n=in.read(result,offset,length-offset);
            if(n<0) throw new IOException("Dahua cihaz sorgusu: bağlantı kapandı");
            if(n>0) offset+=n;
        }
        return result;
    }
    private static Frame read(Socket socket,DataInputStream in,long deadline) throws IOException {
        byte[] h=readBytes(socket,in,deadline,HEADER);
        return new Frame(h,readBytes(socket,in,deadline,getInt(h,4)));
    }
    private static final class Frame {
        final byte[] header,body;
        Frame(byte[] h,byte[] b){header=h;body=b;}
    }
    private static void sendRpc(OutputStream out,int session,int id,String method,String params) throws IOException {
        byte[] b=("{\"method\":\""+method+"\",\"params\":"+params+",\"id\":"+id+
                ",\"session\":"+Long.toString(session & 0xffffffffL)+"}\n\u0000").getBytes(StandardCharsets.UTF_8);
        byte[] h=new byte[HEADER];h[0]=(byte)0xf6;
        putInt(h,4,b.length);putInt(h,8,id);putInt(h,16,b.length);putInt(h,24,session);
        send(out,h,b);
    }
    private static String rpc(Socket socket,DataInputStream in,OutputStream out,long deadline,
                              int session,int id,String method,String params) throws IOException {
        sendRpc(out,session,id,method,params);
        ByteArrayOutputStream joined=new ByteArrayOutputStream();
        int total=-1;
        for(int i=0;i<MAX_FRAMES;i++) {
            Frame f=read(socket,in,deadline);
            if(f.header[0]!=(byte)0xf6||getInt(f.header,8)!=id)continue;
            int declared=getInt(f.header,16);
            if(declared<0||declared>MAX)throw new IOException("Dahua cihaz sorgusu: geçersiz yanıt boyutu");
            if(total<0)total=Math.max(declared,f.body.length);
            else if(declared!=0&&declared!=total)throw new IOException("Dahua cihaz sorgusu: tutarsız yanıt");
            if(total<=0||f.body.length>total-joined.size())throw new IOException("Dahua cihaz sorgusu: geçersiz paket");
            joined.write(f.body,0,f.body.length);
            if(joined.size()==total) {
                byte[] b=joined.toByteArray();int n=b.length;
                while(n>0&&(b[n-1]==0||b[n-1]=='\n'||b[n-1]=='\r'))n--;
                return new String(b,0,n,StandardCharsets.UTF_8);
            }
        }
        throw new IOException("Dahua cihaz sorgusu: yanıt tamamlanamadı");
    }
}
