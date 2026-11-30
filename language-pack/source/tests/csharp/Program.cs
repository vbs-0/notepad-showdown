using Showdown.CSharp;

var dir = Directory.CreateTempSubdirectory("showdown-csharp");
try
{
    var store = new NoteStore(dir.FullName);
    if (store.Read().Count != 0) throw new Exception("Empty store read");
    var note = new Note { Id = 2, Title = "ABC", Body = "a\u2003😀 తెలుగు" };
    if (!NoteStore.Matches(note, "Bc") || NoteStore.Matches(note, "missing"))
        throw new Exception("Search");
    if (NoteStore.CountWords(note.Body) != 3) throw new Exception("Word count");
    if (!store.Write(new List<Note> { note })) throw new Exception("Save");
    var load = store.Read().Single();
    if (load.Title != note.Title || load.Body != note.Body || load.Id != 2)
        throw new Exception("UTF-8 snapshot roundtrip");
    if (!store.Write(new List<Note>()) || store.Read().Count != 0)
        throw new Exception("Delete");
    Console.WriteLine("C# search, Unicode word count, and JSON snapshot checks passed");
}
finally
{
    dir.Delete(recursive: true);
}
