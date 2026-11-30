# JNI passes UTF-16 little-endian strings so Ruby receives the same code units.
def find_note_id(ids, id)
  index = 0
  while index < ids.length
    return index if ids[index] == id
    index += 1
  end
  -1
end

def next_note_id(ids)
  highest = 0
  ids.each { |id| highest = id if id > highest }
  highest == 2_147_483_647 ? 0 : highest + 1
end

def word_space?(c)
  (c >= 9 && c <= 13) || c == 0x20 || c == 0x85 || c == 0xa0 ||
    c == 0x1680 || (c >= 0x2000 && c <= 0x200a) ||
    c == 0x2028 || c == 0x2029 || c == 0x202f || c == 0x205f || c == 0x3000
end

def note_word_count(body)
  count = 0
  in_word = false
  body.unpack('v*').each do |unit|
    next_word = !word_space?(unit)
    count += 1 if next_word && !in_word
    in_word = next_word
  end
  count
end

def ascii_fold(units)
  return nil if units.any? { |c| c >= 128 }
  units.pack('C*').downcase
end

# A -1 result delegates case folding to Android if the input is Unicode.
def note_matches(title, body, needle)
  query_units = needle.unpack('v*')
  return 1 if query_units.empty?
  query = ascii_fold(query_units)
  return -1 if query.nil?
  [title, body].each do |field|
    next if field.bytesize < needle.bytesize
    text = ascii_fold(field.unpack('v*'))
    return -1 if text.nil?
    return 1 if text.include?(query)
  end
  0
end
