package org.civ3touch.spike;

import android.util.AtomicFile;
import java.io.File;
import java.io.FileOutputStream;
import java.nio.file.Files;
import org.json.JSONObject;

/** Run against Android's real AtomicFile compatibility reader and filesystem, via app_process. */
public final class AndroidSaveSlotsTest {
    public static void main(String[] args) {
        try { run(args); }
        catch (Throwable failure) { failure.printStackTrace(); System.exit(1); }
    }
    private static void run(String[] args) throws Exception {
        File root = Files.createTempDirectory(new File(args[0]).toPath(), "civ3touch-slots-").toFile();
        GameSaves saves = new GameSaves(root);
        String prior = "{\"turn\":7}";
        saves.write("manual", prior);
        saves.write("quick", "{\"turn\":8}");
        saves.write("recovery", "{\"turn\":9}");
        if (!saves.read(false).equals(prior)) throw new AssertionError("Slot isolation");
        if (!saves.describe("quick").startsWith("Turn 8 • ")) throw new AssertionError("Slot metadata");
        // Model an interrupted old APK's backup-based transaction.
        File manual = new File(root, "manual.json");
        Files.move(manual.toPath(), new File(root, "manual.json.bak").toPath());
        Files.write(manual.toPath(), "partial".getBytes(java.nio.charset.StandardCharsets.UTF_8));
        if (!saves.read(false).equals(prior)) throw new AssertionError("Legacy backup recovery");
        saves.write("manual", "{\"turn\":10}");
        if (new JSONObject(saves.read(false)).getInt("turn") != 10) throw new AssertionError("Legacy backup overrode new commit");
        for (int turn = 1; turn <= 8; turn++) {
            saves.autosave("{\"turn\":" + turn + "}", 3);
            Thread.sleep(5);
        }
        if (saves.autosaves().size() != 3) throw new AssertionError("Retention bound");
        java.util.Set<Integer> turns = new java.util.TreeSet<>();
        for (String slot : saves.autosaves()) turns.add(new JSONObject(saves.read(slot)).getInt("turn"));
        if (!turns.toString().equals("[6, 7, 8]")) throw new AssertionError("Oldest-first replacement: " + turns);
        for (int turn = 9; turn <= 20; turn++) { saves.autosave("{\"turn\":" + turn + "}", 10); Thread.sleep(5); }
        if (saves.autosaves().size() != 10) throw new AssertionError("Maximum retention");
        saves.autosave("{\"turn\":21}", 3);
        if (saves.autosaves().size() != 10) throw new AssertionError("Preference reduction deleted older backups");
        // AtomicFile recovery from a genuinely unfinished transaction must retain committed bytes.
        AtomicFile legacy = new AtomicFile(new File(root, "recovery.json"));
        FileOutputStream output = legacy.startWrite(); output.write("incomplete".getBytes()); output.close();
        if (new JSONObject(saves.read(true)).getInt("turn") != 9) throw new AssertionError("Interrupted AtomicFile read");
        for (int retention : new int[]{3, 5, 10}) {
            File tied = new File(root, "ties-" + retention);
            for (int turn = 1; turn <= retention * 4; turn++) {
                // New storage instance on each write: no in-memory cursor may hide restart failures.
                GameSaves restarted = new GameSaves(tied);
                restarted.autosave("{\"turn\":" + turn + "}", retention);
                java.util.Set<Integer> actual = new java.util.TreeSet<>();
                for (String name : restarted.autosaves()) {
                    if (!new File(tied, name + ".json").setLastModified(1000000L)
                            || new File(tied, name + ".json").lastModified() != 1000000L)
                        throw new AssertionError("Cannot force tied timestamps");
                    actual.add(new JSONObject(restarted.read(name)).getInt("turn"));
                }
                java.util.Set<Integer> expected = new java.util.TreeSet<>();
                for (int n = Math.max(1, turn - retention + 1); n <= turn; n++) expected.add(n);
                if (!actual.equals(expected)) throw new AssertionError("Newest " + retention + " checkpoints after restart: " + actual + " != " + expected);
            }
            for (File child : tied.listFiles()) Files.delete(child.toPath());
            Files.delete(tied.toPath());
        }
        for (File child : root.listFiles()) Files.delete(child.toPath());
        Files.delete(root.toPath());
        System.out.println("PASS: Android slot isolation, date/turn labels, legacy backup recovery, interrupted writes and tied-timestamp 3/5/10 retention across storage recreation");
    }
}
