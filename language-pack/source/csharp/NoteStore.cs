using System.Text.Json;
using System.Text.Json.Serialization;

namespace Showdown.CSharp;

public sealed class Note
{
    [JsonPropertyName("id")] public int Id { get; set; }
    [JsonPropertyName("updated")] public long Updated { get; set; }
    [JsonPropertyName("title")] public string Title { get; set; } = "";
    [JsonPropertyName("body")] public string Body { get; set; } = "";
}

[JsonSerializable(typeof(List<Note>))]
internal partial class NotesJson : JsonSerializerContext;

internal sealed class NoteStore(string directory)
{
    private string Snapshot => Path.Combine(directory, "notes.json");

    public List<Note> Read()
    {
        try
        {
            using var stream = File.OpenRead(Snapshot);
            var notes = JsonSerializer.Deserialize(stream, NotesJson.Default.ListNote)
                ?? throw new JsonException("Expected a note list");
            if (notes.Any(note => note is null || note.Id < 1 || note.Title is null || note.Body is null))
                throw new JsonException("Invalid note");
            return notes;
        }
        catch (FileNotFoundException) when (Directory.Exists(directory))
        {
            return new List<Note>();
        }
    }

    public bool Write(List<Note> notes)
    {
        string temporary = Path.Combine(directory, $"notes-{Guid.NewGuid():N}.tmp");
        try
        {
            using (var stream = File.Open(temporary, FileMode.CreateNew, FileAccess.Write, FileShare.None))
            {
                JsonSerializer.Serialize(stream, notes, NotesJson.Default.ListNote);
                stream.Flush(true);
            }
            File.Move(temporary, Snapshot, true);
            return true;
        }
        catch (IOException)
        {
            return false;
        }
        catch (UnauthorizedAccessException)
        {
            return false;
        }
        finally
        {
            try { File.Delete(temporary); }
            catch (IOException) {}
            catch (UnauthorizedAccessException) {}
        }
    }

    public static bool Matches(Note note, string query) =>
        note.Title.Contains(query, StringComparison.OrdinalIgnoreCase) ||
        note.Body.Contains(query, StringComparison.OrdinalIgnoreCase);

    public static int CountWords(string body)
    {
        int count = 0;
        bool inWord = false;
        foreach (char value in body)
        {
            bool next = !char.IsWhiteSpace(value);
            if (next && !inWord) ++count;
            inWord = next;
        }
        return count;
    }
}
