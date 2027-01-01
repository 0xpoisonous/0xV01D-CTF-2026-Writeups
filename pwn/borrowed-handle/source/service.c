#include "service.h"

#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

/*
 * BORROWED HANDLE v7
 *
 * The service owns a small object table. A handle is
 *
 *     handle = ((slot + 1) << 16) | generation
 *
 * (a handle is never 0; clients see it in replies but commands only
 * ever take server-side reference indices). resolve() accepts a handle
 * only while the slot's 16-bit generation matches.
 *
 * The generation is advanced on release by the released object's
 * length field (+1) instead of by a constant:
 *
 *     slot.gen = (slot.gen + obj.len + 1) & 0xffff
 *
 * A stale reference therefore resolves again only after the slot's
 * generation has been brought back around modulo 2^16. With +1 steps
 * that is 65536 releases - but the reference table holds 1024 entries
 * and is never reused within a connection, so blind cycling exhausts
 * the table long before the wrap. Landing the wrap requires reading
 * the generation out of acquire replies and choosing release lengths
 * that sum to the target residue.
 *
 * The free slots are kept in two FIFO queues, one per object type
 * (v6): strings draw from the even slots, parcels from the odd
 * slots, and a released slot rejoins the back of its own type's
 * queue. A stale string reference can therefore never resolve to a
 * parcel - the aliasing object has to be a parcel again, so the
 * stale target is a parcel reference and the string's only role is
 * staging the dangling UTF copy. DATA prints the first word of
 * whatever object a stale reference resolves to once its slot has
 * been recycled (a parcel's callback): it does not care what type
 * the reference was registered as, but a still-live object is
 * refused (serial gate) - the leak has to go through a recycled
 * slot, i.e. through the generation arithmetic.
 *
 * The second rule is from the JNI spec: GetStringUTFChars may return
 * a copy, and ReleaseStringUTFChars frees it. The "fast path" below
 * keeps the pointer after the release (g_utf). The freed copy is
 * reused by the next allocation of the same size class - the parcel
 * header.
 *
 * Object inventory is deliberately minimal: STR and PARCEL only.
 * Parcels carry their payload inline; there is no second pointer
 * field whose overwrite would offer a shortcut write, and no blob
 * object whose data pointer could be turned into an arbitrary free.
 * str_t is sized into its own allocator size class so the dangling
 * UTF copy can only be reused by a parcel header.
 *
 * Three rules keep the chain the only chain (v7):
 *
 *   - A string's bytes are gone the moment it is created, so READ on a
 *     live string reference is refused. Serving st->data would hand
 *     back whatever now occupies the freed chunk - a parcel header -
 *     and the whole leak would need no generation arithmetic at all.
 *   - The first 16 bytes of a string object are inert padding, so an
 *     EDIT into a string can forge neither len (one release would then
 *     advance the generation by any chosen delta, skipping the wrap)
 *     nor data (READ would become an arbitrary read).
 *   - EDIT never writes fewer than 8 bytes, so the callback cannot be
 *     partially overwritten and brute forced without any leak.
 *
 * The leak is therefore available only through a stale reference whose
 * slot has been recycled to a new object, i.e. only after the
 * generation arithmetic has been solved.
 */

#define NSLOTS 8
#define NREFS  1024

enum { T_STR = 1, T_PARCEL = 2 };

#define PARCEL_MAGIC 0x4445574F52524F42ULL  /* "BORROWED" */
#define GEN_MASK     0xFFFFu

typedef struct {
    int         pad0[4];         /* 16 inert bytes: the whole EDIT window.
                                    Nothing a command reads lives here, so a
                                    write into a string object can neither
                                    forge len (which would let one release
                                    advance the generation by any chosen
                                    delta) nor forge data (which would turn
                                    READ into an arbitrary read). */
    const char *data;            /* the freed UTF copy, kept after release */
    size_t      len;
    int         is_copy;
    int         pad1;
    int         pad[6];          /* 64 bytes: its own size class */
} str_t;

typedef struct {
    int (*cb)(const char *);
    uint64_t magic;
    uint32_t len;
    uint32_t pad;
    uint64_t pad2;
    char     data[];             /* inline payload, part of the chunk */
} parcel_t;                      /* 32-byte header */

struct slot {
    uint16_t gen;
    uint8_t  type;
    uint8_t  pad;
    void    *ptr;
    uint32_t serial;   /* occupant identity: distinguishes a live
                          object from a recycled slot's new one */
};

struct ref {
    uint8_t  type;
    uint64_t handle;
    uint32_t serial;   /* serial of the object at registration */
    uint32_t count;    /* references held; the object is freed at zero */
};

/* per-type FIFO free queues (v6): strings draw from the even slots,
   parcels from the odd slots; a released slot rejoins the back of
   its own type's queue */
struct pool {
    int q[NSLOTS / 2];
    int head;
    int n;
};

static plat_t      *g_plat;
static struct slot  g_slots[NSLOTS];
static struct pool  g_pool_str;
static struct pool  g_pool_parcel;
static struct ref   g_refs[NREFS];
static int          g_nrefs;
static uint32_t     g_serial;

static struct pool *pool_for(uint8_t type)
{
    return type == T_STR ? &g_pool_str : &g_pool_parcel;
}

static void destroy(uint8_t type, void *p);

/* the fast-path cache: UTF bytes of the last string, kept after both
   the Java string and the JNI chars were released */
static const char *g_utf;
static size_t      g_utf_cap;

void service_init(plat_t *plat)
{
    g_plat = plat;
    /* a previous connection may have left live objects behind */
    for (int i = 0; i < NSLOTS; i++)
        if (g_slots[i].ptr)
            destroy(g_slots[i].type, g_slots[i].ptr);
    memset(g_slots, 0, sizeof(g_slots));
    /* per-type FIFO queues (v6): first string gets slot 0, first
       parcel gets slot 1; a released slot joins the BACK of its
       type's queue - reusing a just-freed slot requires draining
       (or parking) the slots ahead of it in that queue */
    memset(&g_pool_str, 0, sizeof(g_pool_str));
    memset(&g_pool_parcel, 0, sizeof(g_pool_parcel));
    g_pool_str.n = NSLOTS / 2;
    g_pool_parcel.n = NSLOTS / 2;
    for (int i = 0; i < NSLOTS / 2; i++) {
        g_pool_str.q[i]    = 2 * i;
        g_pool_parcel.q[i] = 2 * i + 1;
    }
    memset(g_refs, 0, sizeof(g_refs));
    g_nrefs = 0;
    g_serial = 0;
    g_utf = NULL;
    g_utf_cap = 0;
}

/* ------------------------------------------------------------------ */

static char *fmt(const char *f, ...)
{
    char tmp[128];
    va_list ap;
    va_start(ap, f);
    vsnprintf(tmp, sizeof(tmp), f, ap);
    va_end(ap);
    return strdup(tmp);
}

/* one reply line of hex bytes; never a formatted address */
static char *hexline(const char *prefix, const unsigned char *p, size_t n)
{
    static const char H[] = "0123456789abcdef";
    size_t need = strlen(prefix) + n * 2 + 2;
    char *out = malloc(need);
    if (!out)
        return strdup("ERR\n");
    size_t k = 0;
    for (const char *c = prefix; *c; c++)
        out[k++] = *c;
    for (size_t i = 0; i < n; i++) {
        out[k++] = H[p[i] >> 4];
        out[k++] = H[p[i] & 15];
    }
    out[k++] = '\n';
    out[k] = 0;
    return out;
}

static uint64_t acquire(uint8_t type, void *ptr)
{
    struct pool *pl = pool_for(type);
    if (!pl->n || !ptr)
        return 0;
    int s = pl->q[pl->head % (NSLOTS / 2)];
    pl->head++;
    pl->n--;
    g_slots[s].type = type;
    g_slots[s].ptr  = ptr;
    g_slots[s].serial = ++g_serial;
    return ((uint64_t)(s + 1) << 16) | g_slots[s].gen;
}

static void *resolve(uint64_t h)
{
    int s   = (int)((h >> 16) & 0xff) - 1;
    int gen = (int)(h & GEN_MASK);
    if (s < 0 || s >= NSLOTS || g_slots[s].gen != gen || !g_slots[s].ptr)
        return NULL;
    return g_slots[s].ptr;
}

static void destroy(uint8_t type, void *p)
{
    (void)type;
    if (!p)
        return;
    g_plat->dealloc(g_plat->ctx, p);
}

/* how far a release advances the slot generation: the object's own
   length field, read from the object actually occupying the slot */
static uint32_t obj_len(uint8_t type, void *p)
{
    if (type == T_STR)
        return (uint32_t)((str_t *)p)->len;
    if (type == T_PARCEL)
        return ((parcel_t *)p)->len;
    return 0;
}

static int release(uint64_t h)
{
    int s   = (int)((h >> 16) & 0xff) - 1;
    int gen = (int)(h & GEN_MASK);
    if (s < 0 || s >= NSLOTS || g_slots[s].gen != gen || !g_slots[s].ptr)
        return -1;
    uint8_t type = g_slots[s].type;
    uint32_t incr = obj_len(type, g_slots[s].ptr) + 1;
    destroy(type, g_slots[s].ptr);
    g_slots[s].ptr  = NULL;
    g_slots[s].type = 0;
    g_slots[s].gen  = (uint16_t)((g_slots[s].gen + incr) & GEN_MASK);
    struct pool *pl = pool_for(type);
    pl->q[(pl->head + pl->n) % (NSLOTS / 2)] = s;   /* back of its queue */
    pl->n++;
    return 0;
}

/* references: appended, never reused; the entry keeps the handle after
   the object is closed (that is the stale alias) */
static int add_ref(uint8_t type, uint64_t h)
{
    int s = (int)((h >> 16) & 0xff) - 1;
    if (!h || s < 0 || s >= NSLOTS || g_nrefs >= NREFS)
        return -1;
    g_refs[g_nrefs].type   = type;
    g_refs[g_nrefs].handle = h;
    g_refs[g_nrefs].serial = g_slots[s].serial;
    g_refs[g_nrefs].count  = 1;
    return g_nrefs++;
}

static void *ref_resolve(int i, uint8_t want)
{
    if (i < 0 || i >= g_nrefs || g_refs[i].type != want)
        return NULL;
    return resolve(g_refs[i].handle);
}

/* DATA is the stale-alias dump: it does not care what type the
   reference was registered as, it resolves the handle and dumps the
   first word of whatever object the slot holds now - but only once
   the slot has been recycled to a NEW object (different serial).
   A reference to a still-live object is refused, so DATA can never
   read a live parcel's callback directly; the generation has to be
   brought back around first (v6, serial gate added in red-team) */
static void *ref_resolve_any(int i)
{
    if (i < 0 || i >= g_nrefs)
        return NULL;
    uint64_t h = g_refs[i].handle;
    void *p = resolve(h);
    if (!p)
        return NULL;
    int s = (int)((h >> 16) & 0xff) - 1;
    if (s < 0 || s >= NSLOTS || g_slots[s].serial == g_refs[i].serial)
        return NULL;    /* the object the reference was issued for */
    return p;
}

/* register a freshly created object; never leaks it on failure */
static char *register_obj(uint8_t type, void *ptr)
{
    uint64_t h = acquire(type, ptr);
    int r = h ? add_ref(type, h) : -1;
    if (r < 0) {
        if (h)
            release(h);
        else
            destroy(type, ptr);
        return strdup("ERR\n");
    }
    return fmt("OK r=%d h=%#llx\n", r, (unsigned long long)h);
}

/* ------------------------------------------------------------------ */

static int hexval(char c)
{
    if (c >= '0' && c <= '9') return c - '0';
    if (c >= 'a' && c <= 'f') return c - 'a' + 10;
    if (c >= 'A' && c <= 'F') return c - 'A' + 10;
    return -1;
}

/* a reference index, or -1 when the token is not a plain decimal number.
   atoi() would quietly turn "abc" into 0 and act on reference 0, so a typo
   could free an object or read one the client never named. */
static int ref_id(const char *arg)
{
    const char *p = arg;
    long v;

    if (!arg || !*arg)
        return -1;
    if (*p == '-')
        p++;
    if (!*p)
        return -1;
    for (const char *q = p; *q; q++)
        if (*q < '0' || *q > '9')
            return -1;
    v = strtol(arg, NULL, 10);
    if (v < 0 || v > 1000000L)
        return -1;
    return (int)v;
}

static int hex_decode(const char *in, char *out, size_t outmax)
{
    size_t n = strlen(in);
    if (n % 2 || n / 2 > outmax)
        return -1;
    for (size_t i = 0; i < n; i += 2) {
        int hi = hexval(in[i]), lo = hexval(in[i + 1]);
        if (hi < 0 || lo < 0)
            return -1;
        out[i / 2] = (char)((hi << 4) | lo);
    }
    return (int)(n / 2);
}

char *service_handle_line(const char *line, size_t linelen)
{
    (void)linelen;
    char *copy = strdup(line);
    if (!copy)
        return strdup("ERR\n");
    /* tolerate CRLF/telnet-style endings and TAB separators: the
       bridges frame on '\n' only, so a trailing '\r' would poison
       the last token (hex args rejected, cmd token mismatched) */
    {
        size_t clen = strlen(copy);
        while (clen > 0 && (copy[clen - 1] == '\r' || copy[clen - 1] == '\n'))
            copy[--clen] = '\0';
    }
    char *cmd = strtok(copy, " \t");
    char *arg = strtok(NULL, " \t");
    char *reply = NULL;

    if (!cmd) {
        free(copy);
        return strdup("ERR\n");
    }

    if (!strcmp(cmd, "UTF") && arg) {
        char data[0x400];
        int len = hex_decode(arg, data, sizeof(data) - 1);
        if (len < 0) {
            reply = strdup("ERR\n");
        } else {
            data[len] = 0;
            g_plat->push_frame(g_plat->ctx);
            vhandle js = g_plat->new_string(g_plat->ctx, data);
            int is_copy = 0;
            const char *u = g_plat->get_utf(g_plat->ctx, js, &is_copy);
            size_t ucap = u ? strlen(u) + 1 : 0;   /* the real buffer size */
            if (u)
                g_plat->release_utf(g_plat->ctx, js, u);   /* frees the copy */
            g_plat->delete_ref(g_plat->ctx, js);
            g_plat->pop_frame(g_plat->ctx);
            if (!u) {
                reply = strdup("ERR\n");
            } else {
                str_t *s = g_plat->alloc(g_plat->ctx, sizeof(*s));
                if (!s) {
                    reply = strdup("ERR\n");
                } else {
                    s->data = u;
                    s->len = ucap - 1;      /* the real UTF length */
                    s->is_copy = is_copy;

                    g_utf      = u;    /* <-- kept after the release */
                    g_utf_cap  = ucap;

                    reply = register_obj(T_STR, s);
                }
            }
        }
    } else if (!strcmp(cmd, "REF") && arg) {
        /* acquire: one more reference to the same object */
        int i = ref_id(arg);
        if (i < 0 || i >= g_nrefs || g_refs[i].count == 0)
            reply = strdup("ERR\n");
        else {
            g_refs[i].count++;
            reply = fmt("OK refs=%u\n", g_refs[i].count);
        }
    } else if (!strcmp(cmd, "REL") && arg) {
        /* release: the object is freed when the last reference goes. The
           entry keeps its handle afterwards - that is the stale alias. */
        int i = ref_id(arg);
        if (i < 0 || i >= g_nrefs || g_refs[i].count == 0)
            reply = strdup("ERR\n");
        else if (--g_refs[i].count)
            reply = fmt("OK refs=%u\n", g_refs[i].count);
        else if (release(g_refs[i].handle) != 0)
            reply = strdup("ERR\n");
        else
            reply = strdup("OK\n");
    } else if (!strcmp(cmd, "PARCEL")) {
        char data[0x400];
        int len = 0;
        if (arg) {
            len = hex_decode(arg, data, sizeof(data) - 1);
            if (len < 0) {
                reply = strdup("ERR\n");
            }
        }
        if (!reply) {
            parcel_t *p = g_plat->alloc(g_plat->ctx, sizeof(*p) + (size_t)len + 1);
            if (!p) {
                reply = strdup("ERR\n");
            } else {
                p->cb = puts;
                p->magic = PARCEL_MAGIC;
                p->len = (uint32_t)len;
                p->pad = 0;
                p->pad2 = 0;
                if (len)
                    memcpy(p->data, data, (size_t)len);
                p->data[len] = 0;
                reply = register_obj(T_PARCEL, p);
            }
        }
    } else if (!strcmp(cmd, "FLUSH") && arg) {
        parcel_t *p = ref_resolve(ref_id(arg), T_PARCEL);
        if (!p || p->magic != PARCEL_MAGIC) {
            reply = strdup("ERR\n");
        } else {
            p->cb(g_plat->cmd ? g_plat->cmd : "");
            reply = strdup("OK\n");
        }
    } else if (!strcmp(cmd, "READ") && arg) {
        int i = ref_id(arg);
        if (i < 0 || i >= g_nrefs) {
            reply = strdup("ERR\n");
        } else {
            uint64_t h = g_refs[i].handle;
            int s = (int)((h >> 16) & 0xff) - 1;
            void *p = resolve(h);
            if (!p || s < 0 || s >= NSLOTS) {
                reply = strdup("ERR\n");
            } else if (g_slots[s].serial == g_refs[i].serial) {
                /* live object: its own bytes only, never its header. A
                   string has no bytes of its own left - the UTF copy was
                   freed when it was created, and that chunk may already
                   belong to another object - so reading it is refused.
                   Serving it would hand out whatever now occupies the
                   freed chunk, which is a parcel header. */
                if (g_refs[i].type == T_STR) {
                    reply = strdup("ERR\n");
                } else {
                    parcel_t *pc = p;
                    const unsigned char *d = (const unsigned char *)pc->data;
                    size_t n = pc->len;
                    if (!d)
                        n = 0;
                    if (n > 64)
                        n = 64;
                    reply = hexline("DATA: ", d, n);
                }
            } else {
                /* stale reference: the slot was recycled, so these are the
                   first bytes of whatever occupies it now */
                reply = hexline("DATA: ", (const unsigned char *)p, 16);
            }
        }
    } else if (!strcmp(cmd, "COPY") && arg) {
        str_t *s = ref_resolve(ref_id(arg), T_STR);
        if (!s)
            reply = strdup("ERR\n");
        else
            reply = fmt("LEN %zu c=%d\n", s->len, s->is_copy);
    } else if (!strcmp(cmd, "EDIT") && arg) {
        int i = ref_id(arg);
        char *lenarg = strtok(NULL, " \t");
        char *hexarg = strtok(NULL, " \t");
        if (i < 0 || i >= g_nrefs || !lenarg || !hexarg) {
            reply = strdup("ERR\n");
        } else {
            void *p = resolve(g_refs[i].handle);
            long want = atol(lenarg);
            char buf[0x400];
            int n = hex_decode(hexarg, buf, sizeof(buf));
            if (!p || want < 0 || n < 0) {
                reply = strdup("ERR\n");
            } else {
                size_t k = (size_t)n;
                if ((size_t)want < k)
                    k = (size_t)want;
                /* cb + magic only: a forged len at offset 16 would let a
                   release advance the generation by any chosen delta in one
                   step, bypassing the computed wrap */
                if (k > 16)
                    k = 16;
                /* and never a partial callback: a 1-7 byte write would let
                   the low bytes of cb be brute forced with no leak at all */
                if (k < 8) {
                    reply = strdup("ERR\n");
                } else {
                    memcpy(p, buf, k);
                    reply = strdup("OK\n");
                }
            }
        }
    } else if (!strcmp(cmd, "LIST")) {
        /* Reference inventory: index, type, held references and payload size.
           No handle, no slot, no address. */
        size_t cap = 8192;
        char *out = malloc(cap);
        if (!out) {
            reply = strdup("ERR\n");
        } else {
            size_t k = 0;
            int shown = 0;
            for (int i = 0; i < g_nrefs && shown < 64; i++) {
                uint64_t h = g_refs[i].handle;
                int s = (int)((h >> 16) & 0xff) - 1;
                int live = (s >= 0 && s < NSLOTS && g_slots[s].ptr &&
                            g_slots[s].gen == (h & GEN_MASK) &&
                            g_slots[s].serial == g_refs[i].serial);
                size_t size = 0;
                if (live) {
                    if (g_refs[i].type == T_STR)
                        size = ((str_t *)g_slots[s].ptr)->len;
                    else
                        size = ((parcel_t *)g_slots[s].ptr)->len;
                }
                int w = snprintf(out + k, cap - k, "REF %d  %s  refs=%u  size=%zu\n",
                                 i, g_refs[i].type == T_STR ? "STRING" : "PARCEL",
                                 g_refs[i].count, size);
                if (w < 0 || (size_t)w >= cap - k)
                    break;
                k += (size_t)w;
                shown++;
            }
            if (!k) {
                free(out);
                reply = strdup("END\n");
            } else {
                int w = snprintf(out + k, cap - k, "END\n");
                if (w > 0 && (size_t)w < cap - k)
                    k += (size_t)w;
                reply = out;
            }
        }
    } else if (!strcmp(cmd, "EXIT")) {
        reply = strdup("BYE\n");
    } else {
        reply = strdup("ERR unknown\n");
    }

    free(copy);
    return reply;
}
