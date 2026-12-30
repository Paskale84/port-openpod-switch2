/* Starts open-pod (a Rust static library) on Switch 2. */
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/stat.h>
#include <unistd.h>
#include "raylib.h"

#define FOLDER "sdmc:/switch/openpod"

int pod_main(void);
void nx_tls_init(void);
void nx_join_joycon(void);

static FILE *s_log;

/* raylib's own warnings, apart from the game's log */
static void raylib_log(int level, const char *text, va_list args) {
    if (level < LOG_WARNING) return;
    if (!s_log) s_log = fopen(FOLDER "/raylib.txt", "w");
    if (!s_log) return;
    vfprintf(s_log, text, args);
    fputc('\n', s_log);
    fflush(s_log);
    fsync(fileno(s_log));
}

/* the last step of leaving: libnx closes the screen and the services after this */
void userAppExit(void) {
    nx_join_joycon();
    FILE *f = fopen(FOLDER "/exit.txt", "w");
    if (!f) return;
    fputs("libnx closing\n", f);
    fflush(f);
    fsync(fileno(f));
    fclose(f);
}

int main(void) {
    nx_tls_init();
    remove(FOLDER "/exit.txt");
    mkdir(FOLDER, 0777);
    remove(FOLDER "/raylib.txt");
    chdir(FOLDER);
    setenv("OPEN_POD_DATA_DIR", FOLDER "/DATA", 1);
    setenv("OPEN_POD_SAVE_DIR", FOLDER "/save", 1);
    SetTraceLogCallback(raylib_log);
    int result = pod_main();
    if (s_log) fclose(s_log);
    return result;
}
