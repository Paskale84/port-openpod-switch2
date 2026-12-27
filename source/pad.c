/* Controller for the gilrs replacement. */
#include <stdio.h>
#include <switch.h>

unsigned long long nx_pad(int *sticks) {
    static PadState pad;
    static int ready;
    if (!ready) {
        padConfigureInput(1, HidNpadStyleSet_NpadStandard);
        padInitializeDefault(&pad);
        ready = 1;
    }
    padUpdate(&pad);
    HidAnalogStickState left = padGetStickPos(&pad, 0), right = padGetStickPos(&pad, 1);
    sticks[0] = left.x;
    sticks[1] = left.y;
    sticks[2] = right.x;
    sticks[3] = right.y;
    return padGetButtons(&pad);
}

/* 1080p in the hand; in the dock the TV's size, up to 4K. A file named "1080p" in the
   game's folder keeps 1080p. */
void nx_screen_size(int *width, int *height) {
    s32 w = 0, h = 0;
    *width = 1920;
    *height = 1080;
    FILE *off = fopen("sdmc:/switch/openpod/1080p", "r");
    if (off) { fclose(off); return; }
    if (appletGetOperationMode() != AppletOperationMode_Console) return;
    if (R_SUCCEEDED(appletGetDefaultDisplayResolution(&w, &h)) && w > 1920 && w <= 3840 && h > 1080 && h <= 2160) {
        *width = w;
        *height = h;
    }
}
