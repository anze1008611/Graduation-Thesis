# data — 数据与处理脚本

```
data/
├── raw/        # 原始下载数据（体积大，不提交到仓库，脚本会自动下载）
└── scripts/
    └── make_terrain_grid.py   # Copernicus DEM → 前端地形格网 webgis/public/terrain/
```

## 地形格网

```bash
pip install rasterio numpy
python data/scripts/make_terrain_grid.py
```

- 数据源：Copernicus DEM GLO-30（30 m，AWS 公开数据集，免注册），图幅 N24 E114。
- 处理：以公园中心为准裁剪 ±0.08°（约 16 km × 18 km，东侧到图幅边界 115°E 为止），
  加上 EGM2008 大地水准面差距 N（研究区约 −3.0 m）换算为 WGS84 椭球高，按分米编码为 uint16。
- 输出：`webgis/public/terrain/dem.bin`（约 570 KB）和 `dem.json`（范围、行列数、编码）。
- Copernicus DEM 是 DSM（数字表面模型），高程包含树冠和建筑。山顶林地处比实际地面高约 10–20 m，
  论文中做地形精度对比时要说明。

数据许可：Copernicus DEM © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018
provided under COPERNICUS by the European Union and ESA; all rights reserved.
