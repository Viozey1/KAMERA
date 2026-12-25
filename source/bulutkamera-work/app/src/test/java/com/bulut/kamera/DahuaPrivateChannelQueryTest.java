package com.bulut.kamera;

import org.junit.Test;
import static org.junit.Assert.*;
import java.io.*;
import java.net.*;
import java.nio.*;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.*;
import java.util.Arrays;

public class DahuaPrivateChannelQueryTest {
    private static final String RESPONSE = "{\"id\":256,\"result\":true,\"params\":{\"table\":[{\"Name\":\"Camera 1\"}]}}";

    @Test public void authenticatedReadOnlyQueryReassemblesResponseAndLogsOut() throws Exception {
        try (ServerSocket server = new ServerSocket(0,1,InetAddress.getByName("127.0.0.1"))) {
            FutureTask<Void> task = serve(server, 0);
            assertEquals(RESPONSE, DahuaPrivateChannelQuery.queryAtLoopback(server.getLocalPort(),"test-user","test-password"));
            task.get(10,TimeUnit.SECONDS);
        }
    }

    @Test public void rejectedCredentialsDoNotSendRpc() throws Exception {
        try (ServerSocket server = new ServerSocket(0,1,InetAddress.getByName("127.0.0.1"))) {
            FutureTask<Void> task = serve(server, 1);
            try {
                DahuaPrivateChannelQuery.queryAtLoopback(server.getLocalPort(),"test-user","wrong-password");
                fail("Login denial was accepted");
            } catch (DahuaPrivateChannelQuery.Denied expected) {
                assertFalse(expected.getMessage().contains("wrong-password"));
            }
            task.get(10,TimeUnit.SECONDS);
        }
    }

    @Test public void oversizedChallengeIsRejectedBeforeLogin() throws Exception {
        try (ServerSocket server = new ServerSocket(0,1,InetAddress.getByName("127.0.0.1"))) {
            FutureTask<Void> task = serve(server,2);
            try {
                DahuaPrivateChannelQuery.queryAtLoopback(server.getLocalPort(),"test-user","test-password");
                fail("Invalid length accepted");
            } catch (IOException expected) { assertFalse(expected.getMessage().contains("test-password")); }
            task.get(10,TimeUnit.SECONDS);
        }
    }

    private static FutureTask<Void> serve(ServerSocket server,int mode) {
        FutureTask<Void> task=new FutureTask<>(()->{
            server.setSoTimeout(6000);
            try(Socket socket=server.accept()) {
                socket.setSoTimeout(6000);
                DataInputStream in=new DataInputStream(socket.getInputStream());
                OutputStream out=socket.getOutputStream();
                byte[] request=header(in);
                assertEquals(0xa0,request[0]&255);
                assertEquals(0,get(request,4)); assertEquals(1,request[27]);
                if(mode==2) {
                    byte[] h=new byte[32];h[0]=(byte)0xb0;put(h,4,Integer.MAX_VALUE);out.write(h);out.flush();
                    assertEquals(-1,in.read());return null;
                }
                byte[] challenge="Realm:mock-realm\r\nRandom:mock-challenge\r\n".getBytes(StandardCharsets.UTF_8);
                frame(out,0xb0,0,0,challenge.length,challenge,0);
                request=header(in);assertEquals(8,request[27]);
                String auth=new String(body(in,request),StandardCharsets.UTF_8);
                assertTrue(auth.matches("test-user&&[0-9A-F]{64}"));
                assertFalse(auth.contains("test-password"));assertFalse(auth.contains("wrong-password"));
                if(mode==1) {
                    frame(out,0xb0,0,0,0,new byte[0],1);
                    assertEquals(-1,in.read());return null;
                }
                byte[] login=new byte[32];login[0]=(byte)0xb0;put(login,16,17);out.write(login);out.flush();
                byte[] rpc=header(in);assertEquals(0xf6,rpc[0]&255);assertEquals(256,get(rpc,8));assertEquals(17,get(rpc,24));
                String query=new String(body(in,rpc),StandardCharsets.UTF_8);
                assertTrue(query.contains("\"method\":\"configManager.getConfig\""));
                assertTrue(query.contains("\"name\":\"ChannelTitle\""));
                assertFalse(query.contains("test-password"));
                byte[] payload=(RESPONSE+"\n\u0000").getBytes(StandardCharsets.UTF_8);
                int split=payload.length/2;
                frame(out,0xf6,256,17,payload.length,Arrays.copyOfRange(payload,0,split),0);
                frame(out,0xf6,256,17,payload.length,Arrays.copyOfRange(payload,split,payload.length),0);
                byte[] logout=header(in);assertEquals(512,get(logout,8));
                assertTrue(new String(body(in,logout),StandardCharsets.UTF_8).contains("global.logout"));
            }
            return null;
        });
        Thread t=new Thread(task);t.setDaemon(true);t.start();return task;
    }

    private static byte[] header(DataInputStream in)throws IOException {byte[] h=new byte[32];in.readFully(h);return h;}
    private static byte[] body(DataInputStream in,byte[] h)throws IOException {byte[] b=new byte[get(h,4)];in.readFully(b);return b;}
    private static void frame(OutputStream out,int cmd,int id,int session,int total,byte[] b,int status)throws IOException {
        byte[] h=new byte[32];h[0]=(byte)cmd;put(h,4,b.length);put(h,8,id);put(h,16,total);put(h,24,session);
        if(cmd==0xb0)h[8]=(byte)status;
        out.write(h);out.write(b);out.flush();
    }
    private static int get(byte[] b,int off){return ByteBuffer.wrap(b).order(ByteOrder.LITTLE_ENDIAN).getInt(off);}
    private static void put(byte[] b,int off,int n){ByteBuffer.wrap(b).order(ByteOrder.LITTLE_ENDIAN).putInt(off,n);}
}
