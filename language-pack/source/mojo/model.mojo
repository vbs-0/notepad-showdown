from std.memory import Pointer


def word_space(value: UInt16) -> Bool:
    return (
        (value >= 9 and value <= 13)
        or value == 0x20
        or value == 0x85
        or value == 0xA0
        or value == 0x1680
        or (value >= 0x2000 and value <= 0x200A)
        or value == 0x2028
        or value == 0x2029
        or value == 0x202F
        or value == 0x205F
        or value == 0x3000
    )


def fold_ascii(value: UInt16) -> UInt16:
    if value >= 65 and value <= 90:
        return value + 32
    return value


@export("foreign_note_words")
def words(text: Pointer[UInt16, MutUntrackedOrigin], length: Int32) abi("C") -> Int32:
    var inside = False
    var count: Int32 = 0
    for index in range(Int(length)):
        var next_word = not word_space(text[unsafe_offset=index])
        if next_word and not inside:
            count += 1
        inside = next_word
    return count


@export("foreign_note_find")
def find(ids: Pointer[Int32, MutUntrackedOrigin], count: Int32, target: Int32) abi("C") -> Int32:
    for index in range(Int(count)):
        if ids[unsafe_offset=index] == target:
            return Int32(index)
    return -1


@export("foreign_note_next")
def next_id(ids: Pointer[Int32, MutUntrackedOrigin], count: Int32) abi("C") -> Int32:
    var last: Int32 = 0
    for index in range(Int(count)):
        if ids[unsafe_offset=index] > last:
            last = ids[unsafe_offset=index]
    if last == 2147483647:
        return 0
    return last + 1


# Returns -1 when Android's Unicode folding is required.
@export("foreign_note_contains")
def contains(
    text: Pointer[UInt16, MutUntrackedOrigin],
    length: Int32,
    query: Pointer[UInt16, MutUntrackedOrigin],
    query_length: Int32,
) abi("C") -> Int32:
    if query_length == 0:
        return 1
    if length < query_length:
        return 0
    for index in range(Int(length)):
        if text[unsafe_offset=index] >= 128:
            return -1
    for index in range(Int(query_length)):
        if query[unsafe_offset=index] >= 128:
            return -1
    for start in range(Int(length - query_length + 1)):
        var index = 0
        while index < Int(query_length):
            if fold_ascii(text[unsafe_offset=start + index]) != fold_ascii(query[unsafe_offset=index]):
                break
            index += 1
        if index == Int(query_length):
            return 1
    return 0
