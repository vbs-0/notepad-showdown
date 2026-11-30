/* AArch64 file storage. The activity serializes access on Android's main thread. */
#ifdef __ANDROID__
#define errno_address __errno
#else
#define errno_address __errno_location
#endif

.equ EINTR, 4
.equ ENOENT, 2
.equ CREATE_EXCLUSIVE, 0xc1   // O_WRONLY | O_CREAT | O_EXCL

.macro address reg, label
    adrp \reg, \label
    add \reg, \reg, :lo12:\label
.endm

.text
.p2align 2
.global note_read
.hidden note_read
.type note_read, %function
/* ssize_t note_read(const char *directory, void *buffer, size_t capacity)
 * Returns the byte count, zero for a missing note, -2 when the buffer fills, or -1 on error.
 * The buffer includes one extra byte to distinguish oversize files from EOF.
 */
note_read:
    stp x29, x30, [sp, #-64]!
    mov x29, sp
    stp x19, x20, [sp, #16]
    stp x21, x22, [sp, #32]
    str x23, [sp, #48]
    mov x19, x1
    mov x20, x2
    mov x21, #0
    mov w1, #0
    bl open
    tbnz w0, #31, .Lread_open_dir_error
    mov w22, w0

    address x1, .Lfilename
    mov w2, #0
    bl openat
    mov w23, w0
    tbz w0, #31, .Lread_loop

    bl errno_address
    ldr w0, [x0]
    cmp w0, #ENOENT
    mov x0, #-1
    csel x21, xzr, x0, eq
    b .Lread_close_dir

.Lread_loop:
    subs x2, x20, x21
    b.eq .Lread_full
    mov w0, w23
    add x1, x19, x21
    bl read
    cbz x0, .Lread_close_file
    tbnz x0, #63, .Lread_interrupted
    add x21, x21, x0
    b .Lread_loop

.Lread_interrupted:
    bl errno_address
    ldr w0, [x0]
    cmp w0, #EINTR
    b.eq .Lread_loop
    b .Lread_error
.Lread_full:
    mov x21, #-2
    b .Lread_close_file

.Lread_error:
    mov x21, #-1
.Lread_close_file:
    mov w0, w23
    bl close
.Lread_close_dir:
    mov w0, w22
    bl close
    b .Lread_return
.Lread_open_dir_error:
    mov x21, #-1
.Lread_return:
    mov x0, x21
    ldp x19, x20, [sp, #16]
    ldp x21, x22, [sp, #32]
    ldr x23, [sp, #48]
    ldp x29, x30, [sp], #64
    ret
.size note_read, .-note_read

.global note_write
.hidden note_write
.type note_write, %function
/* int note_write(const char *directory, const void *data, size_t length)
 * Commits by atomic rename after flushing the new file. Returns 0 or -1.
 */
note_write:
    stp x29, x30, [sp, #-64]!
    mov x29, sp
    stp x19, x20, [sp, #16]
    stp x21, x22, [sp, #32]
    str x23, [sp, #48]
    mov x19, x1
    mov x20, x2
    mov w23, #-1
    mov w1, #0
    bl open
    tbnz w0, #31, .Lwrite_return
    mov w21, w0

    // Remove any temporary file left by a killed process.
    address x1, .Ltempname
    mov w2, #0
    bl unlinkat

    mov w0, w21
    address x1, .Ltempname
    mov w2, #CREATE_EXCLUSIVE
    mov w3, #0600
    bl openat
    tbnz w0, #31, .Lwrite_close_dir
    mov w22, w0

.Lwrite_loop:
    cbz x20, .Lsync_file
    mov w0, w22
    mov x1, x19
    mov x2, x20
    bl write
    cbz x0, .Lwrite_close_failed
    tbnz x0, #63, .Lwrite_interrupted
    add x19, x19, x0
    sub x20, x20, x0
    b .Lwrite_loop

.Lwrite_interrupted:
    bl errno_address
    ldr w0, [x0]
    cmp w0, #EINTR
    b.eq .Lwrite_loop
    b .Lwrite_close_failed

.Lsync_file:
    mov w0, w22
    bl fsync
    cbz w0, .Lfile_synced
    bl errno_address
    ldr w0, [x0]
    cmp w0, #EINTR
    b.eq .Lsync_file
    b .Lwrite_close_failed

.Lfile_synced:
    mov w0, w22
    bl close
    cbnz w0, .Lremove_temp

    mov w0, w21
    address x1, .Ltempname
    mov w2, w21
    address x3, .Lfilename
    bl renameat
    cbnz w0, .Lremove_temp

    mov w23, #0
    // Some filesystems reject directory fsync. The rename already committed.
    mov w0, w21
    bl fsync
    b .Lwrite_close_dir

.Lwrite_close_failed:
    mov w0, w22
    bl close
.Lremove_temp:
    mov w0, w21
    address x1, .Ltempname
    mov w2, #0
    bl unlinkat
.Lwrite_close_dir:
    mov w0, w21
    bl close
.Lwrite_return:
    mov w0, w23
    ldp x19, x20, [sp, #16]
    ldp x21, x22, [sp, #32]
    ldr x23, [sp, #48]
    ldp x29, x30, [sp], #64
    ret
.size note_write, .-note_write

.section .rodata
.Lfilename: .asciz "notes.json"
.Ltempname: .asciz "notes.tmp"
.section .note.GNU-stack,"",%progbits
