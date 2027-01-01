/*
 * BORROWED HANDLE - stdio harness for container instances.
 *
 * Identical service.c + art_sim.c to the APK; only the transport changes. The
 * container runs with --network=none, so the instance never opens a listening
 * socket: one process per player connection, commands on fd 0, replies on
 * fd 1, stderr discarded (no log driver on the engine).
 *
 * The flag path comes from BH_FLAG_PATH; the flushed parcel's command
 * is "cat <path>" exactly as the Android build uses
 * "cat /data/data/com.ctf.borrowed/files/flag.txt".
 *
 * The menu is a thin front end. A bare option number arms the option and the
 * next line carries its arguments; the one-line form works too, and a raw
 * service command is passed straight through. The argument line may be given
 * bare ("4141", "0", "0 4 41414141") or with the keywords the prompt shows
 * ("UTF 4141", "REF 0", "REF 0 LENGTH 4 DATA 41414141") - both are accepted,
 * because a client that follows the prompt literally must not be punished.
 *
 * Every input line produces exactly one reply (LIST is the one multi-line
 * reply and ends with END). Nothing is ever answered with silence except a
 * partial keyword line of the three-part EDIT form, which is waiting for its
 * remaining parts.
 */
#define _GNU_SOURCE
#include "art_sim.h"
#include "service.h"

#include <ctype.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/select.h>
#include <sys/time.h>
#include <unistd.h>

/* idle read timeout and hard per-connection cap (seconds) */
#define IDLE_TIMEOUT 180
#define HARD_CAP     1800

#define LINE_CAP  0x4000
#define OUT_CAP   0x2000
#define ARG_CAP   0x1000

static jnienv *g_env;

static void *p_alloc(void *ctx, size_t n)
{
    (void)ctx;
    return art_malloc(n);
}

static void p_dealloc(void *ctx, void *p)
{
    (void)ctx;
    art_free(p);
}

static vhandle p_new_string(void *ctx, const char *mutf8)
{
    return (vhandle)jni_new_string_utf((jnienv *)ctx, mutf8);
}

static const char *p_get_utf(void *ctx, vhandle h, int *is_copy)
{
    return jni_get_string_utf_chars((jnienv *)ctx, (jobject)h, is_copy);
}

static void p_release_utf(void *ctx, vhandle h, const char *chars)
{
    jni_release_string_utf_chars((jnienv *)ctx, (jobject)h, chars);
}

static void p_delete_ref(void *ctx, vhandle h)
{
    jni_delete_ref((jnienv *)ctx, (jobject)h);
}

static void p_push_frame(void *ctx)
{
    jni_push_frame((jnienv *)ctx);
}

static void p_pop_frame(void *ctx)
{
    jni_pop_frame((jnienv *)ctx);
}

static void on_alarm(int sig)
{
    (void)sig;
    _exit(0);
}

/* 1 when fd is readable within secs, 0 on timeout, -1 on error */
static int wait_readable(int fd, int secs)
{
    fd_set rf;
    struct timeval tv;

    FD_ZERO(&rf);
    FD_SET(fd, &rf);
    tv.tv_sec = secs;
    tv.tv_usec = 0;
    return select(fd + 1, &rf, NULL, NULL, &tv);
}

static const char MENU[] =
    "BORROWED HANDLE\n"
    "\n"
    "  01  Create String\n"
    "  02  Create Parcel\n"
    "  03  Acquire Reference\n"
    "  04  Release Reference\n"
    "  05  Read Object\n"
    "  06  Edit Object\n"
    "  07  Copy UTF String\n"
    "  08  Flush Object\n"
    "  09  List Objects\n"
    "  00  Exit\n"
    "\n"
    "READY\n";

/* the service command an option stands for */
static const char *opt_command(int n)
{
    switch (n) {
    case 1: return "UTF";
    case 2: return "PARCEL";
    case 3: return "REF";
    case 4: return "REL";
    case 5: return "READ";
    case 6: return "EDIT";
    case 7: return "COPY";
    case 8: return "FLUSH";
    case 9: return "LIST";
    default: return NULL;
    }
}

/* the argument form the option prompt shows */
static const char *opt_form(int n)
{
    switch (n) {
    case 1: return "UTF <hex>";
    case 2: return "PARCEL [hex]";
    case 3: return "REF <id>";
    case 4: return "REF <id>";
    case 5: return "REF <id>";
    case 6: return "REF <id> LENGTH <n> DATA <hex>";
    case 7: return "REF <id>";
    case 8: return "REF <id>";
    case 9: return "LIST";
    default: return "";
    }
}

/* -------------------------------------------------------------- */
/* line tokenising                                                  */
/* -------------------------------------------------------------- */

static const char *skip_ws(const char *s)
{
    while (*s == ' ' || *s == '\t')
        s++;
    return s;
}

/* does s begin with the bare word w (token boundary respected)? */
static int starts_word(const char *s, const char *w)
{
    size_t n;
    s = skip_ws(s);
    n = strlen(w);
    if (strncmp(s, w, n) != 0)
        return 0;
    return s[n] == 0 || s[n] == ' ' || s[n] == '\t';
}

/* number of whitespace-separated tokens in s */
static int ntok(const char *s)
{
    int n = 0;
    s = skip_ws(s);
    while (*s) {
        n++;
        while (*s && *s != ' ' && *s != '\t')
            s++;
        s = skip_ws(s);
    }
    return n;
}

/* copy token #idx (0-based) out of s; 1 on success */
static int tok_at(const char *s, int idx, char *out, size_t outlen)
{
    int n = 0;
    s = skip_ws(s);
    while (*s) {
        const char *b = s;
        size_t k;
        while (*s && *s != ' ' && *s != '\t')
            s++;
        if (n == idx) {
            k = (size_t)(s - b);
            if (k >= outlen)
                return 0;
            memcpy(out, b, k);
            out[k] = 0;
            return 1;
        }
        n++;
        s = skip_ws(s);
    }
    return 0;
}

/* copy the value of NAME out of a line, as one whitespace-delimited token */
static int grab(const char *line, const char *name, char *out, size_t outlen)
{
    size_t n = strlen(name);
    for (const char *p = line; *p; p++) {
        if ((p != line && p[-1] != ' ' && p[-1] != '\t') || strncmp(p, name, n) != 0)
            continue;
        if (p[n] != ' ' && p[n] != '\t')
            continue;
        p += n;
        while (*p == ' ' || *p == '\t')
            p++;
        size_t k = 0;
        while (*p && *p != ' ' && *p != '\t' && k + 1 < outlen)
            out[k++] = *p++;
        out[k] = 0;
        return k > 0;
    }
    return 0;
}

/* is the first token a service command word? (raw passthrough) */
static int is_service_word(const char *s)
{
    static const char *W[] = {
        "UTF", "PARCEL", "REF", "REL", "READ",
        "EDIT", "COPY", "FLUSH", "LIST", "EXIT", NULL
    };
    char t[16];
    if (!tok_at(s, 0, t, sizeof(t)))
        return 0;
    for (int i = 0; W[i]; i++)
        if (!strcmp(t, W[i]))
            return 1;
    return 0;
}

int main(void)
{
    static char cmd[512];
    const char *flag = getenv("BH_FLAG_PATH");

    if (!flag || !*flag)
        flag = "/flag/flag.txt";
    if (snprintf(cmd, sizeof(cmd), "cat %s", flag) >= (int)sizeof(cmd))
        return 2;

    signal(SIGPIPE, SIG_IGN);
    signal(SIGALRM, on_alarm);
    alarm(HARD_CAP);

    /* unbuffered: a benign FLUSH runs puts(); with default full
       buffering its output would trail the raw write() replies */
    setvbuf(stdout, NULL, _IONBF, 0);

    g_env = jni_env_new();
    if (!g_env)
        return 2;

    plat_t plat = {
        .ctx = g_env,
        .cmd = cmd,
        .alloc = p_alloc,
        .dealloc = p_dealloc,
        .new_string = p_new_string,
        .get_utf = p_get_utf,
        .release_utf = p_release_utf,
        .delete_ref = p_delete_ref,
        .push_frame = p_push_frame,
        .pop_frame = p_pop_frame,
    };
    service_init(&plat);

    {
        ssize_t w = write(STDOUT_FILENO, MENU, sizeof(MENU) - 1);
        (void)w;
    }

    int pend = 0;                 /* menu option waiting for its arguments */
    char pref[64] = {0};
    char plen[64] = {0};
    char pdat[ARG_CAP] = {0};
    int phave = 0;

    char line[LINE_CAP];
    char out[OUT_CAP];
    size_t have = 0;
    int skipping = 0;             /* discarding an over-long line */

    for (;;) {
        int r = wait_readable(STDIN_FILENO, IDLE_TIMEOUT);
        if (r <= 0)
            break;

        ssize_t n = read(STDIN_FILENO, line + have, sizeof(line) - 1 - have);
        if (n <= 0)
            break;
        have += (size_t)n;
        line[have] = 0;

        /* frame by length, not strchr: an embedded NUL must not
           wedge the connection - the service truncates safely */
        char *nl;
        while ((nl = memchr(line, '\n', have)) != NULL) {
            size_t rawlen = (size_t)(nl - line);   /* for the buffer math */
            size_t linelen = rawlen;               /* for parsing */
            char saved = *nl;
            *nl = 0;

            /* tolerate CRLF / trailing blanks: a telnet-style client must not
               be punished for its line ending, and the option parser below
               needs a clean last token */
            while (linelen > 0 &&
                   (line[linelen - 1] == '\r' ||
                    line[linelen - 1] == ' ' ||
                    line[linelen - 1] == '\t'))
                line[--linelen] = 0;

            char *cmdline = NULL;
            size_t cmdlen = 0;
            int quit = 0;
            int err = 0;          /* answer ERR for this line */
            int keep = 0;         /* stay armed, no reply (partial EDIT) */

            if (skipping) {
                /* the tail of a line that did not fit: report it once, and
                   drop any half-built option so the connection is not left
                   armed on a form the client never finished */
                skipping = 0;
                pend = 0;
                phave = 0;
                pref[0] = plen[0] = pdat[0] = 0;
                err = 1;
                goto emit;
            }

            if (pend) {
                /* an option is armed: this line carries its arguments.
                   Order matters: the option's own keyword form wins over a
                   raw passthrough, so "05" + "REF 0" reads instead of
                   acquiring. */
                const char *p = skip_ws(line);
                const char *c = opt_command(pend);

                if (pend == 6) {
                    /* three fields, on one line or spread over three */
                    int ha = grab(p, "REF", pref, sizeof(pref));
                    int hb = grab(p, "LENGTH", plen, sizeof(plen));
                    int hd = grab(p, "DATA", pdat, sizeof(pdat));
                    int got = ha | hb | hd;
                    if (ha) phave |= 1;
                    if (hb) phave |= 2;
                    if (hd) phave |= 4;
                    if (phave == 7) {
                        snprintf(out, sizeof(out), "EDIT %s %s %s", pref, plen, pdat);
                        cmdline = out;
                        cmdlen = strlen(out);
                    } else if (got) {
                        keep = 1;      /* this line carried a field: wait for
                                          the remaining parts */
                    } else if (phave && *p) {
                        /* A partial form is in progress and this line
                           carries none of its fields. Abandon the form
                           rather than swallow the line: a player who
                           changes their mind must still be able to LIST,
                           start another option, or EXIT. */
                        err = 1;
                    } else if (!*p) {
                        keep = 1;      /* a blank line between parts */
                    } else if (is_service_word(p)) {
                        cmdline = (char *)p;
                        cmdlen = strlen(p);
                    } else if (ntok(p) == 3) {
                        char t1[64], t2[64], t3[ARG_CAP];
                        if (tok_at(p, 0, t1, sizeof(t1)) &&
                            tok_at(p, 1, t2, sizeof(t2)) &&
                            tok_at(p, 2, t3, sizeof(t3))) {
                            snprintf(out, sizeof(out), "EDIT %s %s %s", t1, t2, t3);
                            cmdline = out;
                            cmdlen = strlen(out);
                        } else {
                            err = 1;
                        }
                    } else {
                        err = 1;
                    }
                } else if (pend == 1 || pend == 2) {
                    if (is_service_word(p)) {
                        cmdline = (char *)p;
                        cmdlen = strlen(p);
                    } else if (ntok(p) == 1) {
                        snprintf(out, sizeof(out), "%s %s", c, p);
                        cmdline = out;
                        cmdlen = strlen(out);
                    } else if (ntok(p) == 0 && pend == 2) {
                        snprintf(out, sizeof(out), "PARCEL");   /* no payload */
                        cmdline = out;
                        cmdlen = strlen(out);
                    } else {
                        err = 1;
                    }
                } else {
                    /* REF / REL / READ / COPY / FLUSH: one reference id */
                    char a[64];
                    if (grab(p, "REF", a, sizeof(a))) {
                        snprintf(out, sizeof(out), "%s %s", c, a);
                        cmdline = out;
                        cmdlen = strlen(out);
                    } else if (is_service_word(p)) {
                        cmdline = (char *)p;
                        cmdlen = strlen(p);
                    } else if (ntok(p) == 1 && tok_at(p, 0, a, sizeof(a))) {
                        snprintf(out, sizeof(out), "%s %s", c, a);
                        cmdline = out;
                        cmdlen = strlen(out);
                    } else {
                        err = 1;
                    }
                }

                if (!keep) {
                    pend = 0;
                    phave = 0;
                    pref[0] = plen[0] = pdat[0] = 0;
                }
            } else {
                int opt = -1;
                const char *rest = NULL;
                size_t k = 0;
                while (k < linelen && (line[k] == ' ' || line[k] == '\t'))
                    k++;
                if (k < linelen && isdigit((unsigned char)line[k])) {
                    int v = line[k] - '0';
                    size_t j = k + 1;
                    if (j < linelen && isdigit((unsigned char)line[j])) {
                        v = v * 10 + (line[j] - '0');
                        j++;
                    }
                    if (j == linelen || line[j] == ' ' || line[j] == '\t') {
                        opt = v;
                        if (j < linelen) {
                            rest = skip_ws(line + j);
                            if (!*rest)
                                rest = NULL;
                        }
                    }
                }
                if (opt == 0) {
                    quit = 1;
                } else if (opt >= 1 && opt <= 9) {
                    if (opt == 9) {
                        snprintf(out, sizeof(out), "LIST");
                        cmdline = out;
                        cmdlen = strlen(out);
                    } else if (rest) {
                        /* one-line form: build the command from this line */
                        const char *c = opt_command(opt);
                        if (opt == 6) {
                            char a[64], b[64], d[ARG_CAP];
                            if (grab(rest, "REF", a, sizeof(a)) &&
                                grab(rest, "LENGTH", b, sizeof(b)) &&
                                grab(rest, "DATA", d, sizeof(d))) {
                                snprintf(out, sizeof(out), "EDIT %s %s %s", a, b, d);
                                cmdline = out;
                                cmdlen = strlen(out);
                            } else if (is_service_word(rest)) {
                                cmdline = (char *)rest;
                                cmdlen = strlen(rest);
                            } else if (ntok(rest) == 3) {
                                if (tok_at(rest, 0, a, sizeof(a)) &&
                                    tok_at(rest, 1, b, sizeof(b)) &&
                                    tok_at(rest, 2, d, sizeof(d))) {
                                    snprintf(out, sizeof(out), "EDIT %s %s %s", a, b, d);
                                    cmdline = out;
                                    cmdlen = strlen(out);
                                } else {
                                    err = 1;
                                }
                            } else {
                                err = 1;
                            }
                        } else if (opt == 1 || opt == 2) {
                            if (is_service_word(rest)) {
                                cmdline = (char *)rest;
                                cmdlen = strlen(rest);
                            } else if (ntok(rest) == 1) {
                                snprintf(out, sizeof(out), "%s %s", c, rest);
                                cmdline = out;
                                cmdlen = strlen(out);
                            } else {
                                err = 1;
                            }
                        } else {
                            /* the option's own REF form wins over a raw
                               passthrough: "05 REF 0" must read, not acquire */
                            char a[64];
                            if (grab(rest, "REF", a, sizeof(a))) {
                                snprintf(out, sizeof(out), "%s %s", c, a);
                                cmdline = out;
                                cmdlen = strlen(out);
                            } else if (is_service_word(rest)) {
                                cmdline = (char *)rest;
                                cmdlen = strlen(rest);
                            } else if (ntok(rest) == 1 && tok_at(rest, 0, a, sizeof(a))) {
                                snprintf(out, sizeof(out), "%s %s", c, a);
                                cmdline = out;
                                cmdlen = strlen(out);
                            } else {
                                err = 1;
                            }
                        }
                    } else {
                        pend = opt;
                        phave = 0;
                        pref[0] = plen[0] = pdat[0] = 0;
                        snprintf(out, sizeof(out), "%s\n", opt_form(opt));
                        ssize_t w = write(STDOUT_FILENO, out, strlen(out));
                        (void)w;
                    }
                } else {
                    cmdline = line;               /* raw service command */
                    cmdlen = linelen;
                    if (starts_word(line, "EXIT"))
                        quit = 2;                 /* reply, then close */
                }
            }

        emit:
            if (quit == 1) {
                ssize_t w = write(STDOUT_FILENO, "BYE\n", 4);
                (void)w;
                *nl = saved;
                goto done;
            }
            if (err) {
                ssize_t w = write(STDOUT_FILENO, "ERR\n", 4);
                (void)w;
            } else if (cmdline) {
                char *reply = service_handle_line(cmdline, cmdlen);
                if (reply) {
                    ssize_t w = write(STDOUT_FILENO, reply, strlen(reply));
                    (void)w;
                    free(reply);
                } else {
                    ssize_t w = write(STDOUT_FILENO, "ERR\n", 4);
                    (void)w;
                }
                if (quit == 2) {
                    *nl = saved;
                    goto done;
                }
            }
            *nl = saved;
            size_t rest = have - rawlen - 1;
            memmove(line, nl + 1, rest);
            have = rest;
        }

        if (have >= sizeof(line) - 1) {
            /* an over-long line without a newline: drop it and report ERR
               once its terminator arrives, rather than silently losing it */
            have = 0;
            skipping = 1;
        }
        line[have] = 0;
    }

done:
    jni_env_free(g_env);
    return 0;
}
