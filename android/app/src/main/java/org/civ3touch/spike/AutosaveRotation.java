package org.civ3touch.spike;

import java.io.File;
import java.io.FileInputStream;
import java.io.IOException;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;

/** Android-private ring position; native save bytes are never modified. */
final class AutosaveRotation {
    static synchronized void write(File directory, String value, int retention) throws IOException {
        if (retention != 3 && retention != 5 && retention != 10)
            throw new IllegalArgumentException("Unsupported retention");
        String digest = digest(value); // Check the size before publishing any metadata.
        File record = new File(directory, "autosave-rotation");
        int target = 0;
        if (record.exists()) {
            String saved = read(record);
            if (!saved.matches("[0-9]\\n[0-9a-f]{64}"))
                throw new IOException("Invalid autosave rotation record; existing checkpoints retained");
            int previous = saved.charAt(0) - '0';
            File checkpoint = slot(directory, previous);
            boolean committed = checkpoint.exists() && digest(read(checkpoint)).equals(saved.substring(2));
            // A reservation whose payload did not commit must retry the same slot.
            target = (previous + (committed ? 1 : 0)) % retention;
        } else {
            // Bootstrap existing pre-fix slots once. Ties have no recoverable chronology;
            // choose the lowest index deterministically, then use the persisted ring.
            for (int i = 1; i < retention; i++)
                if (slot(directory, i).lastModified() < slot(directory, target).lastModified()) target = i;
        }
        for (int i = 0; i < retention; i++) {
            if (!slot(directory, i).exists()) { target = i; break; }
        }
        // Reserve before replacing the payload. The hash makes a restart on either side
        // of the payload's atomic rename distinguish failure from successful completion.
        SaveFiles.write(record, target + "\n" + digest);
        SaveFiles.write(slot(directory, target), value);
    }

    private static File slot(File directory, int index) { return new File(directory, "auto-" + index + ".json"); }
    private static String read(File file) throws IOException {
        try (FileInputStream input = new FileInputStream(file)) { return SaveFiles.read(input); }
    }
    private static String digest(String value) throws IOException {
        try {
            byte[] hash = MessageDigest.getInstance("SHA-256").digest(SaveFiles.bytes(value));
            StringBuilder result = new StringBuilder(64);
            for (byte b : hash) {
                result.append(Character.forDigit((b >>> 4) & 15, 16));
                result.append(Character.forDigit(b & 15, 16));
            }
            return result.toString();
        } catch (NoSuchAlgorithmException impossible) {
            throw new IllegalStateException("SHA-256 is required by the platform", impossible);
        }
    }
}
