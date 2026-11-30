package com.vbs.anotepad;

final class Note {
    final int id;
    long updated;
    String title;
    String body;

    Note(int id, long updated, String title, String body) {
        this.id = id;
        this.updated = updated;
        this.title = title;
        this.body = body;
    }
}
