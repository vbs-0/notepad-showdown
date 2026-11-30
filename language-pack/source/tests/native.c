/* Exercise the compiled AArch64 JNI model through a minimal JNI test table. */
#include <assert.h>
#include <ctype.h>
#include <jni.h>
#include <limits.h>
#include <stddef.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>
#ifdef SHOWDOWN_BENCH
#include <stdint.h>
#include <time.h>
#endif

typedef struct {
    union {
        const char *path;
        jobject *items;
        const jchar *text;
        jbyte *bytes;
        int id;
    } value;
    jsize length;
} Object;

static Object *obj(jobject handle) {
    return (Object *)handle;
}

#define SLOT(method, index) \
    _Static_assert(offsetof(struct JNINativeInterface, method) == (index) * sizeof(void *), #method)
SLOT(FindClass, 6);
SLOT(DeleteLocalRef, 23);
SLOT(GetMethodID, 33);
SLOT(CallBooleanMethodA, 39);
SLOT(GetFieldID, 94);
SLOT(GetIntField, 100);
SLOT(GetStringLength, 164);
SLOT(GetStringChars, 165);
SLOT(ReleaseStringChars, 166);
SLOT(GetStringUTFChars, 169);
SLOT(ReleaseStringUTFChars, 170);
SLOT(GetArrayLength, 171);
SLOT(GetObjectArrayElement, 173);
SLOT(NewByteArray, 176);
SLOT(GetByteArrayElements, 184);
SLOT(ReleaseByteArrayElements, 192);
SLOT(SetByteArrayRegion, 208);

static jclass find_class(JNIEnv *env, const char *name) {
    assert(!strcmp(name, "com/vbs/anotepad/Note") || !strcmp(name, "java/lang/String") || !strcmp(name, "java/lang/IllegalStateException"));
    return (jclass)1;
}

static void delete_ref(JNIEnv *env, jobject value) { assert(value != NULL); }

static jint throw_new(JNIEnv *env, jclass type, const char *message) {
    fprintf(stderr, "JNI test received exception: %s\n", message);
    abort();
}

static jmethodID find_method(JNIEnv *env, jclass type, const char *name, const char *signature) {
    assert(type && !strcmp(name, "regionMatches") && !strcmp(signature, "(ZILjava/lang/String;II)Z"));
    return (jmethodID)1;
}

static unsigned region_calls;

static jboolean call_match(JNIEnv *env, jobject value, jmethodID method, const jvalue *args) {
    assert(method && args[0].z && args[3].i == 0);
    region_calls++;
    Object *text = obj(value);
    Object *query = obj(args[2].l);
    jsize offset = args[1].i;
    assert(offset >= 0 && offset + args[4].i <= text->length && args[4].i == query->length);
    for (jsize i = 0; i < query->length; i++) {
        jchar a = text->value.text[offset + i];
        jchar b = query->value.text[i];
        // Include Kelvin sign folding to catch loss of Unicode fallback.
        if (a == 0x212a) a = 'k';
        if (b == 0x212a) b = 'k';
        if (a != b && (a > 127 || b > 127 || tolower(a) != tolower(b))) return JNI_FALSE;
    }
    return JNI_TRUE;
}

static jfieldID find_field(JNIEnv *env, jclass type, const char *name, const char *signature) {
    assert(type && !strcmp(name, "id") && !strcmp(signature, "I"));
    return (jfieldID)1;
}

static jint get_id(JNIEnv *env, jobject value, jfieldID field) {
    assert(field);
    return obj(value)->value.id;
}

static jsize length(JNIEnv *env, jobject value) { return obj(value)->length; }

static const jchar *get_chars(JNIEnv *env, jstring value, jboolean *copied) {
    assert(!copied);
    return obj(value)->value.text;
}

static void release_chars(JNIEnv *env, jstring value, const jchar *chars) {
    assert(chars == obj(value)->value.text);
}

static const char *get_path(JNIEnv *env, jstring value, jboolean *copied) {
    assert(!copied);
    return obj(value)->value.path;
}

static void release_path(JNIEnv *env, jstring value, const char *path) {
    assert(path == obj(value)->value.path);
}

static jobject get_item(JNIEnv *env, jobjectArray array, jsize index) {
    assert(index >= 0 && index < obj(array)->length);
    return obj(array)->value.items[index];
}

static jbyteArray new_bytes(JNIEnv *env, jsize size) {
    Object *result = calloc(1, sizeof(*result));
    assert(result);
    result->length = size;
    if (size) {
        result->value.bytes = malloc(size);
        assert(result->value.bytes);
    }
    return (jbyteArray)result;
}

static jbyte *get_bytes(JNIEnv *env, jbyteArray value, jboolean *copied) {
    assert(!copied);
    return obj(value)->value.bytes;
}

static void release_bytes(JNIEnv *env, jbyteArray value, jbyte *bytes, jint mode) {
    assert(bytes == obj(value)->value.bytes && mode == JNI_ABORT);
}

static void put_bytes(JNIEnv *env, jbyteArray value, jsize offset, jsize size, const jbyte *bytes) {
    assert(offset == 0 && size == obj(value)->length);
    memcpy(obj(value)->value.bytes, bytes, size);
}

static const struct JNINativeInterface functions = {
    .FindClass = find_class,
    .DeleteLocalRef = delete_ref,
    .ThrowNew = throw_new,
    .GetMethodID = find_method,
    .CallBooleanMethodA = call_match,
    .GetFieldID = find_field,
    .GetIntField = get_id,
    .GetStringLength = length,
    .GetStringChars = get_chars,
    .ReleaseStringChars = release_chars,
    .GetStringUTFChars = get_path,
    .ReleaseStringUTFChars = release_path,
    .GetArrayLength = length,
    .GetObjectArrayElement = get_item,
    .NewByteArray = new_bytes,
    .GetByteArrayElements = get_bytes,
    .ReleaseByteArrayElements = release_bytes,
    .SetByteArrayRegion = put_bytes,
};

extern jbyteArray Java_com_vbs_anotepad_NativeNotes_read(JNIEnv *, jclass, jstring);
extern jboolean Java_com_vbs_anotepad_NativeNotes_write(JNIEnv *, jclass, jstring, jbyteArray);
extern jint Java_com_vbs_anotepad_NativeNotes_find(JNIEnv *, jclass, jobjectArray, jint);
extern jint Java_com_vbs_anotepad_NativeNotes_nextId(JNIEnv *, jclass, jobjectArray);
extern jint Java_com_vbs_anotepad_NativeNotes_wordCount(JNIEnv *, jclass, jstring);
extern jboolean Java_com_vbs_anotepad_NativeNotes_matches(JNIEnv *, jclass, jstring, jstring, jstring);

static void check_snapshot(JNIEnv *env, Object *directory, Object *expected) {
    Object *actual = obj(Java_com_vbs_anotepad_NativeNotes_read(env, NULL, (jstring)directory));
    assert(actual && actual->length == expected->length);
    assert(!actual->length || !memcmp(actual->value.bytes, expected->value.bytes, actual->length));
    free(actual->value.bytes);
    free(actual);
}

int main(void) {
    JNIEnv env = &functions;
    Object second = {.value.id = 2};
    Object fifth = {.value.id = 5};
    jobject entries[] = {(jobject)&second, (jobject)&fifth};
    Object list = {.value.items = entries, .length = 2};
    Object empty = {0};

    assert(Java_com_vbs_anotepad_NativeNotes_nextId(&env, NULL, (jobjectArray)&empty) == 1);
    assert(Java_com_vbs_anotepad_NativeNotes_nextId(&env, NULL, (jobjectArray)&list) == 6);
    assert(Java_com_vbs_anotepad_NativeNotes_find(&env, NULL, (jobjectArray)&list, 5) == 1);
    assert(Java_com_vbs_anotepad_NativeNotes_find(&env, NULL, (jobjectArray)&list, 9) == -1);
    fifth.value.id = INT_MAX;
    assert(Java_com_vbs_anotepad_NativeNotes_nextId(&env, NULL, (jobjectArray)&list) == 0);

    const jchar title_text[] = {'A', 'B', 'C'};
    const jchar body_text[] = {' ', 'a', 0x2003, 0x0c24, 0x0c46, ' ', 0xd83d, 0xde00, '\n'};
    const jchar query_text[] = {'b', 'c'};
    const jchar emoji[] = {0xd83d, 0xde00};
    const jchar miss[] = {'z'};
    Object title = {.value.text = title_text, .length = 3};
    Object body = {.value.text = body_text, .length = 9};
    Object query = {.value.text = query_text, .length = 2};
    Object body_query = {.value.text = emoji, .length = 2};
    Object no_match = {.value.text = miss, .length = 1};
    assert(Java_com_vbs_anotepad_NativeNotes_wordCount(&env, NULL, (jstring)&empty) == 0);
    assert(Java_com_vbs_anotepad_NativeNotes_wordCount(&env, NULL, (jstring)&body) == 3);
    assert(Java_com_vbs_anotepad_NativeNotes_matches(&env, NULL, (jstring)&title, (jstring)&body, (jstring)&query));
    assert(Java_com_vbs_anotepad_NativeNotes_matches(&env, NULL, (jstring)&title, (jstring)&body, (jstring)&body_query));
    assert(!Java_com_vbs_anotepad_NativeNotes_matches(&env, NULL, (jstring)&title, (jstring)&body, (jstring)&no_match));

    const jchar mixed_text[] = {'[', 'A', 'a', 'A', 'b'};
    const jchar overlapping_text[] = {'a', 'A', 'b'};
    const jchar brace_text[] = {'{'};
    const jchar kelvin_text[] = {0x212a};
    const jchar letter_k[] = {'K'};
    Object mixed = {.value.text = mixed_text, .length = 5};
    Object overlapping = {.value.text = overlapping_text, .length = 3};
    Object brace = {.value.text = brace_text, .length = 1};
    Object kelvin = {.value.text = kelvin_text, .length = 1};
    Object k = {.value.text = letter_k, .length = 1};
    assert(Java_com_vbs_anotepad_NativeNotes_matches(&env, NULL, (jstring)&mixed, (jstring)&empty, (jstring)&overlapping));
    assert(!Java_com_vbs_anotepad_NativeNotes_matches(&env, NULL, (jstring)&mixed, (jstring)&empty, (jstring)&brace));
    assert(Java_com_vbs_anotepad_NativeNotes_matches(&env, NULL, (jstring)&kelvin, (jstring)&empty, (jstring)&k));

    jchar long_ascii_text[8192];
    for (size_t i = 0; i < 8192; i++) long_ascii_text[i] = 'a';
    const jchar absent_text[] = {'z', 'z', 'z', 'z'};
    Object long_ascii = {.value.text = long_ascii_text, .length = 8192};
    Object absent = {.value.text = absent_text, .length = 4};
    region_calls = 0;
    assert(!Java_com_vbs_anotepad_NativeNotes_matches(&env, NULL, (jstring)&empty, (jstring)&long_ascii, (jstring)&absent));
#ifdef BASELINE_SEARCH
    assert(region_calls == 8189);
#else
    assert(region_calls == 0);
#endif
    printf("Java regionMatches callbacks for one 8,192-character ASCII search miss: %u\n", region_calls);

#ifdef SHOWDOWN_BENCH
    /* Time one warmed ASCII search miss with the same mock JNI table. */
    const int iterations = 350;
    for (int batch = 0; batch <= 7; ++batch) {
        struct timespec start;
        struct timespec end;
        assert(clock_gettime(CLOCK_MONOTONIC, &start) == 0);
        for (int i = 0; i < iterations; ++i) {
            assert(!Java_com_vbs_anotepad_NativeNotes_matches(
                &env, NULL, (jstring)&empty, (jstring)&long_ascii, (jstring)&absent));
        }
        assert(clock_gettime(CLOCK_MONOTONIC, &end) == 0);
        const int64_t ns = (int64_t)(end.tv_sec - start.tv_sec) * 1000000000 + end.tv_nsec - start.tv_nsec;
        if (batch) printf("SEARCH_US %.6f\n", (double)ns / iterations / 1000);
    }
#endif

    char folder[] = "/tmp/assembly-notes.XXXXXX";
    assert(mkdtemp(folder));
    Object directory = {.value.path = folder};
    check_snapshot(&env, &directory, &empty);
    jbyte content[9000];
    memset(content, 'a', sizeof(content));
    memcpy(content, "తెలుగు 😀", strlen("తెలుగు 😀"));
    Object snapshot = {.value.bytes = content, .length = sizeof(content)};
    assert(Java_com_vbs_anotepad_NativeNotes_write(&env, NULL, (jstring)&directory, (jbyteArray)&snapshot));
    check_snapshot(&env, &directory, &snapshot);

    char obstruction[100];
    snprintf(obstruction, sizeof(obstruction), "%s/notes.tmp", folder);
    assert(mkdir(obstruction, 0700) == 0);
    assert(!Java_com_vbs_anotepad_NativeNotes_write(&env, NULL, (jstring)&directory, (jbyteArray)&empty));
    check_snapshot(&env, &directory, &snapshot);
    assert(rmdir(obstruction) == 0);
    snprintf(obstruction, sizeof(obstruction), "%s/notes.json", folder);
    assert(unlink(obstruction) == 0);
    assert(rmdir(folder) == 0);
    assert(!Java_com_vbs_anotepad_NativeNotes_read(&env, NULL, (jstring)&directory));
    puts("Passed ARM64 JNI model checks for lookup, search, Unicode counting, storage growth and failed-save preservation.");
}
