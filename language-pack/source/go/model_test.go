package main

import "testing"

func TestSearchAndWordCount(t *testing.T) {
	if contains([]uint16{'[', 'A', 'a', 'A', 'b'}, []uint16{'a', 'a', 'B'}) != 1 {
		t.Fatal("case insensitive search or overlapping match failed")
	}
	if contains([]uint16{'['}, []uint16{'{'}) != 0 {
		t.Fatal("ASCII folding changed punctuation")
	}
	if contains([]uint16{0x212a}, []uint16{'K'}) != -1 {
		t.Fatal("Unicode input must go through Java fallback")
	}
	body := []uint16{'a', 0x2003, 0xd83d, 0xde00, 0x20, 0x0c24, 0x0c46}
	if words(body) != 3 {
		t.Fatal("Unicode whitespace or surrogate pair was miscounted")
	}
}
