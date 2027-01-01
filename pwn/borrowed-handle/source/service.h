#ifndef SERVICE_H
#define SERVICE_H

#include <stddef.h>
#include <stdint.h>

#ifndef VHANDLE_DEFINED
#define VHANDLE_DEFINED
/* an opaque JNI handle - on Android this is really a vhandle, in the
   harness a slot number; the service only passes it around */
typedef uint64_t vhandle;
#endif

/*
 * The platform is everything that needs a real runtime: memory for the
 * native objects plus the Java object operations. The service itself is
 * plain C and is shared by the harness and the APK.
 */
typedef struct plat {
    void *ctx;
    const char *cmd;   /* command a flushed parcel's callback receives */
    void *(*alloc)(void *ctx, size_t n);
    void  (*dealloc)(void *ctx, void *p);
    vhandle (*new_string)(void *ctx, const char *mutf8);
    const char *(*get_utf)(void *ctx, vhandle h, int *is_copy);
    void    (*release_utf)(void *ctx, vhandle h, const char *chars);
    void    (*delete_ref)(void *ctx, vhandle h);
    void    (*push_frame)(void *ctx);
    void    (*pop_frame)(void *ctx);
} plat_t;

void service_init(plat_t *plat);
char *service_handle_line(const char *line, size_t linelen);

#endif
