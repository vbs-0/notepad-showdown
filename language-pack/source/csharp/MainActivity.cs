using Android.App;
using Android.Graphics;
using Android.Graphics.Drawables;
using Android.OS;
using Android.Text;
using Android.Views;
using Android.Views.InputMethods;
using Android.Widget;
using System.Text.Json;

namespace Showdown.CSharp;

[Activity(Name = "com.vbs.anotepad.csharp.MainActivity", Label = "C# Notepad",
    Icon = "@mipmap/ic_launcher", Theme = "@style/AppTheme", Exported = true, MainLauncher = true,
    WindowSoftInputMode = SoftInput.AdjustResize | SoftInput.StateHidden,
    ConfigurationChanges = Android.Content.PM.ConfigChanges.Orientation | Android.Content.PM.ConfigChanges.ScreenSize
        | Android.Content.PM.ConfigChanges.ScreenLayout | Android.Content.PM.ConfigChanges.KeyboardHidden
        | Android.Content.PM.ConfigChanges.SmallestScreenSize | Android.Content.PM.ConfigChanges.UiMode
        | Android.Content.PM.ConfigChanges.Density)]
public sealed class MainActivity : Activity
{
    private static readonly Color Bg = Color.Rgb(244, 242, 237);
    private static readonly Color Ink = Color.Rgb(23, 22, 20);
    private static readonly Color Muted = Color.Rgb(107, 103, 94);
    private static readonly Color Accent = Color.Rgb(192, 86, 47);

    private List<Note> notes = new();
    private Note? current;
    private NoteStore store = null!;
    private EditText search = null!, title = null!, body = null!;
    private LinearLayout listScreen = null!, editor = null!, cards = null!;
    private TextView total = null!, status = null!;
    private Handler ui = null!;
    private Java.Lang.Runnable saveTick = null!, countTick = null!;
    private bool ready, changingScreen, pendingEdits, dirty;
    private string saveStatus = "Saved";

    protected override void OnCreate(Bundle? state)
    {
        base.OnCreate(state);
        ui = new Handler(Looper.MainLooper!);
        saveTick = new Java.Lang.Runnable(Flush);
        countTick = new Java.Lang.Runnable(UpdateStatus);
        store = new NoteStore(FilesDir!.AbsolutePath);
        try
        {
            notes = store.Read();
            ready = true;
        }
        catch (IOException) {}
        catch (UnauthorizedAccessException) {}
        catch (JsonException) {}

        var root = Column();
        root.SetBackgroundColor(Bg);
        listScreen = Column();
        editor = Column();
        root.AddView(listScreen, new LinearLayout.LayoutParams(-1, -1));
        root.AddView(editor, new LinearLayout.LayoutParams(-1, -1));
        PrepareList();
        PrepareEditor();
        SetContentView(root);
        ShowList();
    }

    protected override void OnPause()
    {
        Flush();
        base.OnPause();
    }

    public override void OnBackPressed()
    {
        if (current == null) base.OnBackPressed();
        else BackToList();
    }

    private int D(float value) => (int)(Resources!.DisplayMetrics!.Density * value + 0.5f);

    private LinearLayout Column() => new(this) { Orientation = Orientation.Vertical };
    private LinearLayout Row()
    {
        var row = new LinearLayout(this) { Orientation = Orientation.Horizontal };
        row.SetGravity(GravityFlags.CenterVertical);
        return row;
    }

    private TextView Text(string value, float size, Color color, bool bold = false)
    {
        var view = new TextView(this) { Text = value, TextSize = size };
        view.SetTextColor(color);
        if (bold) view.Typeface = Typeface.DefaultBold;
        return view;
    }

    private GradientDrawable Rounded(Color color, int radius)
    {
        var shape = new GradientDrawable();
        shape.SetColor(color);
        shape.SetCornerRadius(D(radius));
        return shape;
    }

    private EditText Input(string hint, float size, bool singleLine)
    {
        var field = new EditText(this) { Hint = hint, TextSize = size, Background = null };
        field.SetTextColor(Ink);
        field.SetHintTextColor(Muted);
        field.SetSingleLine(singleLine);
        field.InputType = InputTypes.ClassText | (singleLine ? InputTypes.TextFlagNoSuggestions : InputTypes.TextFlagMultiLine);
        field.Gravity = GravityFlags.Top | GravityFlags.Start;
        field.SetPadding(0, D(6), 0, D(6));
        return field;
    }

    private TextView Action(string label, Color foreground, Color background, Action click)
    {
        var button = Text(label, 16, foreground, true);
        button.Gravity = GravityFlags.Center;
        button.Background = Rounded(background, 20);
        button.SetPadding(D(14), 0, D(14), 0);
        button.Click += (_, _) => click();
        return button;
    }

    private void PrepareList()
    {
        listScreen.SetPadding(D(22), D(19), D(22), 0);
        var header = Row();
        var heading = Column();
        heading.AddView(Text("Notes", 34, Ink, true));
        total = Text("", 13, Muted);
        heading.AddView(total);
        header.AddView(heading, new LinearLayout.LayoutParams(0, -2, 1));
        header.AddView(Action("+", Color.White, Accent, NewNote), D(52), D(52));
        listScreen.AddView(header);
        search = Input("Search notes", 14, true);
        search.Background = Rounded(Color.White, 14);
        search.SetPadding(D(14), 0, D(14), 0);
        search.Gravity = GravityFlags.CenterVertical;
        var searchBox = new LinearLayout.LayoutParams(-1, D(46)) { TopMargin = D(16), BottomMargin = D(12) };
        listScreen.AddView(search, searchBox);
        search.TextChanged += (_, _) => RefreshList();

        var scroll = new ScrollView(this);
        cards = Column();
        scroll.AddView(cards);
        listScreen.AddView(scroll, new LinearLayout.LayoutParams(-1, 0, 1));
    }

    private void PrepareEditor()
    {
        editor.SetPadding(D(24), D(16), D(24), D(12));
        var controls = Row();
        controls.AddView(Action("‹", Ink, Bg, BackToList), D(52), D(38));
        controls.AddView(new View(this), new LinearLayout.LayoutParams(0, 1, 1));
        controls.AddView(Action("Delete", Color.Rgb(168, 58, 44), Color.White, DeleteNote), D(88), D(38));
        editor.AddView(controls);
        title = Input("Title", 26, true);
        title.Typeface = Typeface.DefaultBold;
        editor.AddView(title, new LinearLayout.LayoutParams(-1, D(52)) { TopMargin = D(18) });
        var divider = new View(this);
        divider.SetBackgroundColor(Color.Rgb(230, 225, 214));
        editor.AddView(divider, -1, D(1));
        body = Input("Start writing…", 16, false);
        editor.AddView(body, new LinearLayout.LayoutParams(-1, 0, 1) { TopMargin = D(12) });
        status = Text("", 12, Muted);
        editor.AddView(status);
        title.TextChanged += (_, _) => Changed(false);
        body.TextChanged += (_, _) => Changed(true);
    }

    private void RefreshList()
    {
        cards.RemoveAllViews();
        total.Text = notes.Count == 1 ? "1 note" : $"{notes.Count} notes";
        string query = search.Text ?? "";
        bool filtered = !string.IsNullOrWhiteSpace(query);
        foreach (var note in notes)
        {
            if (filtered && !NoteStore.Matches(note, query)) continue;
            var card = Column();
            card.Background = Rounded(Color.White, 16);
            card.SetPadding(D(18), D(10), D(18), D(8));
            var headline = Text(string.IsNullOrWhiteSpace(note.Title) ? "Untitled" : note.Title, 16, Ink, true);
            headline.SetSingleLine(true);
            headline.Ellipsize = TextUtils.TruncateAt.End;
            card.AddView(headline);
            string preview = note.Body.Trim().Split(new[] {'\n', '\r'}, 2)[0];
            var excerpt = Text(preview.Length == 0 ? "No additional text" : preview, 13, Muted);
            excerpt.SetSingleLine(true);
            excerpt.Ellipsize = TextUtils.TruncateAt.End;
            card.AddView(excerpt);
            card.AddView(Text(RelativeTime(note.Updated), 11, Muted));
            cards.AddView(card, new LinearLayout.LayoutParams(-1, D(96)) { BottomMargin = D(12) });
            card.Click += (_, _) => OpenNote(note);
        }
        if (cards.ChildCount == 0)
        {
            var empty = Text(!ready ? "Could not open notes" : filtered ? "Nothing found" : "No notes yet", 17, Muted, true);
            empty.Gravity = GravityFlags.Center;
            cards.AddView(empty, -1, D(144));
        }
    }

    private static string RelativeTime(long timestamp)
    {
        long seconds = DateTimeOffset.UtcNow.ToUnixTimeSeconds() - timestamp;
        if (seconds < 60) return "just now";
        if (seconds < 3600) return $"{seconds / 60}m ago";
        if (seconds < 86400) return $"{seconds / 3600}h ago";
        return $"{seconds / 86400}d ago";
    }

    private void ShowList()
    {
        editor.Visibility = ViewStates.Gone;
        listScreen.Visibility = ViewStates.Visible;
        notes = notes.OrderByDescending(note => note.Updated).ToList();
        RefreshList();
    }

    private void NewNote()
    {
        if (!ready) return;
        int highest = notes.Count == 0 ? 0 : notes.Max(note => note.Id);
        if (highest == int.MaxValue) return;
        var note = new Note { Id = highest + 1, Updated = DateTimeOffset.UtcNow.ToUnixTimeSeconds() };
        notes.Add(note);
        OpenNote(note);
        dirty = true;
        Flush();
        title.RequestFocus();
        (GetSystemService(InputMethodService) as InputMethodManager)?.ShowSoftInput(title, ShowFlags.Implicit);
    }

    private void OpenNote(Note note)
    {
        current = note;
        changingScreen = true;
        title.Text = note.Title;
        body.Text = note.Body;
        changingScreen = false;
        listScreen.Visibility = ViewStates.Gone;
        editor.Visibility = ViewStates.Visible;
        saveStatus = dirty ? "Could not save" : "Saved";
        UpdateStatus();
    }

    private void Changed(bool bodyChanged)
    {
        if (changingScreen || current == null) return;
        pendingEdits = dirty = true;
        current.Updated = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
        if (saveStatus != "Saving…")
        {
            status.Text = (status.Text ?? "0 words").Split('·')[0] + "· Saving…";
            saveStatus = "Saving…";
        }
        if (bodyChanged)
        {
            ui.RemoveCallbacks(countTick);
            ui.PostDelayed(countTick, 120);
        }
        ui.RemoveCallbacks(saveTick);
        ui.PostDelayed(saveTick, 800);
    }

    private void SyncText()
    {
        if (!pendingEdits || current == null) return;
        current.Title = title.Text ?? "";
        current.Body = body.Text ?? "";
        pendingEdits = false;
    }

    private void UpdateStatus()
    {
        if (current != null) status.Text = $"{NoteStore.CountWords(body.Text ?? "")} words · {saveStatus}";
    }

    private void Flush()
    {
        ui.RemoveCallbacks(saveTick);
        ui.RemoveCallbacks(countTick);
        if (!dirty) return;
        SyncText();
        dirty = !store.Write(notes);
        saveStatus = dirty ? "Could not save" : "Saved";
        UpdateStatus();
    }

    private void BackToList()
    {
        Flush();
        CloseEditor();
    }

    private void DeleteNote()
    {
        if (current == null) return;
        SyncText();
        int index = notes.IndexOf(current);
        notes.RemoveAt(index);
        if (!store.Write(notes))
        {
            notes.Insert(index, current);
            saveStatus = "Could not delete";
            UpdateStatus();
            return;
        }
        dirty = false;
        ui.RemoveCallbacks(saveTick);
        ui.RemoveCallbacks(countTick);
        CloseEditor();
    }

    private void CloseEditor()
    {
        if (CurrentFocus?.WindowToken is { } token)
            (GetSystemService(InputMethodService) as InputMethodManager)?.HideSoftInputFromWindow(token, 0);
        current = null;
        ShowList();
    }
}
