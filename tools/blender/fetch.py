"""Prépare ce dont photo.py a besoin, hors du dépôt : l'éclairage d'un studio photo et la carte des continents.

    python tools/blender/fetch.py <dossier>        # Pillow

L'éclairage vient de Poly Haven (licence CC0), la carte de Natural Earth (domaine public).
"""

import json
import sys
import urllib.request
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

HDRI = "https://dl.polyhaven.org/file/ph-assets/HDRIs/hdr/2k/studio_small_08_2k.hdr"
LAND = "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_50m_land.geojson"
WIDTH = 8192


def get(url: str) -> bytes:
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "blender-fetch/1.0"}), timeout=60) as answer:
        return answer.read()


def lands(target: Path) -> None:
    """Les terres en blanc, la mer en noir ; les côtes un peu adoucies : elles deviennent la pente du relief."""
    sheet = Image.new("L", (WIDTH, WIDTH // 2), 0)
    draw = ImageDraw.Draw(sheet)
    for feature in json.loads(get(LAND))["features"]:
        shape = feature["geometry"]
        for polygon in [shape["coordinates"]] if shape["type"] == "Polygon" else shape["coordinates"]:
            for k, ring in enumerate(polygon):
                draw.polygon([((lon + 180) / 360 * WIDTH, (90 - lat) / 180 * WIDTH / 2) for lon, lat, *_ in ring], fill=0 if k else 255)
    sheet.filter(ImageFilter.GaussianBlur(5)).resize((WIDTH // 2, WIDTH // 4), Image.Resampling.LANCZOS).save(target)


if __name__ == "__main__":
    root = Path(sys.argv[1])
    root.mkdir(parents=True, exist_ok=True)
    (root / "studio.hdr").write_bytes(get(HDRI))
    lands(root / "terres.png")
