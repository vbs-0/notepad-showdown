/* AArch64 JNI entry points for note persistence, ID lookup and word counting. */
.equ JNI_FindClass, 6
.equ JNI_DeleteLocalRef, 23
.equ JNI_GetMethodID, 33
.equ JNI_CallBooleanMethodA, 39
.equ JNI_GetFieldID, 94
.equ JNI_GetIntField, 100
.equ JNI_GetStringLength, 164
.equ JNI_GetStringChars, 165
.equ JNI_ReleaseStringChars, 166
.equ JNI_GetStringUTFChars, 169
.equ JNI_ReleaseStringUTFChars, 170
.equ JNI_GetArrayLength, 171
.equ JNI_GetObjectArrayElement, 173
.equ JNI_NewByteArray, 176
.equ JNI_GetByteArrayElements, 184
.equ JNI_ReleaseByteArrayElements, 192
.equ JNI_SetByteArrayRegion, 208

.macro jni name
    ldr x9, [x19]
    ldr x9, [x9, #(8 * JNI_\name)]
    mov x0, x19
    blr x9
.endm

.macro address register, label
    adrp \register, \label
    add \register, \register, :lo12:\label
.endm

.macro entry name
    .global Java_com_vbs_anotepad_NativeNotes_\name
    .type Java_com_vbs_anotepad_NativeNotes_\name, %function
Java_com_vbs_anotepad_NativeNotes_\name:
.endm

.macro end name
    .size Java_com_vbs_anotepad_NativeNotes_\name, .-Java_com_vbs_anotepad_NativeNotes_\name
.endm

.text
.p2align 2
// byte[] read(String directory); null on an I/O error, empty on the first launch.
entry read
    stp x29, x30, [sp, #-80]!
    mov x29, sp
    stp x19, x20, [sp, #16]
    stp x21, x22, [sp, #32]
    stp x23, x24, [sp, #48]
    str x25, [sp, #64]
    mov x19, x0
    mov x20, x2
    mov x21, #0               // scratch buffer, allocated by realloc
    mov x25, #0               // returned byte array
    mov x22, #4096

    mov x1, x20
    mov x2, #0
    jni GetStringUTFChars
    cbz x0, .Lload_return
    mov x23, x0

.Lload_read:
    mov x0, x21
    mov x1, x22
    bl realloc
    cbz x0, .Lload_cleanup
    mov x21, x0
    mov x0, x23
    mov x1, x21
    mov x2, x22
    bl note_read
    mov x24, x0
    cmn x24, #2
    b.ne .Lload_result
    // A Java byte array is indexed by a signed 32-bit length.
    tbnz x22, #30, .Lload_cleanup
    lsl x22, x22, #1
    b .Lload_read

.Lload_result:
    tbnz x24, #63, .Lload_cleanup
    mov w1, w24
    jni NewByteArray
    cbz x0, .Lload_cleanup
    mov x25, x0
    cbz x24, .Lload_cleanup
    mov x1, x25
    mov w2, #0
    mov w3, w24
    mov x4, x21
    jni SetByteArrayRegion
.Lload_cleanup:
    mov x0, x21
    bl free
    mov x1, x20
    mov x2, x23
    jni ReleaseStringUTFChars
.Lload_return:
    mov x0, x25
    ldp x19, x20, [sp, #16]
    ldp x21, x22, [sp, #32]
    ldp x23, x24, [sp, #48]
    ldr x25, [sp, #64]
    ldp x29, x30, [sp], #80
    ret
end read

// boolean write(String directory, byte[] snapshot)
entry write
    stp x29, x30, [sp, #-80]!
    mov x29, sp
    stp x19, x20, [sp, #16]
    stp x21, x22, [sp, #32]
    stp x23, x24, [sp, #48]
    str x25, [sp, #64]
    mov x19, x0
    mov x20, x2
    mov x21, x3
    mov w25, #0

    mov x1, x20
    mov x2, #0
    jni GetStringUTFChars
    cbz x0, .Lsave_return
    mov x22, x0
    mov x1, x21
    jni GetArrayLength
    mov w23, w0
    mov x24, #0
    cbz w23, .Lsave_store
    mov x1, x21
    mov x2, #0
    jni GetByteArrayElements
    cbz x0, .Lsave_release_path
    mov x24, x0

.Lsave_store:
    mov x0, x22
    mov x1, x24
    mov w2, w23
    bl note_write
    cmp w0, #0
    cset w25, eq
    cbz x24, .Lsave_release_path
    mov x1, x21
    mov x2, x24
    mov w3, #2                  // JNI_ABORT: the snapshot is read-only.
    jni ReleaseByteArrayElements
.Lsave_release_path:
    mov x1, x20
    mov x2, x22
    jni ReleaseStringUTFChars
.Lsave_return:
    mov w0, w25
    ldp x19, x20, [sp, #16]
    ldp x21, x22, [sp, #32]
    ldp x23, x24, [sp, #48]
    ldr x25, [sp, #64]
    ldp x29, x30, [sp], #80
    ret
end write

// A zero search ID selects allocation mode. All on-disk note IDs are positive.
entry nextId
    mov w3, #0
    b .Lscan
end nextId

entry find
.Lscan:
    stp x29, x30, [sp, #-96]!
    mov x29, sp
    stp x19, x20, [sp, #16]
    stp x21, x22, [sp, #32]
    stp x23, x24, [sp, #48]
    stp x25, x26, [sp, #64]
    str x27, [sp, #80]
    mov x19, x0
    mov x20, x2
    mov w21, w3                 // Search target, or zero to get max ID + 1.
    mov w22, #0                 // Array index.
    mov w23, #0                 // Maximum ID.
    mov w27, #-1

    mov x1, x20
    jni GetArrayLength
    mov w24, w0
    cbz w24, .Lscan_finish
    address x1, .Lnote_class
    jni FindClass
    cbz x0, .Lscan_return
    mov x1, x0
    address x2, .Lid
    address x3, .Lint_sig
    jni GetFieldID
    cbz x0, .Lscan_return
    mov x25, x0

.Lscan_item:
    mov x1, x20
    mov w2, w22
    jni GetObjectArrayElement
    cbz x0, .Lscan_return
    mov x26, x0
    mov x1, x26
    mov x2, x25
    jni GetIntField
    mov w27, w0
    mov x1, x26
    jni DeleteLocalRef

    cbz w21, .Lscan_max
    cmp w27, w21
    b.ne .Lscan_next
    mov w27, w22
    b .Lscan_return
.Lscan_max:
    cmp w27, w23
    csel w23, w27, w23, gt
.Lscan_next:
    mov w27, #-1
    add w22, w22, #1
    cmp w22, w24
    b.lt .Lscan_item
.Lscan_finish:
    cbnz w21, .Lscan_return
    adds w27, w23, #1
    csel w27, wzr, w27, vs       // Zero indicates that IDs are exhausted.
.Lscan_return:
    mov w0, w27
    ldp x19, x20, [sp, #16]
    ldp x21, x22, [sp, #32]
    ldp x23, x24, [sp, #48]
    ldp x25, x26, [sp, #64]
    ldr x27, [sp, #80]
    ldp x29, x30, [sp], #96
    ret
end find

// Count whitespace-delimited runs in UTF-16. Surrogate pairs stay inside a word.
entry wordCount
    stp x29, x30, [sp, #-64]!
    mov x29, sp
    stp x19, x20, [sp, #16]
    stp x21, x22, [sp, #32]
    str x23, [sp, #48]
    mov x19, x0
    mov x20, x2
    mov w23, #0
    mov x1, x20
    jni GetStringLength
    cbz w0, .Lcount_return
    mov w21, w0
    mov x1, x20
    mov x2, #0
    jni GetStringChars
    cbz x0, .Lcount_return
    mov x22, x0
    mov w11, #0                // Previous code unit was part of a word.
.Lcount_step:
    ldrh w9, [x0], #2
    cmp w9, #0x20
    b.eq .Lcount_gap
    sub w10, w9, #9
    cmp w10, #4
    b.ls .Lcount_gap
    cmp w9, #0x85
    b.eq .Lcount_gap
    cmp w9, #0xa0
    b.eq .Lcount_gap
    mov w10, #0x1680
    cmp w9, w10
    b.eq .Lcount_gap
    sub w10, w9, #2, lsl #12
    cmp w10, #10
    b.ls .Lcount_gap
    cmp w10, #0x28
    b.eq .Lcount_gap
    cmp w10, #0x29
    b.eq .Lcount_gap
    cmp w10, #0x2f
    b.eq .Lcount_gap
    cmp w10, #0x5f
    b.eq .Lcount_gap
    cmp w9, #3, lsl #12
    b.eq .Lcount_gap
    eor w10, w11, #1
    add w23, w23, w10
    mov w11, #1
    b .Lcount_next
.Lcount_gap:
    mov w11, #0
.Lcount_next:
    subs w21, w21, #1
    b.ne .Lcount_step
    mov x1, x20
    mov x2, x22
    jni ReleaseStringChars
.Lcount_return:
    mov w0, w23
    ldp x19, x20, [sp, #16]
    ldp x21, x22, [sp, #32]
    ldr x23, [sp, #48]
    ldp x29, x30, [sp], #64
    ret
end wordCount

// Try ASCII directly, then preserve String.regionMatches semantics for Unicode.
entry matches
    stp x29, x30, [sp, #-80]!
    mov x29, sp
    stp x19, x20, [sp, #16]
    stp x21, x22, [sp, #32]
    stp x23, x24, [sp, #48]
    str x25, [sp, #64]
    mov x19, x0
    mov x20, x2
    mov x21, x3
    mov x22, x4

    mov x1, x22
    jni GetStringLength
    mov w24, w0
    mov w25, #1
    cbz w24, .Lfast_result
    mov x1, x22
    mov x2, #0
    jni GetStringChars
    mov w25, #0
    cbz x0, .Lfast_result
    mov x23, x0

    mov w1, w24
    bl ascii_only
    mov w25, #-1
    cbz w0, .Lfast_release_query

    mov x0, x19
    mov x1, x20
    mov x2, x23
    mov w3, w24
    bl probe_ascii_field
    mov w25, w0
    cbnz w25, .Lfast_release_query

    mov x0, x19
    mov x1, x21
    mov x2, x23
    mov w3, w24
    bl probe_ascii_field
    mov w25, w0

.Lfast_release_query:
    mov x1, x22
    mov x2, x23
    jni ReleaseStringChars
.Lfast_result:
    cmp w25, #-1
    b.eq .Lfast_unicode
    // -2 means GetStringChars failed with a pending JNI exception.
    cmp w25, #1
    cset w0, eq
    b .Lfast_epilogue
.Lfast_unicode:
    mov x0, x19
    mov x2, x20
    mov x3, x21
    mov x4, x22
    bl .Lmatch_unicode
.Lfast_epilogue:
    ldp x19, x20, [sp, #16]
    ldp x21, x22, [sp, #32]
    ldp x23, x24, [sp, #48]
    ldr x25, [sp, #64]
    ldp x29, x30, [sp], #80
    ret
end matches

// ascii_only(char16_t *text, int length)
.type ascii_only, %function
ascii_only:
    cmp w1, #8
    b.lo .Lascii_tail
.Lascii_vector:
    ldr q0, [x0], #16
    umaxv h0, v0.8h
    umov w2, v0.h[0]
    cmp w2, #127
    b.hi .Lascii_no
    sub w1, w1, #8
    cmp w1, #8
    b.hs .Lascii_vector
.Lascii_tail:
    cbz w1, .Lascii_yes
    ldrh w2, [x0], #2
    cmp w2, #127
    b.hi .Lascii_no
    sub w1, w1, #1
    b .Lascii_tail
.Lascii_yes:
    mov w0, #1
    ret
.Lascii_no:
    mov w0, #0
    ret
.size ascii_only, .-ascii_only

// probe_ascii_field(env, String field, char16_t *query, int queryLength)
// Returns 1 for a match, 0 for a miss, -1 for Unicode, -2 for a JNI failure.
.type probe_ascii_field, %function
probe_ascii_field:
    stp x29, x30, [sp, #-80]!
    mov x29, sp
    stp x19, x20, [sp, #16]
    stp x21, x22, [sp, #32]
    stp x23, x24, [sp, #48]
    str x25, [sp, #64]
    mov x19, x0
    mov x20, x1
    mov x21, x2
    mov w22, w3
    jni GetStringLength
    mov w23, w0
    mov w25, #0
    cmp w23, w22
    b.lt .Lprobe_return
    mov x1, x20
    mov x2, #0
    jni GetStringChars
    mov w25, #-2
    cbz x0, .Lprobe_return
    mov x24, x0

    mov w1, w23
    bl ascii_only
    mov w25, #-1
    cbz w0, .Lprobe_release
    mov x0, x24
    mov w1, w23
    mov x2, x21
    mov w3, w22
    bl ascii_contains
    mov w25, w0
.Lprobe_release:
    mov x1, x20
    mov x2, x24
    jni ReleaseStringChars
.Lprobe_return:
    mov w0, w25
    ldp x19, x20, [sp, #16]
    ldp x21, x22, [sp, #32]
    ldp x23, x24, [sp, #48]
    ldr x25, [sp, #64]
    ldp x29, x30, [sp], #80
    ret
.size probe_ascii_field, .-probe_ascii_field

.macro fold_ascii value, folded, scratch
    orr \folded, \value, #32
    sub \scratch, \folded, #97
    cmp \scratch, #25
    csel \value, \folded, \value, ls
.endm

// ascii_contains(text, textLength, query, queryLength).
// Both inputs are ASCII UTF-16, and 0 < queryLength <= textLength.
.type ascii_contains, %function
ascii_contains:
    sub w1, w1, w3
    add x4, x0, w1, uxtw #1
    ldrh w8, [x2]
    fold_ascii w8, w9, w10
.Lascii_start:
    ldrh w5, [x0]
    fold_ascii w5, w6, w10
    cmp w5, w8
    b.ne .Lascii_advance
    mov w11, #1
.Lascii_compare:
    cmp w11, w3
    b.eq .Lascii_found
    ldrh w5, [x0, w11, uxtw #1]
    ldrh w6, [x2, w11, uxtw #1]
    fold_ascii w5, w7, w10
    fold_ascii w6, w7, w10
    cmp w5, w6
    b.ne .Lascii_advance
    add w11, w11, #1
    b .Lascii_compare
.Lascii_advance:
    add x0, x0, #2
    cmp x0, x4
    b.ls .Lascii_start
    mov w0, #0
    ret
.Lascii_found:
    mov w0, #1
    ret
.size ascii_contains, .-ascii_contains

// Reuse Java's Unicode case handling for text outside the ASCII fast path.
.Lmatch_unicode:
    stp x29, x30, [sp, #-128]!
    mov x29, sp
    stp x19, x20, [sp, #16]
    stp x21, x22, [sp, #32]
    stp x23, x24, [sp, #48]
    stp x25, x26, [sp, #64]
    // Five jvalue slots at sp+80: ignoreCase, thisOffset, other, otherOffset, len.
    mov x19, x0
    mov x20, x2
    mov x21, x3
    mov x22, x4
    mov x1, x22
    jni GetStringLength
    mov w23, w0
    cbz w23, .Lmatch_yes

    address x1, .Lstring_class
    jni FindClass
    cbz x0, .Lmatch_no
    mov x1, x0
    address x2, .Lregion_matches
    address x3, .Lregion_sig
    jni GetMethodID
    cbz x0, .Lmatch_no
    mov x24, x0
    mov x0, #1
    str x0, [sp, #80]
    stp x22, xzr, [sp, #96]
    str x23, [sp, #112]

.Lmatch_field:
    mov x1, x20
    jni GetStringLength
    subs w25, w0, w23
    b.lt .Lmatch_next_field
    mov w26, #0
.Lmatch_window:
    str x26, [sp, #88]
    mov x1, x20
    mov x2, x24
    add x3, sp, #80
    jni CallBooleanMethodA
    cbnz w0, .Lmatch_yes
    add w26, w26, #1
    cmp w26, w25
    b.le .Lmatch_window
.Lmatch_next_field:
    cbz x21, .Lmatch_no
    mov x20, x21
    mov x21, #0
    b .Lmatch_field
.Lmatch_no:
    mov w0, #0
    b .Lmatch_return
.Lmatch_yes:
    mov w0, #1
.Lmatch_return:
    ldp x19, x20, [sp, #16]
    ldp x21, x22, [sp, #32]
    ldp x23, x24, [sp, #48]
    ldp x25, x26, [sp, #64]
    ldp x29, x30, [sp], #128
    ret

.section .rodata
.Lstring_class: .asciz "java/lang/String"
.Lregion_matches: .asciz "regionMatches"
.Lregion_sig: .asciz "(ZILjava/lang/String;II)Z"
.Lnote_class: .asciz "com/vbs/anotepad/Note"
.Lid: .asciz "id"
.Lint_sig: .asciz "I"
.section .note.GNU-stack,"",%progbits
