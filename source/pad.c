/* Controller for the gilrs replacement. */
#include <stdio.h>
#include <switch.h>

static void rumble_send(void);

/* Up to two players. The places where a controller can be: the console itself (Joy-Con attached),
   controller 1, controller 2. */
enum { CONSOLE, FIRST, SECOND, PLACES };
static PadState place[PLACES];
static int player_place[2] = { FIRST, -1 };    /* who holds what; -1: nobody */
static int shared;                             /* one player: every controller is his */

/* One Joy-Con held sideways, its rail up: its buttons and stick as they lie in the hands, by the
   names of a whole controller. A is the lower button, B the right one, as those names stand for;
   SL and SR are ZL and ZR, the left and the upper button L and R. */
static u64 sideways(u64 in, int left, s32 *x, s32 *y) {
    static const struct { u64 from, to; } l[] = {
        { HidNpadButton_Left, HidNpadButton_A }, { HidNpadButton_Down, HidNpadButton_B },
        { HidNpadButton_Up, HidNpadButton_L }, { HidNpadButton_Right, HidNpadButton_R },
        { HidNpadButton_LeftSL, HidNpadButton_ZL }, { HidNpadButton_LeftSR, HidNpadButton_ZR },
        { HidNpadButton_L, HidNpadButton_ZL }, { HidNpadButton_ZL, HidNpadButton_ZR },
        { HidNpadButton_Minus, HidNpadButton_Plus }, { HidNpadButton_StickL, HidNpadButton_Minus } },
      r[] = {
        { HidNpadButton_A, HidNpadButton_A }, { HidNpadButton_X, HidNpadButton_B },
        { HidNpadButton_B, HidNpadButton_L }, { HidNpadButton_Y, HidNpadButton_R },
        { HidNpadButton_RightSL, HidNpadButton_ZL }, { HidNpadButton_RightSR, HidNpadButton_ZR },
        { HidNpadButton_R, HidNpadButton_ZL }, { HidNpadButton_ZR, HidNpadButton_ZR },
        { HidNpadButton_Plus, HidNpadButton_Plus }, { HidNpadButton_StickR, HidNpadButton_Minus } };
    u64 out = 0;
    for (int i = 0; i < 10; i++) {
        const u64 from = left ? l[i].from : r[i].from, to = left ? l[i].to : r[i].to;
        if (in & from) out |= to;
    }
    const s32 px = *x, py = *y;
    *x = left ? -py : py;
    *y = left ? px : -px;
    return out;
}

/* a place's buttons and its two sticks; 0: nothing is there */
static int read_place(int at, u64 *bits, int *sticks) {
    const PadState *pad = &place[at];
    if (!padIsConnected(pad)) return 0;
    const u32 style = padGetStyleSet(pad);
    HidAnalogStickState left = padGetStickPos(pad, 0), right = padGetStickPos(pad, 1);
    *bits = padGetButtons(pad) & 0xFFFF;
    if (!(style & HidNpadStyleSet_NpadFullCtrl) && (style & (HidNpadStyleTag_NpadJoyLeft | HidNpadStyleTag_NpadJoyRight))) {
        const int is_left = (style & HidNpadStyleTag_NpadJoyLeft) != 0;
        s32 x = is_left ? left.x : right.x, y = is_left ? left.y : right.y;
        *bits = sideways(padGetButtons(pad), is_left, &x, &y);
        left.x = x; left.y = y;
        right.x = right.y = 0;
    }
    sticks[0] = left.x; sticks[1] = left.y; sticks[2] = right.x; sticks[3] = right.y;
    return 1;
}

/* One pair of Joy-Con and two players: the pair is parted, the left one stays controller 1, the
   right one becomes controller 2; for one player's race it is a pair again. */
static int parted;

/* also at the program's end (source/main.c) */
void nx_join_joycon(void) {
    if (!parted) return;
    parted = 0;
    hidSetNpadJoyAssignmentModeDual(HidNpadIdType_No1);
    hidSetNpadJoyAssignmentModeDual(HidNpadIdType_No2);
    hidMergeSingleJoyAsDualJoy(HidNpadIdType_No1, HidNpadIdType_No2);
}

static void part_joycon(int race) {
    static u64 tried;
    if (race == 2 && !padIsConnected(&place[SECOND]) && !padIsConnected(&place[CONSOLE]) &&
        padIsConnected(&place[FIRST]) && armTicksToNs(armGetSystemTick() - tried) > 1000000000ul) {
        const u32 style = padGetStyleSet(&place[FIRST]);
        if ((style & HidNpadStyleTag_NpadJoyDual) && !(style & HidNpadStyleTag_NpadFullKey)) {
            tried = armGetSystemTick();
            if (R_SUCCEEDED(hidSetNpadJoyAssignmentModeSingle(HidNpadIdType_No1, HidNpadJoyDeviceType_Left))) parted = 1;
        }
    } else if (race == 1) {
        nx_join_joycon();
    }
}

/* Reads both players' controllers: buttons and four numbers of sticks each. `race`: how many
   players race, 0 in the menus; one alone drives with every controller. Gives how many players
   have a controller. */
int nx_pads(int race, unsigned long long *buttons, int *sticks) {
    const int one = race == 1;
    static int ready;
    if (!ready) {
        ready = 1;
        padConfigureInput(2, HidNpadStyleSet_NpadStandard);
        hidSetNpadJoyHoldType(HidNpadJoyHoldType_Horizontal);
        padInitialize(&place[CONSOLE], HidNpadIdType_Handheld);
        padInitialize(&place[FIRST], HidNpadIdType_No1);
        padInitialize(&place[SECOND], HidNpadIdType_No2);
    }
    part_joycon(race);
    u64 bits[PLACES] = { 0 };
    int moved[PLACES][4] = { { 0 } }, there[PLACES];
    for (int i = 0; i < PLACES; i++) {
        padUpdate(&place[i]);
        there[i] = read_place(i, &bits[i], moved[i]);
    }
    /* two controllers apart from the console: theirs; else the console and the one that is there */
    int held[2] = { -1, -1 }, n = 0;
    for (int k = 0; k < 3 && n < 2; k++) {
        static const int apart[3] = { FIRST, SECOND, CONSOLE }, with[3] = { CONSOLE, FIRST, SECOND };
        const int i = there[FIRST] && there[SECOND] ? apart[k] : with[k];
        if (there[i]) held[n++] = i;
    }
    shared = one;
    for (int p = 0; p < 2; p++) {
        player_place[p] = held[p];
        buttons[p] = held[p] < 0 ? 0 : bits[held[p]];
        for (int k = 0; k < 4; k++) sticks[4 * p + k] = held[p] < 0 ? 0 : moved[held[p]][k];
    }
    if (one)
        for (int i = 0; i < PLACES; i++) {
            buttons[0] |= bits[i];
            for (int k = 0; k < 4; k += 2) {        /* the stick that is pushed most */
                const long long now = (long long)sticks[k] * sticks[k] + (long long)sticks[k + 1] * sticks[k + 1];
                const long long his = (long long)moved[i][k] * moved[i][k] + (long long)moved[i][k + 1] * moved[i][k + 1];
                if (his > now) { sticks[k] = moved[i][k]; sticks[k + 1] = moved[i][k + 1]; }
            }
        }
    rumble_send();                      /* (stops the motors once a race has stopped telling them) */
    return n;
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

/* The motors: each player's two hands, 0 to 1, low (160 Hz) and high (320 Hz). Told once a frame
   of a race; if nothing is told for a while (a menu, a loading screen) they stop. novibra.txt in
   the game's folder: none; rumble.txt: the strength in percent. */
static float rm_want[2][4];
static u64 rm_told[2];
static int rm_used;

static u64 now_ms(void) { return armTicksToNs(armGetSystemTick()) / 1000000; }

static void rumble_place(int at, const float *v) {
    static HidVibrationDeviceHandle dev[PLACES][2];
    static u32 open_tag[PLACES];
    static int count[PLACES];
    static float sent[PLACES][4];
    static const HidNpadIdType ids[PLACES] = { HidNpadIdType_Handheld, HidNpadIdType_No1, HidNpadIdType_No2 };
    const u32 set = hidGetNpadStyleSet(ids[at]);
    if (!set) { open_tag[at] = 0; return; }
    const u32 tag = (set & HidNpadStyleTag_NpadHandheld) ? HidNpadStyleTag_NpadHandheld
                  : (set & HidNpadStyleTag_NpadFullKey) ? HidNpadStyleTag_NpadFullKey
                  : (set & HidNpadStyleTag_NpadJoyDual) ? HidNpadStyleTag_NpadJoyDual : (set & (0u - set));
    if (tag != open_tag[at]) {
        const int n = (tag & (HidNpadStyleTag_NpadJoyLeft | HidNpadStyleTag_NpadJoyRight)) ? 1 : 2;
        count[at] = R_SUCCEEDED(hidInitializeVibrationDevices(dev[at], n, ids[at], (HidNpadStyleTag)tag)) ? n : 0;
        open_tag[at] = tag;
        sent[at][0] = -1.0f;
    }
    const int n = count[at];
    int same = 1;
    for (int i = 0; i < 4; i++) same &= v[i] == sent[at][i];
    if (!n || same) return;
    HidVibrationValue out[2];
    for (int i = 0; i < 2; i++) {
        /* one Joy-Con alone: the stronger of the two sides */
        const float low = n == 2 ? v[2 * i] : (v[0] > v[2] ? v[0] : v[2]);
        const float high = n == 2 ? v[2 * i + 1] : (v[1] > v[3] ? v[1] : v[3]);
        out[i] = (HidVibrationValue){ .amp_low = low, .freq_low = 160.0f, .amp_high = high, .freq_high = 320.0f };
    }
    hidSendVibrationValues(dev[at], out, n);
    for (int i = 0; i < 4; i++) sent[at][i] = v[i];
}

static void rumble_send(void) {
    if (!rm_used) return;
    for (int i = 0; i < PLACES; i++) {
        const int p = shared || player_place[0] == i ? 0 : player_place[1] == i ? 1 : -1;
        float v[4] = { 0 };
        if (p >= 0 && now_ms() - rm_told[p] <= 200)
            for (int k = 0; k < 4; k++) v[k] = rm_want[p][k];
        rumble_place(i, v);
    }
}

void nx_rumble(int player, float left_low, float left_high, float right_low, float right_high) {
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
    if (strength == 0.0f || player < 0 || player > 1) return;
    const float v[4] = { left_low, left_high, right_low, right_high };
    for (int i = 0; i < 4; i++) rm_want[player][i] = v[i] * strength > 1.0f ? 1.0f : v[i] * strength;
    rm_told[player] = now_ms();
    rm_used = 1;
    rumble_send();
}
