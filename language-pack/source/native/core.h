#ifndef SHOWDOWN_CORE_H
#define SHOWDOWN_CORE_H

#include <jni.h>
#include <stdbool.h>

#ifdef __cplusplus
#define J(env, fn, ...) ((env)->functions->fn((env), __VA_ARGS__))
#else
#define J(env, fn, ...) ((*env)->fn((env), __VA_ARGS__))
#endif

#define CORE(name) Java_com_vbs_anotepad_NativeNotes_##name

static inline bool word_space(jchar c) {
    return (c >= 9 && c <= 13) || c == 0x20 || c == 0x85 || c == 0xa0 ||
           c == 0x1680 || (c >= 0x2000 && c <= 0x200a) ||
           c == 0x2028 || c == 0x2029 || c == 0x202f || c == 0x205f || c == 0x3000;
}

static inline jchar lower_ascii(jchar c) {
    return c >= 'A' && c <= 'Z' ? (jchar)(c + ('a' - 'A')) : c;
}

static inline jfieldID note_id_field(JNIEnv *env) {
    jclass note = J(env, FindClass, "com/vbs/anotepad/Note");
    if (!note) return NULL;
    jfieldID id = J(env, GetFieldID, note, "id", "I");
    J(env, DeleteLocalRef, note);
    return id;
}

static inline bool region_search(JNIEnv *env, jstring title, jstring body, jstring query) {
    jclass string = J(env, FindClass, "java/lang/String");
    if (!string) return false;
    jmethodID compare = J(env, GetMethodID, string, "regionMatches", "(ZILjava/lang/String;II)Z");
    J(env, DeleteLocalRef, string);
    if (!compare) return false;
    jstring fields[] = {title, body};
    jvalue args[5];
    args[0].z = JNI_TRUE;
    args[2].l = query;
    args[3].i = 0;
    args[4].i = J(env, GetStringLength, query);
    for (int f = 0; f < 2; ++f) {
        jsize last = J(env, GetStringLength, fields[f]) - args[4].i;
        for (jsize i = 0; i <= last; ++i) {
            args[1].i = i;
            if (J(env, CallBooleanMethodA, fields[f], compare, args)) return true;
        }
    }
    return false;
}

#endif
