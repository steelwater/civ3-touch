package org.civ3touch.spike;

import java.io.File;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.Set;
import java.util.TreeSet;

/** Real filesystem and fresh JVMs; no clock sleeps or Android mocks. */
public final class AutosaveRotationTest {
    private static File slot(File root, int i) { return new File(root, "auto-" + i + ".json"); }
    private static String read(File file) throws Exception { return new String(Files.readAllBytes(file.toPath()), StandardCharsets.UTF_8); }
    private static void tied(File root, int retention) throws Exception {
        for (int i = 0; i < retention; i++) if (slot(root, i).exists()) {
            if (!slot(root, i).setLastModified(1000000L) || slot(root, i).lastModified() != 1000000L)
                throw new AssertionError("Failed to force identical timestamps");
        }
    }
    private static void newest(File root, int retention, int turn) throws Exception {
        Set<Integer> actual = new TreeSet<>(), expected = new TreeSet<>();
        for (int i = 0; i < retention; i++) if (slot(root, i).exists()) actual.add(Integer.parseInt(read(slot(root, i))));
        for (int i = Math.max(1, turn - retention + 1); i <= turn; i++) expected.add(i);
        if (!actual.equals(expected)) throw new AssertionError("Newest " + retention + " checkpoints: " + actual + " != " + expected);
    }
    private static void restarted(File root, int turn, int retention) throws Exception {
        Process process = new ProcessBuilder(new File(System.getProperty("java.home"), "bin/java").getPath(),
                "-cp", System.getProperty("java.class.path"), AutosaveRotationTest.class.getName(),
                root.getPath(), Integer.toString(turn), Integer.toString(retention)).inheritIO().start();
        if (process.waitFor() != 0) throw new AssertionError("Fresh process save failed");
    }
    private static void fails(RunnableIo operation) throws Exception {
        try { operation.run(); } catch (IOException expected) { return; }
        throw new AssertionError("Expected a write failure");
    }
    interface RunnableIo { void run() throws Exception; }
    private static void removeTestDirectory(File root) throws Exception {
        for (File file : root.listFiles()) Files.delete(file.toPath());
        Files.delete(root.toPath());
    }
    public static void main(String[] args) throws Exception {
        if (args.length == 3) {
            AutosaveRotation.write(new File(args[0]), args[1], Integer.parseInt(args[2]));
            return;
        }
        for (int retention : new int[]{3, 5, 10}) {
            for (boolean legacy : new boolean[]{false, true}) {
                File root = Files.createTempDirectory("civ3touch-rotation-").toFile();
                if (legacy) {
                    for (int i = 0; i < retention; i++) SaveFiles.write(slot(root, i), Integer.toString(-i));
                    tied(root, retention);
                }
                for (int turn = 1; turn <= retention * 4; turn++) {
                    if (turn % retention == 0) restarted(root, turn, retention);
                    else AutosaveRotation.write(root, Integer.toString(turn), retention);
                    tied(root, retention);
                    if (!legacy || turn >= retention) newest(root, retention, turn);
                }
                removeTestDirectory(root);
            }
        }
        File root = Files.createTempDirectory("civ3touch-rotation-failure-").toFile();
        for (int turn = 1; turn <= 3; turn++) AutosaveRotation.write(root, Integer.toString(turn), 3);
        tied(root, 3);
        // Stop after the reservation commit but before replacing the payload.
        if (!new File(root, "auto-0.json.pending").mkdir()) throw new AssertionError("Setup");
        fails(() -> AutosaveRotation.write(root, "4", 3));
        newest(root, 3, 3);
        restarted(root, 4, 3); newest(root, 3, 4);
        // A failed reservation itself cannot change any checkpoint or advance rotation.
        if (!new File(root, "autosave-rotation.pending").mkdir()) throw new AssertionError("Setup");
        fails(() -> AutosaveRotation.write(root, "5", 3));
        newest(root, 3, 4);
        restarted(root, 5, 3); newest(root, 3, 5);
        for (int turn = 6; turn <= 25; turn++) { AutosaveRotation.write(root, Integer.toString(turn), 10); tied(root, 10); }
        newest(root, 10, 25);
        String extra = read(slot(root, 9));
        for (int turn = 26; turn <= 34; turn++) { AutosaveRotation.write(root, Integer.toString(turn), 3); tied(root, 10); }
        newest(root, 3, 34);
        if (!read(slot(root, 9)).equals(extra)) throw new AssertionError("Lowering retention changed extra backup");
        for (int turn = 35; turn <= 44; turn++) { AutosaveRotation.write(root, Integer.toString(turn), 5); tied(root, 10); }
        newest(root, 5, 44);
        SaveFiles.write(new File(root, "autosave-rotation"), "invalid");
        fails(() -> AutosaveRotation.write(root, "45", 5));
        newest(root, 5, 44);
        removeTestDirectory(root);
        System.out.println("PASS: tied timestamps, 3/5/10 retention, fresh-process restart, legacy bootstrap, interrupted reservation/payload, retention changes and corrupt metadata preservation");
    }
}
