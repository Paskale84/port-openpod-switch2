/* Film pictures (JPEG) and the MP3 music, for the Switch 2 port's open-pod-video. */
#include <math.h>
#include <stdlib.h>
#include <string.h>
#include "raylib.h"

#define DR_MP3_IMPLEMENTATION
#define DR_MP3_NO_SIMD
#include "external/dr_mp3.h"

/* Decodes a JPEG into `rgba`, which holds width * height * 4 bytes. */
int nx_jpeg(const unsigned char *data, int size, unsigned char *rgba, int width, int height) {
    Image image = LoadImageFromMemory(".jpg", data, size);
    if (!image.data) return 0;
    ImageFormat(&image, PIXELFORMAT_UNCOMPRESSED_R8G8B8A8);
    int ok = image.width == width && image.height == height;
    if (ok) memcpy(rgba, image.data, (size_t)width * height * 4);
    UnloadImage(image);
    return ok;
}

/* An MP3 read as stereo floats at any rate (linear resampling). */
typedef struct {
    drmp3 mp3;
    double step, position;   /* source frames per output frame; position within `in` */
    float in[4096 * 2];
    int count;
    int done;
} Mp3;

void *nx_mp3_open(const char *path, int rate) {
    Mp3 *m = calloc(1, sizeof *m);
    if (!m) return NULL;
    if (!drmp3_init_file(&m->mp3, path, NULL) || m->mp3.channels < 1 || m->mp3.channels > 2) {
        free(m);
        return NULL;
    }
    m->step = (double)m->mp3.sampleRate / rate;
    return m;
}

/* Keeps the last frame and reads more after it. */
static void refill(Mp3 *m) {
    float raw[2048 * 2];
    int channels = (int)m->mp3.channels;
    int keep = m->count > 0 ? 1 : 0;
    if (keep) {
        m->in[0] = m->in[(m->count - 1) * 2];
        m->in[1] = m->in[(m->count - 1) * 2 + 1];
        m->position -= m->count - 1;
    }
    int got = (int)drmp3_read_pcm_frames_f32(&m->mp3, 2048, raw);
    for (int i = 0; i < got; i++) {
        m->in[(keep + i) * 2] = raw[i * channels];
        m->in[(keep + i) * 2 + 1] = raw[i * channels + channels - 1];
    }
    m->count = keep + got;
    if (got == 0) m->done = 1;
}

/* Writes up to `frames` stereo frames; returns how many, 0 at the end. */
int nx_mp3_read(void *handle, float *out, int frames) {
    Mp3 *m = handle;
    int n = 0;
    while (n < frames) {
        int i = (int)m->position;
        if (i + 1 >= m->count) {
            if (m->done) break;
            refill(m);
            continue;
        }
        float t = (float)(m->position - i);
        for (int c = 0; c < 2; c++)
            out[n * 2 + c] = m->in[i * 2 + c] * (1 - t) + m->in[(i + 1) * 2 + c] * t;
        n++;
        m->position += m->step;
    }
    return n;
}

void nx_mp3_close(void *handle) {
    Mp3 *m = handle;
    drmp3_uninit(&m->mp3);
    free(m);
}
