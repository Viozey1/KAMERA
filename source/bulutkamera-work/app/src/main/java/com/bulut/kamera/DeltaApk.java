package com.bulut.kamera;

import java.io.BufferedInputStream;
import java.io.BufferedOutputStream;
import java.io.DataInputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.RandomAccessFile;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.Arrays;
import java.util.zip.GZIPInputStream;

/** Reconstructs the original signed APK without modifying the installed APK. */
public final class DeltaApk {
    private static final byte[] MAGIC = "BKDELTA1".getBytes(StandardCharsets.US_ASCII);
    private static final long MAX_APK = 512L * 1024 * 1024;

    private DeltaApk() {}

    public static String sha256(File file) throws IOException {
        byte[] hash = digest(file);
        StringBuilder hex = new StringBuilder(64);
        for (byte b : hash) hex.append(String.format(java.util.Locale.ROOT, "%02x", b & 0xff));
        return hex.toString();
    }

    private static byte[] digest(File file) throws IOException {
        MessageDigest md;
        try {
            md = MessageDigest.getInstance("SHA-256");
        } catch (NoSuchAlgorithmException e) {
            throw new IOException(e);
        }
        try (FileInputStream in = new FileInputStream(file)) {
            byte[] buffer = new byte[65536];
            for (int n; (n = in.read(buffer)) != -1;) md.update(buffer, 0, n);
        }
        return md.digest();
    }

    public static void apply(File base, File patch, File output, long expectedSize) throws IOException {
        if (base.equals(output) || patch.equals(output)) throw new IOException("Invalid output path");
        boolean success = false;
        try {
            byte[] targetHash = new byte[32];
            try (DataInputStream in = new DataInputStream(new GZIPInputStream(
                    new BufferedInputStream(new FileInputStream(patch))));
                 RandomAccessFile old = new RandomAccessFile(base, "r")) {
                byte[] magic = new byte[8];
                byte[] baseHash = new byte[32];
                in.readFully(magic);
                in.readFully(baseHash);
                in.readFully(targetHash);
                long baseSize = in.readLong();
                long targetSize = in.readLong();
                if (!Arrays.equals(magic, MAGIC) || baseSize != old.length()
                        || targetSize <= 0 || targetSize > MAX_APK
                        || (expectedSize > 0 && targetSize != expectedSize)
                        || !MessageDigest.isEqual(baseHash, digest(base))) {
                    throw new IOException("Delta base or target mismatch");
                }
                byte[] buffer = new byte[65536];
                long written = 0;
                try (BufferedOutputStream out = new BufferedOutputStream(new FileOutputStream(output))) {
                    while (true) {
                        int kind = in.readUnsignedByte();
                        if (kind == 2) break;
                        if (kind != 0 && kind != 1) throw new IOException("Invalid delta operation");
                        long offset = kind == 0 ? in.readLong() : 0;
                        int count = in.readInt();
                        if (count <= 0 || count > targetSize - written
                                || (kind == 0 && (offset < 0 || offset > baseSize - count))) {
                            throw new IOException("Invalid delta bounds");
                        }
                        if (kind == 0) old.seek(offset);
                        int remaining = count;
                        while (remaining > 0) {
                            int n = Math.min(remaining, buffer.length);
                            if (kind == 0) old.readFully(buffer, 0, n);
                            else in.readFully(buffer, 0, n);
                            out.write(buffer, 0, n);
                            remaining -= n;
                        }
                        written += count;
                    }
                    if (written != targetSize || in.read() != -1) throw new IOException("Incomplete delta");
                }
            }
            if (!MessageDigest.isEqual(targetHash, digest(output))) {
                throw new IOException("Reconstructed APK digest mismatch");
            }
            success = true;
        } finally {
            if (!success) output.delete();
        }
    }
}
