# Logo

A barrel that hides under a cowboy hat: a Prop (teal) with a Hunter's hat (orange-red).

| File | What it becomes |
| --- | --- |
| `kit/wide.png` | `content/ui/pictures/logo.webp`, on the main menu |
| `kit/app-icon.png` | `platforms/macos/AppIcon.icon`, the icon in the Dock and Finder. macOS rounds its corners |

To change the logo, put new pictures in `kit/` under the same names and run `python make.py`. It repairs the edges, adds
the shadow and prints the size of `logo.webp`, which must stand in `game/ui/catalogue.cpp`.
