#!/usr/bin/env python3
"""Orphans raylib's batch buffers before rewriting them. Usage: fix_raylib.py RLGL_H RCORE_SDL_C

Also retries the window with less antialiasing when the driver refuses it."""
import re
import sys

path = sys.argv[1]
text = open(path).read()
pattern = (r"glBufferSubData\(GL_ARRAY_BUFFER, 0, RLGL\.State\.vertexCounter\*(\d)\*sizeof\(([a-z ]+)\), "
           r"batch->vertexBuffer\[batch->currentBuffer\]\.(\w+)\);")


def orphan(match):
    size, kind = match.group(1), match.group(2)
    whole = f"batch->vertexBuffer[batch->currentBuffer].elementCount*4*{size}*sizeof({kind})"
    return f"glBufferData(GL_ARRAY_BUFFER, {whole}, NULL, GL_DYNAMIC_DRAW);\n        {match.group(0)}"


text, count = re.subn(pattern, orphan, text)
if count != 4:
    sys.exit(f"fix_raylib.py: expected 4 uploads, found {count}")
open(path, "w").write(text)

path = sys.argv[2]
text = open(path).read()
marker = "    if ((platform.window != NULL) && ((rlGetVersion() == RL_OPENGL_SOFTWARE) || (platform.glContext != NULL)))\n"
retry = """    // Switch 2: a driver may refuse an antialiased screen of this size: try 2x, then none
    for (int samples = 2; (samples >= 0) && FLAG_IS_SET(CORE.Window.flags, FLAG_MSAA_4X_HINT) &&
         ((platform.window == NULL) || (platform.glContext == NULL)); samples -= 2)
    {
        TRACELOG(LOG_WARNING, "SDL: antialiased window refused (%s), trying %ix", SDL_GetError(), samples);
        if (platform.window != NULL) SDL_DestroyWindow(platform.window);
        SDL_GL_SetAttribute(SDL_GL_MULTISAMPLEBUFFERS, (samples > 0)? 1 : 0);
        SDL_GL_SetAttribute(SDL_GL_MULTISAMPLESAMPLES, samples);
        platform.window = SDL_CreateWindow(CORE.Window.title, SDL_WINDOWPOS_UNDEFINED, SDL_WINDOWPOS_UNDEFINED,
                                           CORE.Window.screen.width, CORE.Window.screen.height, flags);
        platform.glContext = (platform.window != NULL)? SDL_GL_CreateContext(platform.window) : NULL;
    }
    {
        int samples = 0;
        SDL_GL_GetAttribute(SDL_GL_MULTISAMPLESAMPLES, &samples);
        TRACELOG(LOG_WARNING, "SDL: antialiasing in use: %ix", samples);
    }

"""
if text.count(marker) != 1:
    sys.exit("fix_raylib.py: window creation not found")
open(path, "w").write(text.replace(marker, retry + marker))
