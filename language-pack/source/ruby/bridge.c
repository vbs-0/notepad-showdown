#include "core.h"
#include <mruby.h>
#include <mruby/array.h>
#include <mruby/irep.h>
#include <mruby/string.h>
#include <stdint.h>

extern const uint8_t showdown_ruby_code[];
static mrb_state *runtime;

static void signal_error(JNIEnv *env) {
    jclass type = J(env, FindClass, "java/lang/IllegalStateException");
    if (type) J(env, ThrowNew, type, "Ruby notepad model could not finish");
}

static mrb_state *open_model(JNIEnv *env) {
    if (runtime) return runtime;
    mrb_state *state = mrb_open();
    if (state) {
        mrb_load_irep(state, showdown_ruby_code);
        if (!state->exc) {
            runtime = state;
            return state;
        }
        mrb_close(state);
    }
    signal_error(env);
    return NULL;
}

static jint ruby_call(JNIEnv *env, mrb_state *mrb, const char *name, mrb_int count,
                      const mrb_value *args, jint on_error) {
    mrb_value value = mrb_funcall_argv(mrb, mrb_top_self(mrb), mrb_intern_cstr(mrb, name), count, args);
    if (mrb->exc || !mrb_integer_p(value)) {
        mrb->exc = NULL;
        signal_error(env);
        return on_error;
    }
    return (jint)mrb_integer(value);
}

static mrb_value string_arg(JNIEnv *env, mrb_state *mrb, jstring str) {
    jsize length = J(env, GetStringLength, str);
    if (!length) return mrb_str_new(mrb, "", 0);
    const jchar *units = J(env, GetStringChars, str, NULL);
    if (!units) return mrb_nil_value();
    mrb_value result = mrb_str_new(mrb, (const char *)units, (size_t)length * sizeof(jchar));
    J(env, ReleaseStringChars, str, units);
    return result;
}

static mrb_value id_array(JNIEnv *env, mrb_state *mrb, jobjectArray notes) {
    jsize count = J(env, GetArrayLength, notes);
    mrb_value ids = mrb_ary_new_capa(mrb, count);
    if (!count) return ids;
    jfieldID field = note_id_field(env);
    if (!field) return mrb_nil_value();
    for (jsize i = 0; i < count; ++i) {
        jobject note = J(env, GetObjectArrayElement, notes, i);
        if (!note) return mrb_nil_value();
        jint id = J(env, GetIntField, note, field);
        J(env, DeleteLocalRef, note);
        mrb_ary_push(mrb, ids, mrb_int_value(mrb, id));
    }
    return ids;
}

JNIEXPORT jint JNICALL CORE(find)(JNIEnv *env, jclass cls, jobjectArray notes, jint id) {
    (void)cls;
    mrb_state *mrb = open_model(env);
    if (!mrb) return -1;
    int arena = mrb_gc_arena_save(mrb);
    mrb_value args[] = {id_array(env, mrb, notes), mrb_int_value(mrb, id)};
    jint result = mrb_nil_p(args[0]) ? -1 : ruby_call(env, mrb, "find_note_id", 2, args, -1);
    mrb_gc_arena_restore(mrb, arena);
    return result;
}

JNIEXPORT jint JNICALL CORE(nextId)(JNIEnv *env, jclass cls, jobjectArray notes) {
    (void)cls;
    mrb_state *mrb = open_model(env);
    if (!mrb) return 0;
    int arena = mrb_gc_arena_save(mrb);
    mrb_value ids = id_array(env, mrb, notes);
    jint result = mrb_nil_p(ids) ? 0 : ruby_call(env, mrb, "next_note_id", 1, &ids, 0);
    mrb_gc_arena_restore(mrb, arena);
    return result;
}

JNIEXPORT jint JNICALL CORE(wordCount)(JNIEnv *env, jclass cls, jstring body) {
    (void)cls;
    mrb_state *mrb = open_model(env);
    if (!mrb) return 0;
    int arena = mrb_gc_arena_save(mrb);
    mrb_value text = string_arg(env, mrb, body);
    jint result = mrb_nil_p(text) ? 0 : ruby_call(env, mrb, "note_word_count", 1, &text, 0);
    mrb_gc_arena_restore(mrb, arena);
    return result;
}

JNIEXPORT jboolean JNICALL CORE(matches)(JNIEnv *env, jclass cls, jstring title, jstring body, jstring query) {
    (void)cls;
    mrb_state *mrb = open_model(env);
    if (!mrb) return JNI_FALSE;
    int arena = mrb_gc_arena_save(mrb);
    jstring input[] = {title, body, query};
    mrb_value args[3];
    for (int i = 0; i < 3; ++i) {
        args[i] = string_arg(env, mrb, input[i]);
        if (mrb_nil_p(args[i])) {
            mrb_gc_arena_restore(mrb, arena);
            return JNI_FALSE;
        }
    }
    jint result = ruby_call(env, mrb, "note_matches", 3, args, 0);
    mrb_gc_arena_restore(mrb, arena);
    return (result == -1 ? region_search(env, title, body, query) : result == 1) ? JNI_TRUE : JNI_FALSE;
}
