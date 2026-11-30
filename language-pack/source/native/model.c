#include "core.h"
#include <limits.h>


static jint id_scan(JNIEnv *env, jobjectArray notes, jint requested, bool allocate) {
    jsize count = J(env, GetArrayLength, notes);
    if (!count) return allocate ? 1 : -1;
    jfieldID field = note_id_field(env);
    if (!field) return allocate ? 0 : -1;
    jint highest = 0;
    for (jsize i = 0; i < count; ++i) {
        jobject note = J(env, GetObjectArrayElement, notes, i);
        if (!note) return allocate ? 0 : -1;
        jint id = J(env, GetIntField, note, field);
        J(env, DeleteLocalRef, note);
        if (!allocate && id == requested) return i;
        if (id > highest) highest = id;
    }
    if (!allocate) return -1;
    return highest < INT_MAX ? highest + 1 : 0;
}

JNIEXPORT jint JNICALL CORE(find)(JNIEnv *env, jclass cls, jobjectArray notes, jint id) {
    (void)cls;
    return id_scan(env, notes, id, false);
}

JNIEXPORT jint JNICALL CORE(nextId)(JNIEnv *env, jclass cls, jobjectArray notes) {
    (void)cls;
    return id_scan(env, notes, 0, true);
}

JNIEXPORT jint JNICALL CORE(wordCount)(JNIEnv *env, jclass cls, jstring body) {
    (void)cls;
    jsize length = J(env, GetStringLength, body);
    if (!length) return 0;
    const jchar *text = J(env, GetStringChars, body, NULL);
    if (!text) return 0;
    jint words = 0;
    bool was_word = false;
    for (jsize i = 0; i < length; ++i) {
        bool is_word = !word_space(text[i]);
        words += is_word && !was_word;
        was_word = is_word;
    }
    J(env, ReleaseStringChars, body, text);
    return words;
}

static bool is_ascii(const jchar *text, jsize length) {
    unsigned joined = 0;
    for (jsize i = 0; i < length; ++i) joined |= text[i];
    return joined < 128;
}

static bool contains_ascii(const jchar *text, jsize length, const jchar *query, jsize query_length) {
    jchar first = lower_ascii(query[0]);
    for (jsize at = 0; at <= length - query_length; ++at) {
        if (lower_ascii(text[at]) != first) continue;
        jsize i = 1;
        while (i < query_length && lower_ascii(text[at + i]) == lower_ascii(query[i])) ++i;
        if (i == query_length) return true;
    }
    return false;
}

JNIEXPORT jboolean JNICALL CORE(matches)(JNIEnv *env, jclass cls, jstring title, jstring body, jstring needle) {
    (void)cls;
    jsize qlen = J(env, GetStringLength, needle);
    if (!qlen) return JNI_TRUE;
    const jchar *query = J(env, GetStringChars, needle, NULL);
    if (!query) return JNI_FALSE;
    jstring fields[] = {title, body};
    bool fallback = !is_ascii(query, qlen);
    bool found = false;
    bool failed = false;
    for (int f = 0; f < 2 && !found && !fallback; ++f) {
        jsize length = J(env, GetStringLength, fields[f]);
        if (length < qlen) continue;
        const jchar *text = J(env, GetStringChars, fields[f], NULL);
        if (!text) { failed = true; break; }
        fallback = !is_ascii(text, length);
        found = !fallback && contains_ascii(text, length, query, qlen);
        J(env, ReleaseStringChars, fields[f], text);
    }
    J(env, ReleaseStringChars, needle, query);
    if (failed) return JNI_FALSE;
    return (fallback ? region_search(env, title, body, needle) : found) ? JNI_TRUE : JNI_FALSE;
}
