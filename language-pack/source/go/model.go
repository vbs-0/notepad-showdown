package main

/*
#include <stdint.h>
*/
import "C"

import "unsafe"

func wordSpace(c uint16) bool {
	return c >= 9 && c <= 13 || c == 0x20 || c == 0x85 || c == 0xa0 ||
		c == 0x1680 || c >= 0x2000 && c <= 0x200a || c == 0x2028 ||
		c == 0x2029 || c == 0x202f || c == 0x205f || c == 0x3000
}

func foldAscii(c uint16) uint16 {
	if c >= 'A' && c <= 'Z' {
		return c + 'a' - 'A'
	}
	return c
}

func contains(text, query []uint16) int32 {
	if len(query) == 0 {
		return 1
	}
	if len(text) < len(query) {
		return 0
	}
	for _, field := range [][]uint16{text, query} {
		for _, c := range field {
			if c >= 128 {
				return -1
			}
		}
	}
	first := foldAscii(query[0])
	for offset := 0; offset <= len(text)-len(query); offset++ {
		if foldAscii(text[offset]) != first {
			continue
		}
		i := 1
		for i < len(query) && foldAscii(text[offset+i]) == foldAscii(query[i]) {
			i++
		}
		if i == len(query) {
			return 1
		}
	}
	return 0
}

func words(text []uint16) int32 {
	var count int32
	inside := false
	for _, c := range text {
		next := !wordSpace(c)
		if next && !inside {
			count++
		}
		inside = next
	}
	return count
}

func utf16View(text *C.uint16_t, length C.int32_t) []uint16 {
	return unsafe.Slice((*uint16)(unsafe.Pointer(text)), int(length))
}

//export foreign_note_words
func foreign_note_words(text *C.uint16_t, length C.int32_t) C.int32_t {
	return C.int32_t(words(utf16View(text, length)))
}

//export foreign_note_contains
func foreign_note_contains(text *C.uint16_t, length C.int32_t,
	query *C.uint16_t, queryLength C.int32_t) C.int32_t {
	return C.int32_t(contains(utf16View(text, length), utf16View(query, queryLength)))
}

//export foreign_note_find
func foreign_note_find(ids *C.int32_t, length C.int32_t, target C.int32_t) C.int32_t {
	for i, id := range unsafe.Slice(ids, int(length)) {
		if id == target {
			return C.int32_t(i)
		}
	}
	return -1
}

//export foreign_note_next
func foreign_note_next(ids *C.int32_t, length C.int32_t) C.int32_t {
	var highest C.int32_t
	for _, id := range unsafe.Slice(ids, int(length)) {
		if id > highest {
			highest = id
		}
	}
	if highest == 2147483647 {
		return 0
	}
	return highest + 1
}

func main() {}
