#define _GNU_SOURCE
#include "core.h"
#include <errno.h>
#include <fcntl.h>
#include <limits.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/stat.h>
#include <unistd.h>

static const char *const snapshot_name = "notes.json";
static const char *const temp_name = "notes.tmp";

static int sync_file(int fd) {
    int result;
    do {
        result = fsync(fd);
    } while (result == -1 && errno == EINTR);
    return result;
}

JNIEXPORT jbyteArray JNICALL CORE(read)(JNIEnv *env, jclass cls, jstring path) {
    (void)cls;
    const char *directory = J(env, GetStringUTFChars, path, NULL);
    if (!directory) return NULL;
    int dir = open(directory, O_RDONLY | O_DIRECTORY | O_CLOEXEC);
    J(env, ReleaseStringUTFChars, path, directory);
    if (dir < 0) return NULL;

    int file = openat(dir, snapshot_name, O_RDONLY | O_CLOEXEC);
    int open_error = errno;
    close(dir);
    if (file < 0) return open_error == ENOENT ? J(env, NewByteArray, 0) : NULL;

    uint8_t *bytes = NULL;
    size_t length = 0;
    size_t capacity = 0;
    jbyteArray result = NULL;
    while (true) {
        if (length == capacity) {
            if (capacity == INT_MAX) {
                unsigned char extra;
                ssize_t end;
                do { end = read(file, &extra, 1); } while (end < 0 && errno == EINTR);
                if (end == 0) goto loaded;
                goto finish;
            }
            capacity = capacity == 0 ? 4096 : capacity > INT_MAX / 2 ? INT_MAX : capacity * 2;
            uint8_t *next = realloc(bytes, capacity);
            if (!next) goto finish;
            bytes = next;
        }
        ssize_t n = read(file, bytes + length, capacity - length);
        if (n == 0) break;
        if (n < 0 && errno == EINTR) continue;
        if (n < 0) goto finish;
        length += (size_t)n;
    }
loaded:
    result = J(env, NewByteArray, (jsize)length);
    if (result && length) J(env, SetByteArrayRegion, result, 0, (jsize)length, (const jbyte *)bytes);
finish:
    free(bytes);
    close(file);
    return result;
}

JNIEXPORT jboolean JNICALL CORE(write)(JNIEnv *env, jclass cls, jstring path, jbyteArray snapshot) {
    (void)cls;
    const char *directory = J(env, GetStringUTFChars, path, NULL);
    if (!directory) return JNI_FALSE;
    int dir = open(directory, O_RDONLY | O_DIRECTORY | O_CLOEXEC);
    J(env, ReleaseStringUTFChars, path, directory);
    if (dir < 0) return JNI_FALSE;

    jsize length = J(env, GetArrayLength, snapshot);
    jbyte *bytes = length ? J(env, GetByteArrayElements, snapshot, NULL) : NULL;
    if (length && !bytes) {
        close(dir);
        return JNI_FALSE;
    }

    unlinkat(dir, temp_name, 0);
    int fd = openat(dir, temp_name, O_WRONLY | O_CREAT | O_EXCL | O_CLOEXEC, 0600);
    bool ok = fd >= 0;
    if (ok) {
        size_t offset = 0;
        while (offset < (size_t)length) {
            ssize_t n = write(fd, bytes + offset, (size_t)length - offset);
            if (n < 0 && errno == EINTR) continue;
            if (n <= 0) { ok = false; break; }
            offset += (size_t)n;
        }
        if (ok) ok = sync_file(fd) == 0;
        if (close(fd) != 0) ok = false;
        if (ok) ok = renameat(dir, temp_name, dir, snapshot_name) == 0;
        if (ok) sync_file(dir);
        else unlinkat(dir, temp_name, 0);
    }
    if (bytes) J(env, ReleaseByteArrayElements, snapshot, bytes, JNI_ABORT);
    close(dir);
    return ok ? JNI_TRUE : JNI_FALSE;
}
