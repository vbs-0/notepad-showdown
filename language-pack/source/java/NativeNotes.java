package com.vbs.anotepad;

import android.system.ErrnoException;
import android.system.Os;
import android.system.OsConstants;

import java.io.FileDescriptor;
import java.io.FileOutputStream;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.NoSuchFileException;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.nio.file.StandardCopyOption;

final class NativeNotes {
    private NativeNotes() {}

    static byte[] read(String directory) {
        try {
            return Files.readAllBytes(Paths.get(directory, "notes.json"));
        } catch (NoSuchFileException error) {
            return Files.isDirectory(Paths.get(directory)) ? new byte[0] : null;
        } catch (IOException error) {
            return null;
        }
    }

    static boolean write(String directory, byte[] snapshot) {
        Path folder = Paths.get(directory);
        Path temp = null;
        try {
            temp = Files.createTempFile(folder, "notes-", ".tmp");
            try (FileOutputStream stream = new FileOutputStream(temp.toFile())) {
                stream.write(snapshot);
                stream.getFD().sync();
            }
            Files.move(temp, folder.resolve("notes.json"),
                    StandardCopyOption.ATOMIC_MOVE, StandardCopyOption.REPLACE_EXISTING);
            syncDirectory(directory);
            return true;
        } catch (IOException error) {
            return false;
        } finally {
            if (temp != null) {
                try { Files.deleteIfExists(temp); } catch (IOException ignored) {}
            }
        }
    }

    private static void syncDirectory(String directory) {
        try {
            FileDescriptor descriptor = Os.open(directory, OsConstants.O_RDONLY, 0);
            try { Os.fsync(descriptor); } finally { Os.close(descriptor); }
        } catch (ErrnoException ignored) {}
    }

    static int find(Note[] notes, int id) {
        for (int i = 0; i < notes.length; ++i) {
            if (notes[i].id == id) return i;
        }
        return -1;
    }

    static int nextId(Note[] notes) {
        int last = 0;
        for (Note note : notes) last = Math.max(last, note.id);
        return last == Integer.MAX_VALUE ? 0 : last + 1;
    }

    static int wordCount(String body) {
        int count = 0;
        boolean inWord = false;
        for (int i = 0; i < body.length(); ++i) {
            int c = body.charAt(i);
            boolean space = (c >= 9 && c <= 13) || c == 0x20 || c == 0x85 || c == 0xa0
                    || c == 0x1680 || (c >= 0x2000 && c <= 0x200a)
                    || c == 0x2028 || c == 0x2029 || c == 0x202f || c == 0x205f || c == 0x3000;
            if (!space && !inWord) count++;
            inWord = !space;
        }
        return count;
    }

    private static boolean contains(String field, String query) {
        for (int i = 0; i <= field.length() - query.length(); ++i) {
            if (field.regionMatches(true, i, query, 0, query.length())) return true;
        }
        return false;
    }

    static boolean matches(String title, String body, String needle) {
        return contains(title, needle) || contains(body, needle);
    }
}
