"""Les cartes du globe de Marchés (static/fv3d/img/), fabriquées à partir des images de la NASA (domaine public) :
Blue Marble (jour), Black Marble (lumières des villes) et le relief. Les originaux viennent du paquet npm three-globe :
    npm pack three-globe@2.31.0 && tar xzf three-globe-2.31.0.tgz
    python tools/make_earth_maps.py package/example/img
Il faut Pillow et numpy."""

import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

OUT = Path(__file__).resolve().parent.parent / "static" / "fv3d" / "img"
SIZE = (2048, 1024)


def load(path: Path, mode: str = "RGB") -> np.ndarray:
    return np.asarray(Image.open(path).convert(mode).resize(SIZE, Image.LANCZOS), dtype=np.float32) / 255


def main(src: Path) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    day, night = load(src / "earth-blue-marble.jpg"), load(src / "earth-night.jpg")
    relief = load(src / "earth-topology.png", "L")
    water = np.asarray(Image.open(src / "earth-water.png").convert("L").resize(SIZE, Image.LANCZOS)
                       .filter(ImageFilter.GaussianBlur(0.7)), dtype=np.float32) / 255
    # l'océan : un bleu de globe de bureau ; les fonds marins restent lisibles, les côtes s'éclaircissent
    depth = np.clip(day[..., 2] * 1.5, 0, 1)[..., None]
    sea = np.array([0.075, 0.20, 0.36]) * (1 - depth) + np.array([0.27, 0.50, 0.66]) * depth
    # les terres : plus claires que vues de l'espace, un ombrage du relief (lumière au nord-ouest)
    land = np.clip(day, 0, 1) ** 0.72
    grey = land.mean(axis=2, keepdims=True)
    land = np.clip(grey + (land - grey) * 1.12, 0, 1) * np.array([1.0, 0.985, 0.93])
    dy, dx = np.gradient(relief)
    land = np.clip(land * (1 + np.clip((dx + dy) * 5, -0.35, 0.35))[..., None], 0, 1)
    out = land * (1 - water[..., None]) + sea * water[..., None]
    # parallèles et méridiens, tous les 15 degrés
    w, h = SIZE
    for k in range(24):
        out[:, int(k * w / 24)] = out[:, int(k * w / 24)] * 0.8 + 0.2
    for k in range(1, 12):
        y = int(k * h / 12)
        out[y] = out[y] * (0.6 if k == 6 else 0.8) + (0.4 if k == 6 else 0.2)
    save(out, "earth-day.jpg", 86)
    # la nuit : seulement les lumières (ce qui tire vers le jaune), le bleu de l'image d'origine est retiré
    glow = np.clip((night[..., 0] - night[..., 2] * 0.7 - 0.02) * 5, 0, 1) * (1 - water)
    save(np.stack([glow, glow * 0.76, glow * 0.42], axis=2), "earth-night.jpg", 80)
    soft = Image.fromarray((relief ** 0.8 * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.8))
    soft.resize((1024, 512), Image.LANCZOS).save(OUT / "earth-relief.jpg", quality=88, optimize=True)


def save(data: np.ndarray, name: str, quality: int) -> None:
    Image.fromarray((np.clip(data, 0, 1) * 255).astype(np.uint8)).save(OUT / name, quality=quality, optimize=True, progressive=True)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
