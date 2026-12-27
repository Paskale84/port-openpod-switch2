/* What Rust's std needs and libnx/newlib don't provide.
   Adapted from UprisingNX (MIT, github.com/Angle-Brackets/UprisingRecompiled). */
#include <errno.h>
#include <pthread.h>
#include <stdlib.h>
#include <sys/types.h>
#include <unistd.h>
#include <switch.h>

long sysconf(int name) {
    switch (name) {
    case _SC_PAGESIZE: return 0x1000;
    case _SC_NPROCESSORS_CONF:
    case _SC_NPROCESSORS_ONLN: return 3;
    default: errno = EINVAL; return -1;
    }
}

ssize_t getrandom(void *buf, size_t len, unsigned flags) {
    (void)flags;
    randomGet(buf, len);
    return (ssize_t)len;
}

/* Rust reads the thread pointer from tpidr_el0, libnx keeps it elsewhere:
   copy it on every thread that runs Rust code. */
void *__aarch64_read_tp(void);

void nx_tls_init(void) {
    void *tp = __aarch64_read_tp();
    __asm__ volatile("msr tpidr_el0, %0" ::"r"(tp));
}

struct start { void *(*fn)(void *); void *arg; };

static void *trampoline(void *p) {
    struct start s = *(struct start *)p;
    free(p);
    nx_tls_init();
    return s.fn(s.arg);
}

int __real_pthread_create(pthread_t *, const pthread_attr_t *, void *(*)(void *), void *);

int __wrap_pthread_create(pthread_t *t, const pthread_attr_t *a, void *(*fn)(void *), void *arg) {
    struct start *s = malloc(sizeof *s);
    if (!s) return EAGAIN;
    s->fn = fn;
    s->arg = arg;
    int r = __real_pthread_create(t, a, trampoline, s);
    if (r != 0) free(s);
    return r;
}
