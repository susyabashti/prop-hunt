"""Makes content/ui/pictures/smoke-film.webp from what tools/smoke_film.cpp wrote: python art/effects/smoke_film.py FILE"""
import sys
from pathlib import Path

from PIL import Image

whole = Image.frombytes("RGBA", (6 * 400, 4 * 400), Path(sys.argv[1]).read_bytes())
whole.save(Path(__file__).parents[2] / "content/ui/pictures/smoke-film.webp", quality=88, method=6)
