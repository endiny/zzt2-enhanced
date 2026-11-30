# Debugging savestates

`before-first-news-report-captions-unsync.p2s` is the user-provided PCSX2
savestate before the first news report, retained in Git at the user's explicit
request to reproduce [subtitle timing issue #2](https://github.com/endiny/zzt2-enhanced/issues/2).

The exact emulator version and source-build SHA have not been established.
A savestate restores RAM, including executable code and text; loading it after
rebuilding an ISO can restore the old implementation. Use it for diagnosis.
Validate a fix from a fresh boot/ordinary memory-card save, or explicitly prove
that the intended code and text are loaded before treating a replay as evidence.
