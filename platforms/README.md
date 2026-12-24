# Platforms

One folder per platform, each a thin shell around the shared game: window, input devices, GPU
backend, audio output, packaging. Today there is only [`macos/`](macos/) (Apple silicon).

[`common/`](common/) holds the little that every platform shares but that has to call the operating
system, such as sockets. [`server/`](server/) is the match server, which runs without a screen on macOS and
Linux.

If two platforms would need the same code and it does not call the operating system, it belongs in
[`game/`](../game/) instead.
