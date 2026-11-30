#include "core.h"
#include <stdlib.h>

extern jint foreign_note_words(const jchar *buffer, jint length);
extern jint foreign_note_contains(const jchar *buffer, jint length, const jchar *query, jint query_length);
extern jint foreign_note_find(const jint *ids, jint count, jint id);
extern jint foreign_note_next(const jint *ids, jint count);

static jint *note_ids(JNIEnv *env, jobjectArray notes, jsize count) {
    jint *ids = malloc(sizeof(jint) * (size_t)count);
    if (!ids) return NULL;
    jfieldID field = note_id_field(env);
    if (!field) { free(ids); return NULL; }
    for (jsize i = 0; i < count; ++i) {
        jobject note = J(env, GetObjectArrayElement, notes, i);
        if (!note) { free(ids); return NULL; }
        ids[i] = J(env, GetIntField, note, field);
        J(env, DeleteLocalRef, note);
    }
    return ids;
}

JNIEXPORT jint JNICALL CORE(find)(JNIEnv *env, jclass cls, jobjectArray notes, jint id) {
    (void)cls;
    jsize count = J(env, GetArrayLength, notes);
    if (!count) return -1;
    jint *ids = note_ids(env, notes, count);
    if (!ids) return -1;
    jint result = foreign_note_find(ids, count, id);
    free(ids);
    return result;
}

JNIEXPORT jint JNICALL CORE(nextId)(JNIEnv *env, jclass cls, jobjectArray notes) {
    (void)cls;
    jsize count = J(env, GetArrayLength, notes);
    if (!count) return 1;
    jint *ids = note_ids(env, notes, count);
    if (!ids) return 0;
    jint result = foreign_note_next(ids, count);
    free(ids);
    return result;
}

JNIEXPORT jint JNICALL CORE(wordCount)(JNIEnv *env, jclass cls, jstring text) {
    (void)cls;
    jsize length = J(env, GetStringLength, text);
    if (!length) return 0;
    const jchar *chars = J(env, GetStringChars, text, NULL);
    if (!chars) return 0;
    jint result = foreign_note_words(chars, length);
    J(env, ReleaseStringChars, text, chars);
    return result;
}

JNIEXPORT jboolean JNICALL CORE(matches)(JNIEnv *env, jclass cls, jstring title, jstring body, jstring needle) {
    (void)cls;
    jsize qlen = J(env, GetStringLength, needle);
    if (!qlen) return JNI_TRUE;
    const jchar *query = J(env, GetStringChars, needle, NULL);
    if (!query) return JNI_FALSE;
    jint match = 0;
    jstring fields[] = {title, body};
    for (int i = 0; i < 2 && match == 0; ++i) {
        jsize length = J(env, GetStringLength, fields[i]);
        if (length < qlen) continue;
        const jchar *value = J(env, GetStringChars, fields[i], NULL);
        if (!value) { match = -2; break; }
        match = foreign_note_contains(value, length, query, qlen);
        J(env, ReleaseStringChars, fields[i], value);
    }
    J(env, ReleaseStringChars, needle, query);
    return (match == -1 ? region_search(env, title, body, needle) : match == 1) ? JNI_TRUE : JNI_FALSE;
}
