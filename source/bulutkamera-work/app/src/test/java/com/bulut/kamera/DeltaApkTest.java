package com.bulut.kamera;

import org.junit.Test;
import java.io.*;
import java.nio.file.Files;
import java.security.MessageDigest;
import java.util.zip.GZIPOutputStream;
import static org.junit.Assert.*;

public class DeltaApkTest {
    @Test public void reconstructAndRejectWrongBase() throws Exception {
        File dir = Files.createTempDirectory("delta-test").toFile();
        File base = new File(dir, "base.apk");
        File patch = new File(dir, "delta.bkdelta");
        File result = new File(dir, "result.apk");
        byte[] old = {1, 2, 3, 4, 5};
        byte[] target = {2, 3, 4, 8, 9};
        try {
            Files.write(base.toPath(), old);
            MessageDigest sha = MessageDigest.getInstance("SHA-256");
            try (DataOutputStream out = new DataOutputStream(new GZIPOutputStream(new FileOutputStream(patch)))) {
                out.writeBytes("BKDELTA1");
                out.write(sha.digest(old));
                out.write(sha.digest(target));
                out.writeLong(old.length);
                out.writeLong(target.length);
                out.writeByte(0); out.writeLong(1); out.writeInt(3);
                out.writeByte(1); out.writeInt(2); out.write(new byte[] {8, 9});
                out.writeByte(2);
            }
            DeltaApk.apply(base, patch, result, target.length);
            assertArrayEquals(target, Files.readAllBytes(result.toPath()));
            Files.write(base.toPath(), new byte[] {9, 2, 3, 4, 5});
            try {
                DeltaApk.apply(base, patch, result, target.length);
                fail("Wrong base must be rejected");
            } catch (IOException expected) {
                assertFalse(result.exists());
            }
        } finally {
            result.delete(); patch.delete(); base.delete(); dir.delete();
        }
    }
}
