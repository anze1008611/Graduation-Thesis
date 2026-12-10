# data — 数据与处理脚本

```
data/
├── raw/        # 原始下载数据（体积大，不提交到仓库，脚本会自动下载）
└── scripts/
    ├── make_terrain_grid.py   # Copernicus DEM → 前端地形格网 webgis/public/terrain/
    └── make_park_map.py       # 阳明公园平面图 → 论文/图/阳明公园平面图.png / .svg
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

## 公园平面图

```bash
pip install matplotlib numpy
python data/scripts/make_park_map.py
```

输出 `论文/图/阳明公园平面图.png`（300 dpi，插入 Word 用）和 `.svg`（文字可编辑，可在 Inkscape / Illustrator 里微调）。
底图为 DEM 晕渲 + 分层设色 + 等高线（等高距 10 m，计曲线 50 m），叠加步道（按台阶、车道、林间步道、广场、街道分样式）、
景点、DSM 最高点，以及经纬网、指北针、比例尺、图例和资料说明。图中不放标题，图题“图 x-x 阳明公园平面图”在 Word 里加在图下方。
数据全部取自 `webgis/public/`，步道或景点更新后重新运行即可；制图范围、等高距在脚本开头修改。

## 步道线

`webgis/public/data/trails.geojson` 是天梯和主要步道的线数据（WGS84），2026-12-08 据卫星影像描绘的初稿，
坐标顺序为上山方向，顶层 `routes` 定义“天梯直上”“缓坡步道”两条对比路线。可在系统里用“编辑步道”修改后导出替换；
寒假实地采集 GNSS 轨迹后，用轨迹替换对应段的坐标（保持 `id` 不变，路线定义就不用改）。

数据许可：Copernicus DEM © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018
provided under COPERNICUS by the European Union and ESA; all rights reserved.
