#ifndef ART_SIM_H
#define ART_SIM_H

#include <stddef.h>
#include <stdint.h>

/*
 * A small simulation of the parts of ART + JNI this challenge cares about:
 *
 *   - jobject is a *handle*: a slot in a per-thread local reference table
 *   - every JNI call pushes a frame; returning pops it and the slots are
 *     recycled by the next call
 *   - Java objects live in a separate "ART heap" arena
 *   - GetStringUTFChars returns a pointer into the string for ASCII
 *     text, and a *native copy* (malloc-style, released by
 *     ReleaseStringUTFChars) for anything else - the documented rule
 *   - the native arena has free lists, so a freed copy is reused by the
 *     next allocation of the same size class (deterministic)
 */

typedef struct art_obj art_obj;
typedef struct jnienv jnienv;
typedef uint64_t jobject;

enum { OBJ_STRING = 1, OBJ_BYTE_ARRAY };

struct art_obj {
    uint32_t type;
    uint32_t len;
    char    *data;
};

/* native allocator (deterministic, size-class LIFO free lists) */
void *art_malloc(size_t n);
void  art_free(void *p);
void  art_alloc_stats(size_t *calls, size_t *frees);

jnienv *jni_env_new(void);
void jni_env_free(jnienv *env);

void jni_push_frame(jnienv *env);
void jni_pop_frame(jnienv *env);

jobject jni_new_string_utf(jnienv *env, const char *mutf8);
void    jni_delete_ref(jnienv *env, jobject h);

/* the documented JNI string ownership rules */
const char *jni_get_string_utf_chars(jnienv *env, jobject h, int *is_copy);
void        jni_release_string_utf_chars(jnienv *env, jobject h, const char *chars);

#endif
