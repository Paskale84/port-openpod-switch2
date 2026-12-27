/* SDL audio for open-pod's AudioOutput, and the swap interval. */
#include <SDL.h>

static SDL_AudioDeviceID s_device;

int nx_audio_open(int rate, int frames) {
    if (SDL_InitSubSystem(SDL_INIT_AUDIO) != 0) return 0;
    SDL_AudioSpec want = {0}, have;
    want.freq = rate;
    want.format = AUDIO_F32SYS;
    want.channels = 2;
    want.samples = (Uint16)frames;
    s_device = SDL_OpenAudioDevice(NULL, 0, &want, &have, 0);
    if (!s_device) return 0;
    SDL_PauseAudioDevice(s_device, 0);
    return 1;
}

int nx_audio_queued(void) { return (int)(SDL_GetQueuedAudioSize(s_device) / (2 * sizeof(float))); }

void nx_audio_queue(const float *samples, int frames) {
    SDL_QueueAudio(s_device, samples, (Uint32)frames * 2 * sizeof(float));
}

void nx_audio_close(void) {
    if (s_device) SDL_CloseAudioDevice(s_device);
    s_device = 0;
}

void glfwSwapInterval(int interval) { SDL_GL_SetSwapInterval(interval); }
