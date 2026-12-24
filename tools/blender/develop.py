"""Range les photos de photo.py dans le site : static/objects/<objet>/00.webp… (rotation), poster.webp et spots.json.

    python tools/blender/develop.py <affiches> <images>        # Pillow ; puis photo.py --motion

L'affiche (l'image du milieu, plus grande) s'affiche tout de suite ; les autres ne se chargent que pour la faire pivoter.
Le bord de chaque photo s'efface en douceur : l'ombre portée ne s'arrête jamais net."""

import json
import sys
from pathlib import Path

from PIL import Image, ImageChops, ImageFilter

ROOT = Path(__file__).resolve().parents[2] / "static"
MINI = 480   # la vignette des téléphones et des pages vides (static/renders/)


def fade(shot: Image.Image) -> Image.Image:
    """L'ombre s'efface bien avant le bord ; l'objet lui-même (presque opaque) garde sa netteté."""
    w, h = shot.size
    alpha = shot.getchannel("A")

    def ramp(size: int, edge: float) -> list[int]:
        steps = [min(1.0, min(i, size - 1 - i) / (size * edge)) for i in range(size)]
        return [int(255 * k * k * (3 - 2 * k)) for k in steps]

    side, down = Image.new("L", (w, 1)), Image.new("L", (1, h))
    side.putdata(ramp(w, 0.24))
    down.putdata([255 if i < h / 2 else v for i, v in enumerate(ramp(h, 0.10))])
    soft = ImageChops.multiply(side.resize((w, h)), down.resize((w, h)))
    solid = alpha.point(lambda a: 255 if a > 205 else 0).filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(1.2))
    shot.putalpha(ImageChops.multiply(alpha, ImageChops.lighter(soft, solid)))
    return shot


def trim(poster: Image.Image) -> Image.Image:
    """La vignette, au plus près de l'objet : l'ombre s'efface avant le bord au lieu d'être coupée net."""
    alpha = poster.getchannel("A")
    solid = alpha.point(lambda a: 255 if a > 190 else 0)
    left, top, right, bottom = solid.getbbox()
    w, h = right - left, bottom - top
    mini = poster.crop((left, top, right, bottom))
    side, down = Image.new("L", (w, 1)), Image.new("L", (1, h))
    side.putdata([int(255 * min(1.0, min(i, w - 1 - i) / (w * 0.22))) for i in range(w)])
    down.putdata([int(255 * min(1.0, (h - 1 - i) / (h * 0.10))) for i in range(h)])
    soft = ImageChops.multiply(side.resize((w, h)), down.resize((w, h)))
    keep = solid.crop((left, top, right, bottom)).filter(ImageFilter.GaussianBlur(1))
    mini.putalpha(ImageChops.multiply(mini.getchannel("A"), ImageChops.lighter(soft, keep)))
    return mini


def main(posters: Path, frames: Path) -> None:
    for folder in sorted(posters.iterdir()):
        out, total = ROOT / "objects" / folder.name, 0
        out.mkdir(parents=True, exist_ok=True)
        poster = fade(Image.open(next(folder.glob("*.png"))).convert("RGBA"))
        poster.save(out / "poster.webp", quality=86, method=4)
        shots = sorted((frames / folder.name).glob("*.png"))
        turned = frames / folder.name / "spots.json"   # les points de toutes les photos, si l'objet tourne
        spots = json.loads((turned if turned.exists() else folder / "spots.json").read_text())
        complete = 0 < spots["frames"] - 1 <= len(shots)
        for shot in shots if complete else []:
            fade(Image.open(shot).convert("RGBA")).save(out / f"{shot.stem}.webp", quality=74, method=4)
        middle = 0 if spots["loop"] else spots["frames"] // 2
        if complete and f"{middle:02d}" not in {shot.stem for shot in shots}:   # l'angle de l'affiche n'est pas rendu deux fois
            poster.resize(Image.open(shots[0]).size, Image.Resampling.LANCZOS).save(out / f"{middle:02d}.webp", quality=74, method=4)
        spots["ready"] = complete
        (out / "spots.json").write_text(json.dumps(spots, separators=(",", ":")))
        mini = trim(poster)
        mini.thumbnail((MINI, MINI), Image.Resampling.LANCZOS)
        mini.save(ROOT / "renders" / f"{folder.name}.webp", quality=84, method=4)
        total = sum(path.stat().st_size for path in out.iterdir())
        print(f"{folder.name:10} {len(shots):3} images  affiche {(out / 'poster.webp').stat().st_size // 1024} Ko  total {total // 1024} Ko")


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
