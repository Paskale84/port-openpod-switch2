/* Controller for the gilrs replacement. */
#include <stdio.h>
#include <switch.h>

static void rumble_send(void);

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
    rumble_send();                      /* (stops the motors once a race has stopped telling them) */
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

/* The motors: each hand its own strength, 0 to 1, low (160 Hz) and high (320 Hz). Told once a
   frame of a race; if nothing is told for a while (a menu, a loading screen) they stop.
   novibra.txt in the game's folder: none; rumble.txt: the strength in percent. */
static float rm_want[4], rm_sent[4] = { -1, -1, -1, -1 };
static u64 rm_told;
static int rm_used;

static u64 now_ms(void) { return armTicksToNs(armGetSystemTick()) / 1000000; }

static void rumble_send(void) {
    static HidVibrationDeviceHandle dev[2];
    static HidNpadIdType open_id;
    static u32 open_tag;
    static int n;
    if (!rm_used) return;
    float v[4];
    for (int i = 0; i < 4; i++) v[i] = now_ms() - rm_told > 200 ? 0.0f : rm_want[i];
    const u32 hand = hidGetNpadStyleSet(HidNpadIdType_Handheld);
    const HidNpadIdType id = hand ? HidNpadIdType_Handheld : HidNpadIdType_No1;
    const u32 set = hand ? hand : hidGetNpadStyleSet(HidNpadIdType_No1);
    if (!set) return;
    const u32 tag = (set & HidNpadStyleTag_NpadHandheld) ? HidNpadStyleTag_NpadHandheld
                  : (set & HidNpadStyleTag_NpadFullKey) ? HidNpadStyleTag_NpadFullKey
                  : (set & HidNpadStyleTag_NpadJoyDual) ? HidNpadStyleTag_NpadJoyDual : (set & (0u - set));
    if (tag != open_tag || id != open_id) {
        n = (tag & (HidNpadStyleTag_NpadJoyLeft | HidNpadStyleTag_NpadJoyRight)) ? 1 : 2;
        if (R_FAILED(hidInitializeVibrationDevices(dev, n, id, (HidNpadStyleTag)tag))) n = 0;
        open_tag = tag;
        open_id = id;
        rm_sent[0] = -1.0f;
    }
    if (!n) return;
    int same = 1;
    for (int i = 0; i < 4; i++) same &= v[i] == rm_sent[i];
    if (same) return;
    HidVibrationValue out[2];
    for (int i = 0; i < 2; i++) {
        /* one Joy-Con alone: the stronger of the two sides */
        const float low = n == 2 ? v[2 * i] : (v[0] > v[2] ? v[0] : v[2]);
        const float high = n == 2 ? v[2 * i + 1] : (v[1] > v[3] ? v[1] : v[3]);
        out[i] = (HidVibrationValue){ .amp_low = low, .freq_low = 160.0f, .amp_high = high, .freq_high = 320.0f };
    }
    hidSendVibrationValues(dev, out, n);
    for (int i = 0; i < 4; i++) rm_sent[i] = v[i];
}

void nx_rumble(float left_low, float left_high, float right_low, float right_high) {
    static float strength = -1.0f;
    if (strength < 0.0f) {
        int percent = 100;
        FILE *f = fopen("sdmc:/switch/openpod/rumble.txt", "r");
        if (f) {
            if (fscanf(f, "%d", &percent) != 1) percent = 100;
            fclose(f);
        }
        f = fopen("sdmc:/switch/openpod/novibra.txt", "r");
        if (f) {
            fclose(f);
            percent = 0;
        }
        strength = (percent < 0 ? 0 : percent > 300 ? 300 : percent) / 100.0f;
    }
    if (strength == 0.0f) return;
    const float v[4] = { left_low, left_high, right_low, right_high };
    for (int i = 0; i < 4; i++) rm_want[i] = v[i] * strength > 1.0f ? 1.0f : v[i] * strength;
    rm_told = now_ms();
    rm_used = 1;
    rumble_send();
}
