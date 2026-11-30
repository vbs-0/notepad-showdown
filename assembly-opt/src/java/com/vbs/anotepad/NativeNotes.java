package com.vbs.anotepad;

final class NativeNotes {
    static {
        System.loadLibrary("asmnotepad");
    }

    static native byte[] read(String directory);
    static native boolean write(String directory, byte[] snapshot);
    static native int find(Note[] notes, int id);
    static native int nextId(Note[] notes);
    static native int wordCount(String body);
    static native boolean matches(String title, String body, String query);

    private NativeNotes() {}
}
