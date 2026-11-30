package com.vbs.anotepad;

import android.app.Activity;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.RectF;
import android.graphics.Typeface;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.text.Editable;
import android.text.InputType;
import android.text.TextWatcher;
import android.view.Gravity;
import android.view.MotionEvent;
import android.view.View;
import android.view.inputmethod.InputMethodManager;
import android.widget.EditText;
import android.widget.FrameLayout;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;

public final class MainActivity extends Activity {
    private static final int BG = 0xfff4f2ed;
    private static final int SURFACE = 0xffffffff;
    private static final int INK = 0xff171614;
    private static final int INK2 = 0xff6b675e;
    private static final int INK3 = 0xff9c978c;
    private static final int LINE = 0xffe6e1d6;
    private static final int ACCENT = 0xffc0562f;
    private static final int DANGER = 0xffa83a2c;
    private static final float LIST_Y = 166f;
    private static final float ITEM_H = 108f;
    private static final float CARD_H = 96f;

    private final List<Note> notes = new ArrayList<>();
    private final Handler ui = new Handler(Looper.getMainLooper());
    private final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final RectF rect = new RectF();
    private final Runnable saveTick = this::flush;
    private final Runnable wordCountTick = this::refreshWordCount;

    private Board board;
    private EditText search;
    private EditText title;
    private EditText body;
    private String directory;
    private String query = "";
    private String status = "";
    private String saveStatus = "";
    private List<Note> searchResults;
    private Note current;
    private boolean dirty;
    private boolean editorChanged;
    private boolean wordCountPending;
    private int wordCount;
    private boolean syncing;
    private boolean storageReady;
    private float density;
    private float listScroll;
    private float contentHeight;

    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        density = getResources().getDisplayMetrics().density;
        directory = getFilesDir().getAbsolutePath();
        storageReady = load();

        FrameLayout root = new FrameLayout(this);
        root.setBackgroundColor(BG);
        board = new Board();
        root.addView(board, new FrameLayout.LayoutParams(-1, -1));
        search = input("Search notes", 14, false, true);
        title = input("Title", 26, true, true);
        body = input("Start writing…", 16, false, false);
        root.addView(search);
        root.addView(title);
        root.addView(body);

        title.addTextChangedListener(new Watcher() {
            @Override
            public void afterTextChanged(Editable text) {
                onEditorChange(false);
            }
        });
        body.addTextChangedListener(new Watcher() {
            @Override
            public void afterTextChanged(Editable text) {
                onEditorChange(true);
            }
        });
        search.addTextChangedListener(new Watcher() {
            @Override
            public void afterTextChanged(Editable text) {
                query = text.toString();
                searchResults = null;
                listScroll = 0;
                board.invalidate();
            }
        });
        setContentView(root);
        board.setFocusableInTouchMode(true);
        board.requestFocus();
        showScreen();
    }

    @Override
    protected void onPause() {
        super.onPause();
        flush();
    }

    @Override
    public void onBackPressed() {
        if (current != null) back();
        else super.onBackPressed();
    }

    private static long now() {
        return System.currentTimeMillis() / 1000;
    }

    private boolean load() {
        try {
            byte[] snapshot = NativeNotes.read(directory);
            if (snapshot == null) throw new IOException("Could not read notes");
            if (snapshot.length == 0) return true;
            JSONArray array = new JSONArray(new String(snapshot, StandardCharsets.UTF_8));
            List<Note> loaded = new ArrayList<>(array.length());
            for (int i = 0; i < array.length(); i++) {
                JSONObject item = array.getJSONObject(i);
                int id = item.getInt("id");
                if (id <= 0) throw new JSONException("Note ID must be positive");
                loaded.add(new Note(id, item.getLong("updated"),
                        item.getString("title"), item.getString("body")));
            }
            notes.addAll(loaded);
            sortNotes();
            return true;
        } catch (IOException | JSONException error) {
            return false;
        }
    }

    private boolean persist() {
        if (!storageReady) return false;
        try {
            JSONArray array = new JSONArray();
            for (Note note : notes) {
                array.put(new JSONObject().put("id", note.id).put("updated", note.updated)
                        .put("title", note.title).put("body", note.body));
            }
            return NativeNotes.write(directory, array.toString().getBytes(StandardCharsets.UTF_8));
        } catch (JSONException error) {
            return false;
        }
    }

    private void onEditorChange(boolean bodyChanged) {
        if (syncing || current == null) return;
        editorChanged = true;
        dirty = true;
        current.updated = now();
        if (bodyChanged) {
            wordCountPending = true;
            ui.removeCallbacks(wordCountTick);
            ui.postDelayed(wordCountTick, 120);
        }
        if (!"Saving…".equals(saveStatus)) setStatus("Saving…");
        ui.removeCallbacks(saveTick);
        ui.postDelayed(saveTick, 800);
    }

    private void syncEditor() {
        if (!editorChanged || current == null) return;
        current.title = title.getText().toString();
        current.body = body.getText().toString();
        editorChanged = false;
    }

    private void refreshWordCount() {
        if (!wordCountPending || current == null) return;
        syncEditor();
        wordCount = NativeNotes.wordCount(current.body);
        wordCountPending = false;
        setStatus(saveStatus);
    }

    private void flush() {
        ui.removeCallbacks(saveTick);
        ui.removeCallbacks(wordCountTick);
        refreshWordCount();
        syncEditor();
        if (!dirty) return;
        dirty = !persist();
        setStatus(dirty ? "Could not save" : "Saved");
    }

    private void sortNotes() {
        notes.sort(Comparator.comparingLong((Note note) -> note.updated).reversed());
        searchResults = null;
    }

    private Note[] snapshot() {
        return notes.toArray(new Note[0]);
    }

    private void setStatus(String state) {
        saveStatus = state;
        status = current == null ? "" : wordCount + " words · " + state;
        board.invalidate();
    }

    private void newNote() {
        if (!storageReady) return;
        flush();
        int id = NativeNotes.nextId(snapshot());
        if (id == 0) return;
        Note note = new Note(id, now(), "", "");
        notes.add(note);
        sortNotes();
        open(id);
        dirty = true;
        flush();
        title.requestFocus();
        InputMethodManager manager = getSystemService(InputMethodManager.class);
        if (manager != null) manager.showSoftInput(title, InputMethodManager.SHOW_IMPLICIT);
    }

    private void open(int id) {
        int index = NativeNotes.find(snapshot(), id);
        if (index < 0) return;
        current = notes.get(index);
        wordCount = NativeNotes.wordCount(current.body);
        setStatus(dirty ? "Could not save" : "Saved");
        showScreen();
    }

    private void back() {
        flush();
        closeEditor();
    }

    private void delete() {
        syncEditor();
        int index = NativeNotes.find(snapshot(), current.id);
        if (index < 0) return;
        notes.remove(index);
        if (persist()) {
            dirty = false;
            ui.removeCallbacks(saveTick);
            closeEditor();
        } else {
            notes.add(index, current);
            setStatus("Could not delete");
        }
    }

    private void closeEditor() {
        View focused = getCurrentFocus();
        InputMethodManager manager = getSystemService(InputMethodManager.class);
        if (manager != null && focused != null) {
            manager.hideSoftInputFromWindow(focused.getWindowToken(), 0);
        }
        sortNotes();
        ui.removeCallbacks(wordCountTick);
        wordCountPending = false;
        editorChanged = false;
        current = null;
        status = "";
        listScroll = 0;
        showScreen();
    }

    private List<Note> filtered() {
        if (query.trim().isEmpty()) return notes;
        if (searchResults != null) return searchResults;
        List<Note> matches = new ArrayList<>();
        for (Note note : notes) {
            if (NativeNotes.matches(note.title, note.body, query)) matches.add(note);
        }
        searchResults = matches;
        return searchResults;
    }

    private EditText input(String hint, int size, boolean bold, boolean singleLine) {
        EditText field = new EditText(this);
        field.setBackground(null);
        field.setPadding(0, 0, 0, 0);
        field.setIncludeFontPadding(false);
        field.setHint(hint);
        field.setTextSize(size);
        field.setTextColor(INK);
        field.setHintTextColor(INK3);
        field.setTypeface(bold ? Typeface.DEFAULT_BOLD : Typeface.DEFAULT);
        field.setSingleLine(singleLine);
        field.setInputType(InputType.TYPE_CLASS_TEXT | (singleLine
                ? InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS : InputType.TYPE_TEXT_FLAG_MULTI_LINE));
        field.setGravity(Gravity.START | (singleLine ? Gravity.CENTER_VERTICAL : Gravity.TOP));
        return field;
    }

    private void layoutInputs(float width, float height) {
        place(search, 22, 108, width - 44, 46);
        place(title, 24, 80, width - 48, 40);
        place(body, 24, 152, width - 48, Math.max(60, height - 200));
    }

    private void place(View view, float x, float y, float width, float height) {
        FrameLayout.LayoutParams params = new FrameLayout.LayoutParams(
                Math.max(0, (int) (width * density)), (int) (height * density));
        params.leftMargin = (int) (x * density);
        params.topMargin = (int) (y * density);
        view.setLayoutParams(params);
    }

    private void showScreen() {
        boolean editing = current != null;
        search.setVisibility(editing ? View.GONE : View.VISIBLE);
        title.setVisibility(editing ? View.VISIBLE : View.GONE);
        body.setVisibility(editing ? View.VISIBLE : View.GONE);
        if (editing) {
            syncing = true;
            title.setText(current.title);
            body.setText(current.body);
            syncing = false;
        }
        board.invalidate();
    }

    private void text(Canvas c, String value, float x, float y, float size, int color, boolean bold) {
        paint.setStyle(Paint.Style.FILL);
        paint.setColor(color);
        paint.setTextSize(size);
        paint.setTypeface(bold ? Typeface.DEFAULT_BOLD : Typeface.DEFAULT);
        c.drawText(value, x, y, paint);
    }

    private void centered(Canvas c, String value, float x, float y, float size, int color, boolean bold) {
        paint.setTextSize(size);
        paint.setTypeface(bold ? Typeface.DEFAULT_BOLD : Typeface.DEFAULT);
        text(c, value, x - paint.measureText(value) / 2, y, size, color, bold);
    }

    private void box(Canvas c, float x, float y, float w, float h, float r, int color) {
        paint.setStyle(Paint.Style.FILL);
        paint.setColor(color);
        rect.set(x, y, x + w, y + h);
        c.drawRoundRect(rect, r, r, paint);
    }

    private void line(Canvas c, float x, float y, float x2, float y2, float width, int color) {
        paint.setStrokeWidth(width);
        paint.setStrokeCap(Paint.Cap.ROUND);
        paint.setColor(color);
        c.drawLine(x, y, x2, y2, paint);
    }

    private String elide(String value, float size, boolean bold, float width) {
        paint.setTextSize(size);
        paint.setTypeface(bold ? Typeface.DEFAULT_BOLD : Typeface.DEFAULT);
        if (paint.measureText(value) <= width) return value;
        int length = paint.breakText(value, true, Math.max(0, width - paint.measureText("…")), null);
        if (length > 0 && Character.isHighSurrogate(value.charAt(length - 1))) length--;
        return value.substring(0, length) + "…";
    }

    private void drawList(Canvas c, float w, float h) {
        text(c, "Notes", 24, 62, 34, INK, true);
        int n = notes.size();
        text(c, n == 1 ? "1 note" : n + " notes", 24, 88, 13, INK3, false);
        paint.setColor(ACCENT);
        c.drawCircle(w - 50, 54, 26, paint);
        centered(c, "+", w - 50, 66, 30, SURFACE, false);
        box(c, 22, 108, w - 44, 46, 14, SURFACE);

        List<Note> results = filtered();
        contentHeight = results.size() * ITEM_H;
        listScroll = Math.max(0, Math.min(listScroll, contentHeight - Math.max(0, h - LIST_Y)));
        c.save();
        c.clipRect(0, LIST_Y, w, h);
        if (results.isEmpty()) {
            float x = w / 2;
            float y = (LIST_Y + h) / 2;
            box(c, x - 39, y - 90, 78, 78, 26, 0xfff6e7df);
            box(c, x - 16, y - 63, 32, 2, 0, ACCENT);
            box(c, x - 16, y - 53, 22, 2, 0, ACCENT);
            box(c, x - 16, y - 43, 27, 2, 0, ACCENT);
            String message = !storageReady ? "Could not open notes"
                    : query.trim().isEmpty() ? "No notes yet" : "Nothing found";
            centered(c, message, x, y - 2, 17, INK, true);
            if (storageReady) {
                centered(c, query.trim().isEmpty() ? "Tap + to write your first one."
                        : "Try a different word.", x, y + 22, 13, INK3, false);
            }
        } else {
            for (int i = 0; i < results.size(); i++) {
                float y = LIST_Y + i * ITEM_H - listScroll;
                if (y + CARD_H < LIST_Y || y > h) continue;
                Note note = results.get(i);
                box(c, 22, y, w - 44, CARD_H, 16, SURFACE);
                String name = note.title.trim().isEmpty() ? "Untitled" : note.title;
                text(c, elide(name, 16, true, w - 90), 40, y + 32, 16, INK, true);
                text(c, elide(preview(note.body), 13, false, w - 90), 40, y + 54, 13, INK2, false);
                text(c, relativeTime(note.updated), 40, y + 75, 11, INK3, false);
                line(c, w - 52, y + 42, w - 46, y + 48, 1.6f, INK3);
                line(c, w - 46, y + 48, w - 52, y + 54, 1.6f, INK3);
            }
        }
        c.restore();
    }

    private void drawEditor(Canvas c, float w, float h) {
        line(c, 24, 22, 17, 30, 2, INK);
        line(c, 17, 30, 24, 38, 2, INK);
        box(c, w - 104, 17, 88, 34, 17, SURFACE);
        centered(c, "Delete", w - 60, 39, 13, DANGER, true);
        box(c, 24, 136, w - 48, 1, 0, LINE);
        text(c, status, 24, h - 16, 11.5f, INK3, false);
    }

    private static String preview(String value) {
        String text = value.trim();
        if (text.isEmpty()) return "No additional text";
        int end = 0;
        while (end < Math.min(90, text.length()) && text.charAt(end) != '\n'
                && text.charAt(end) != '\r') end++;
        if (end > 0 && Character.isHighSurrogate(text.charAt(end - 1))) end--;
        return text.substring(0, end);
    }

    private static String relativeTime(long updated) {
        long age = now() - updated;
        if (age < 60) return "just now";
        if (age < 3600) return age / 60 + "m ago";
        if (age < 86400) return age / 3600 + "h ago";
        if (age < 604800) return age / 86400 + "d ago";
        if (age < 2592000) return age / 604800 + "w ago";
        return age / 2592000 + "mo ago";
    }

    private void tap(float x, float y, float width) {
        if (current != null) {
            if (x <= 60 && y <= 60) back();
            else if (x >= width - 104 && y <= 55) delete();
            return;
        }
        float dx = x - (width - 50);
        float dy = y - 54;
        if (dx * dx + dy * dy <= 26 * 26) {
            newNote();
        } else if (y >= LIST_Y) {
            int index = (int) ((y - LIST_Y + listScroll) / ITEM_H);
            List<Note> results = filtered();
            if (index < results.size()) open(results.get(index).id);
        }
    }

    private final class Board extends View {
        private float downX;
        private float downY;
        private boolean down;
        private boolean moved;

        Board() { super(MainActivity.this); }

        @Override
        protected void onSizeChanged(int width, int height, int oldWidth, int oldHeight) {
            layoutInputs(width / density, height / density);
        }

        @Override
        protected void onDraw(Canvas canvas) {
            canvas.drawColor(BG);
            canvas.save();
            canvas.scale(density, density);
            float w = getWidth() / density;
            float h = getHeight() / density;
            if (current == null) drawList(canvas, w, h);
            else drawEditor(canvas, w, h);
            canvas.restore();
        }

        @Override
        public boolean onTouchEvent(MotionEvent event) {
            float x = event.getX() / density;
            float y = event.getY() / density;
            switch (event.getActionMasked()) {
                case MotionEvent.ACTION_DOWN:
                    downX = x;
                    downY = y;
                    down = true;
                    moved = false;
                    return true;
                case MotionEvent.ACTION_MOVE:
                    float dy = y - downY;
                    if (down && Math.abs(dy) > 6) {
                        moved = true;
                        if (current == null) {
                            float available = Math.max(0, getHeight() / density - LIST_Y);
                            listScroll = Math.max(0, Math.min(listScroll - dy, contentHeight - available));
                            invalidate();
                        }
                        downY = y;
                    }
                    return true;
                case MotionEvent.ACTION_UP:
                    if (down && !moved && Math.abs(x - downX) < 12 && Math.abs(y - downY) < 12) {
                        performClick();
                        tap(x, y, getWidth() / density);
                    }
                    down = false;
                    return true;
                case MotionEvent.ACTION_CANCEL:
                    down = false;
                    return true;
                default:
                    return super.onTouchEvent(event);
            }
        }

        @Override
        public boolean performClick() {
            super.performClick();
            return true;
        }
    }

    private abstract static class Watcher implements TextWatcher {
        @Override
        public final void beforeTextChanged(CharSequence text, int start, int count, int after) {}

        @Override
        public final void onTextChanged(CharSequence text, int start, int before, int count) {}
    }
}
