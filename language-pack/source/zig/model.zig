fn wordSpace(c: u16) bool {
    return (c >= 9 and c <= 13) or c == 0x20 or c == 0x85 or c == 0xa0 or
        c == 0x1680 or (c >= 0x2000 and c <= 0x200a) or c == 0x2028 or
        c == 0x2029 or c == 0x202f or c == 0x205f or c == 0x3000;
}

fn foldAscii(c: u16) u16 {
    return if (c >= 'A' and c <= 'Z') c + ('a' - 'A') else c;
}

fn isAscii(text: []const u16) bool {
    for (text) |c| {
        if (c >= 128) return false;
    }
    return true;
}

export fn foreign_note_words(ptr: [*]const u16, length: i32) i32 {
    var count: i32 = 0;
    var inside = false;
    for (ptr[0..@intCast(length)]) |c| {
        const next = !wordSpace(c);
        if (next and !inside) count += 1;
        inside = next;
    }
    return count;
}

export fn foreign_note_contains(ptr: [*]const u16, length: i32, needle: [*]const u16, needle_length: i32) i32 {
    if (needle_length == 0) return 1;
    if (length < needle_length) return 0;
    const text = ptr[0..@intCast(length)];
    const query = needle[0..@intCast(needle_length)];
    if (!isAscii(text) or !isAscii(query)) return -1;
    const first = foldAscii(query[0]);
    for (0..text.len - query.len + 1) |start| {
        if (foldAscii(text[start]) != first) continue;
        var i: usize = 1;
        while (i < query.len and foldAscii(text[start + i]) == foldAscii(query[i])) : (i += 1) {}
        if (i == query.len) return 1;
    }
    return 0;
}

export fn foreign_note_find(ids: [*]const i32, length: i32, target: i32) i32 {
    for (ids[0..@intCast(length)], 0..) |id, index| {
        if (id == target) return @intCast(index);
    }
    return -1;
}

export fn foreign_note_next(ids: [*]const i32, length: i32) i32 {
    var max: i32 = 0;
    for (ids[0..@intCast(length)]) |id| max = @max(max, id);
    return if (max == 2147483647) 0 else max + 1;
}
