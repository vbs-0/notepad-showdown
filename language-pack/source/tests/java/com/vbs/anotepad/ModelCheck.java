package com.vbs.anotepad;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Arrays;

public final class ModelCheck {
    public static void main(String[] args) throws Exception {
        if (!NativeNotes.matches("ABC", "", "Bc") || NativeNotes.matches("[", "", "{"))
            throw new AssertionError("ASCII search");
        if (!NativeNotes.matches("K", "", "k")) throw new AssertionError("Unicode search");
        if (NativeNotes.wordCount("a\u2003😀 తెలుగు") != 3) throw new AssertionError("Word count");
        Note[] notes = {new Note(7, 0, "", "")};
        if (NativeNotes.find(notes, 7) != 0 || NativeNotes.nextId(notes) != 8)
            throw new AssertionError("ID scan");
        Path dir = Files.createTempDirectory("showdown-java");
        Path snapshot = dir.resolve("notes.json");
        try {
            if (NativeNotes.read(dir.toString()).length != 0) throw new AssertionError("Missing file");
            byte[] value = "[{\"body\":\"తెలుగు 😀\"}]".getBytes(StandardCharsets.UTF_8);
            if (!NativeNotes.write(dir.toString(), value)
                    || !Arrays.equals(NativeNotes.read(dir.toString()), value))
                throw new AssertionError("Snapshot roundtrip");
        } finally {
            Files.deleteIfExists(snapshot);
            Files.delete(dir);
        }
        System.out.println("Java search, word count, IDs, and JSON snapshot checks passed");
    }
}
