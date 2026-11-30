#include "core.h"
#include <algorithm>
#include <limits>
#include <span>

namespace {
class Utf16 {
    JNIEnv *env;
    jstring string;
    const jchar *chars;
    jsize size;

public:
    Utf16(JNIEnv *jni, jstring source)
        : env(jni), string(source), chars(nullptr), size(J(env, GetStringLength, string)) {
        if (size) chars = J(env, GetStringChars, string, nullptr);
    }
    Utf16(const Utf16 &) = delete;
    Utf16 &operator=(const Utf16 &) = delete;
    ~Utf16() { if (chars) J(env, ReleaseStringChars, string, chars); }
    bool valid() const { return size == 0 || chars != nullptr; }
    std::span<const jchar> view() const { return {chars, static_cast<size_t>(size)}; }
};

bool ascii(std::span<const jchar> text) {
    return std::all_of(text.begin(), text.end(), [](jchar c) { return c < 128; });
}

jint scan_ids(JNIEnv *env, jobjectArray notes, jint target, bool allocate) {
    const jsize length = J(env, GetArrayLength, notes);
    jint highest = 0;
    if (length != 0) {
        const auto field = note_id_field(env);
        if (!field) return allocate ? 0 : -1;
        for (jsize i = 0; i < length; ++i) {
            const auto note = J(env, GetObjectArrayElement, notes, i);
            if (!note) return allocate ? 0 : -1;
            const jint id = J(env, GetIntField, note, field);
            J(env, DeleteLocalRef, note);
            if (!allocate && id == target) return i;
            highest = std::max(highest, id);
        }
    }
    if (!allocate) return -1;
    return highest == std::numeric_limits<jint>::max() ? 0 : highest + 1;
}
}  // namespace

extern "C" JNIEXPORT jint JNICALL CORE(find)(JNIEnv *env, jclass, jobjectArray notes, jint id) {
    return scan_ids(env, notes, id, false);
}

extern "C" JNIEXPORT jint JNICALL CORE(nextId)(JNIEnv *env, jclass, jobjectArray notes) {
    return scan_ids(env, notes, 0, true);
}

extern "C" JNIEXPORT jint JNICALL CORE(wordCount)(JNIEnv *env, jclass, jstring body) {
    const Utf16 text(env, body);
    if (!text.valid()) return 0;
    jint count = 0;
    bool in_word = false;
    for (jchar c : text.view()) {
        const bool next = !word_space(c);
        count += next && !in_word;
        in_word = next;
    }
    return count;
}

extern "C" JNIEXPORT jboolean JNICALL CORE(matches)(
        JNIEnv *env, jclass, jstring title, jstring body, jstring needle) {
    const Utf16 query(env, needle);
    if (!query.valid()) return JNI_FALSE;
    const auto pattern = query.view();
    if (pattern.empty()) return JNI_TRUE;
    auto same_letter = [](jchar left, jchar right) { return lower_ascii(left) == lower_ascii(right); };
    bool fallback = !ascii(pattern);
    if (!fallback) {
        const jstring fields[] = {title, body};
        for (auto field : fields) {
            const Utf16 text(env, field);
            if (!text.valid()) return JNI_FALSE;
            const auto source = text.view();
            if (source.size() < pattern.size()) continue;
            if (!ascii(source)) { fallback = true; break; }
            if (std::search(source.begin(), source.end(), pattern.begin(), pattern.end(), same_letter)
                    != source.end()) return JNI_TRUE;
        }
    }
    return fallback && region_search(env, title, body, needle) ? JNI_TRUE : JNI_FALSE;
}
