// Compiles dr_mp3 (a single-header MP3 decoder) once, with its own settings.
// Third-party code: it is built without the engine's strict warnings. The files are read by
// the backend (SDL_LoadFile): no stdio here.
#define DR_MP3_IMPLEMENTATION
#define DR_MP3_NO_STDIO
#include "dr_mp3.h"
