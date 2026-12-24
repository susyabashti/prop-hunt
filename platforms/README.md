# Platforms

One folder per platform, each a thin shell around the shared game: window, input devices, GPU
backend, audio output, packaging. Today there is only [`macos/`](macos/) (Apple silicon).

If two platforms would need the same code, it belongs in [`game/`](../game/) instead.
