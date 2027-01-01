#include "art_sim.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define REF_TABLE 64
#define FRAME_MAX 16
#define ART_HEAP  0x20000

struct jnienv {
    art_obj *table[REF_TABLE];
    int      top;
    int      frame_base[FRAME_MAX];
    int      depth;
};

struct art_heap {
    char   mem[ART_HEAP];
    size_t off;
};

static struct art_heap g_heap;

static void *art_alloc(size_t n)
{
    n = (n + 15) & ~15UL;
    if (g_heap.off + n > ART_HEAP)
        return NULL;
    void *p = g_heap.mem + g_heap.off;
    g_heap.off += n;
    return p;
}

/* ------------------------------------------------------------------ */
/* native allocator: size classes with LIFO free lists                  */
/* ------------------------------------------------------------------ */

#define NCLASSES 256           /* 16 .. 0x1000 in 16-byte steps */
#define NATIVE_HEAP 0x400000

struct hdr {
    size_t cls;                /* size-class index, kept while allocated */
    struct hdr *next;          /* free-list link, kept while free */
};

static _Alignas(16) char g_native[NATIVE_HEAP];
static size_t      g_ntop;
static struct hdr *g_free[NCLASSES];
static size_t      g_alloc_calls, g_free_calls;

void *art_malloc(size_t n)
{
    size_t need = n + sizeof(struct hdr);
    size_t cls = (need + 15) / 16;
    if (cls < 1) cls = 1;
    if (cls > NCLASSES) return NULL;
    g_alloc_calls++;

    struct hdr *h;
    if (g_free[cls - 1]) {
        h = g_free[cls - 1];
        g_free[cls - 1] = h->next;
        h->cls = cls;
        h->next = NULL;
    } else {
        size_t bytes = cls * 16;
        if (g_ntop + bytes > NATIVE_HEAP)
            return NULL;
        h = (struct hdr *)(g_native + g_ntop);
        g_ntop += bytes;
        h->cls = cls;
        h->next = NULL;
    }
    void *p = (void *)(h + 1);
    memset(p, 0, cls * 16 - sizeof(struct hdr));
    return p;
}

void art_free(void *p)
{
    if (!p) return;
    struct hdr *h = ((struct hdr *)p) - 1;
    size_t cls = h->cls;
    if (cls < 1 || cls > NCLASSES) abort();
    g_free_calls++;
    h->next = g_free[cls - 1];
    g_free[cls - 1] = h;
}

void art_alloc_stats(size_t *calls, size_t *frees)
{
    if (calls) *calls = g_alloc_calls;
    if (frees) *frees = g_free_calls;
}

/* ------------------------------------------------------------------ */
/* JNI simulation                                                      */
/* ------------------------------------------------------------------ */

jnienv *jni_env_new(void)
{
    return calloc(1, sizeof(jnienv));
}

void jni_env_free(jnienv *env)
{
    free(env);
}

void jni_push_frame(jnienv *env)
{
    if (env->depth >= FRAME_MAX)
        abort();
    env->frame_base[env->depth++] = env->top;
}

void jni_pop_frame(jnienv *env)
{
    if (env->depth <= 0)
        abort();
    /* local refs above the frame base are invalid now; their slots
       will be handed out again by the next calls */
    env->top = env->frame_base[--env->depth];
}

static jobject new_local(jnienv *env, art_obj *o)
{
    if (env->top >= REF_TABLE)
        abort();
    env->table[env->top] = o;
    return (jobject)(env->top++ + 1);
}

static art_obj *deref(jnienv *env, jobject h)
{
    /* release-mode ART does not validate local handles: the slot is
       simply indexed, even if the frame that owned it is long gone */
    if (h == 0 || h > REF_TABLE)
        return NULL;
    return env->table[h - 1];
}

void jni_delete_ref(jnienv *env, jobject h)
{
    if (h == 0 || h > REF_TABLE)
        return;
    env->table[h - 1] = NULL;
}

jobject jni_new_string_utf(jnienv *env, const char *mutf8)
{
    size_t n = strlen(mutf8);
    art_obj *o = art_alloc(sizeof(*o));
    if (!o)
        return 0;
    o->type = OBJ_STRING;
    o->len = (uint32_t)n;
    o->data = art_alloc(n + 1);
    if (!o->data)
        return 0;
    memcpy(o->data, mutf8, n + 1);
    return new_local(env, o);
}

/* GetStringUTFChars (sim): a direct pointer for ASCII, a copy
   otherwise. NOTE: this models ART's string-compression fast path.
   The pinned API-34 image was measured Dec 15 to copy even ASCII
   (LEN c=1 for both) — a harness-only divergence; the intended
   non-ASCII staging string copies under either behaviour. */
const char *jni_get_string_utf_chars(jnienv *env, jobject h, int *is_copy)
{
    art_obj *o = deref(env, h);
    if (is_copy)
        *is_copy = 0;
    if (!o || o->type != OBJ_STRING)
        return NULL;

    int ascii = 1;
    for (uint32_t i = 0; i < o->len; i++) {
        if ((unsigned char)o->data[i] & 0x80) {
            ascii = 0;
            break;
        }
    }
    if (ascii)
        return o->data;        /* direct pointer: must NOT be freed */

    char *copy = art_malloc(o->len + 1);   /* native copy */
    if (!copy)
        return NULL;
    memcpy(copy, o->data, o->len + 1);
    if (is_copy)
        *is_copy = 1;
    return copy;
}

/* ReleaseStringUTFChars: frees the copy, never the direct pointer */
void jni_release_string_utf_chars(jnienv *env, jobject h, const char *chars)
{
    art_obj *o = deref(env, h);
    if (!o || o->type != OBJ_STRING || !chars)
        return;
    if (chars != o->data)
        art_free((void *)chars);
}
