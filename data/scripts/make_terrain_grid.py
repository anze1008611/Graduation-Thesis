"""把 Copernicus GLO-30 DEM 裁剪成前端可直接加载的高程格网。

输出（写到 webgis/public/terrain/）：
  dem.bin   小端 uint16 数组，行优先、北行在前，值 = (椭球高 + OFFSET) * 10，即分米
  dem.json  元数据：范围、行列数、编码方式、数据来源

高程基准：Copernicus DEM 为 EGM2008 正常高（近似海拔）。Cesium 需要 WGS84 椭球高，
h = H + N，N 为 EGM2008 大地水准面差距（研究区约 -3.0 m），由 PROJ 发布的 EGM2008 格网插值得到。

用法：
  pip install rasterio numpy
  python data/scripts/make_terrain_grid.py               # 自动下载所需文件到 data/raw/
  python data/scripts/make_terrain_grid.py --half 0.05   # 调整裁剪半径（度）
"""

import argparse
import json
import urllib.request
from pathlib import Path

import numpy as np
import rasterio
from rasterio.enums import Resampling
from rasterio.warp import reproject
from rasterio.windows import from_bounds

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
OUT = ROOT / "webgis" / "public" / "terrain"

DEM_URL = (
    "https://copernicus-dem-30m.s3.amazonaws.com/"
    "Copernicus_DSM_COG_10_N24_00_E114_00_DEM/Copernicus_DSM_COG_10_N24_00_E114_00_DEM.tif"
)
GEOID_URL = "https://cdn.proj.org/us_nga_egm08_25.tif"

# 研究区中心（与 webgis/src/config.js 中 PARK.center 一致）
CENTER = (114.939246, 24.443382)
OFFSET = 100.0  # 编码偏移，保证 uint16 不出现负值


def fetch(url: str, path: Path) -> Path:
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        print(f"下载 {url}")
        urllib.request.urlretrieve(url, path)
    return path


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--half", type=float, default=0.08, help="裁剪半径（度），默认 0.08，约 16 km × 18 km")
    args = ap.parse_args()

    dem_path = fetch(DEM_URL, RAW / "Copernicus_DSM_COG_10_N24_00_E114_00_DEM.tif")
    geoid_path = fetch(GEOID_URL, RAW / "us_nga_egm08_25.tif")

    west, east = CENTER[0] - args.half, CENTER[0] + args.half
    south, north = CENTER[1] - args.half, CENTER[1] + args.half

    with rasterio.open(dem_path) as src:
        win = from_bounds(west, south, east, north, src.transform).round_offsets().round_lengths()
        H = src.read(1, window=win).astype(np.float64)
        transform = src.window_transform(win)
        crs = src.crs
    rows, cols = H.shape

    # 大地水准面差距 N：把 EGM2008 格网双线性重采样到 DEM 格网上
    N = np.zeros_like(H)
    with rasterio.open(geoid_path) as g:
        reproject(
            source=rasterio.band(g, 1),
            destination=N,
            dst_transform=transform,
            dst_crs=crs,
            resampling=Resampling.bilinear,
        )

    h = H + N  # WGS84 椭球高
    enc = np.clip(np.round((h + OFFSET) * 10), 0, 65535).astype("<u2")

    # 实际范围以像元边界为准（左上角像元的左上角 ~ 右下角像元的右下角）
    x0, y0 = transform * (0, 0)
    x1, y1 = transform * (cols, rows)
    meta = {
        "source": "Copernicus DEM GLO-30，EGM2008 正常高 + EGM2008 大地水准面差距 → WGS84 椭球高",
        "credit": "Copernicus DEM © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA",
        "west": x0, "east": x1, "south": y1, "north": y0,
        "cols": cols, "rows": rows,
        "encoding": "uint16 little-endian, row-major from north; height_m = value / 10 - offset",
        "offset": OFFSET,
        "geoid_N_m": {"min": round(float(N.min()), 3), "max": round(float(N.max()), 3), "mean": round(float(N.mean()), 3)},
        "height_m": {"min": round(float(h.min()), 1), "max": round(float(h.max()), 1)},
    }

    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "dem.bin").write_bytes(enc.tobytes())
    (OUT / "dem.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(meta, ensure_ascii=False, indent=2))
    print(f"已写出 {OUT / 'dem.bin'}（{enc.nbytes / 1024:.0f} KB）")


if __name__ == "__main__":
    main()
