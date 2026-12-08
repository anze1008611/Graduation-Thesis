# webgis — 阳明公园二三维一体化 WebGIS 前端

Vue3 + Vite + OpenLayers + CesiumJS。当前是项目骨架，已实现：

- **二三维分屏**：左 OpenLayers 二维，右 Cesium 三维，可切换“二维 / 分屏 / 三维”
- **视图同步**：在哪边操作就以哪边为准，中心、比例（每像素地面距离）、方位角双向同步；三维倾斜时保留俯仰角
- **要素联动**：点击任一视图中的景点，两边同时高亮，并弹出属性面板
- **底图切换**：矢量 / 影像。配置天地图 Key 后用天地图，否则暂用 OSM / Esri 影像
- **地形**：默认加载本地 Copernicus 30 m DEM（`public/terrain/`，由 `data/scripts/make_terrain_grid.py` 生成），可放大 1–3 倍；也可配置 Cesium ion 全球地形或自建 quantized-mesh 地形服务
- **高程查询**：属性面板显示景点处的 DEM 高程

## 运行

需要 Node.js 18 以上（推荐 20 或 22）。

```bash
cd webgis
npm install
npm run dev      # 开发模式，浏览器打开 http://localhost:5173
npm test         # 单元测试（二三维比例换算）
npm run build    # 打包到 dist/，可直接用 Nginx 发布
```

## 配置

复制 `.env.example` 为 `.env.local`，按需填写：

| 变量 | 作用 |
|---|---|
| `VITE_TDT_KEY` | 天地图浏览器端 Key，填写后底图换成天地图矢量/影像及注记 |
| `VITE_CESIUM_ION_TOKEN` | Cesium ion Token，填写后加载 Cesium World Terrain |
| `VITE_TERRAIN_URL` | 自建地形服务地址（优先级最高），如 `/terrain/` |

`.env.local` 已在 `.gitignore` 中，Key 不会提交到仓库。

## 目录

```
webgis/
├── public/data/poi.geojson      # 景点与设施（天地图影像标定，待实地核对）
├── public/terrain/              # 本地 DEM 格网 dem.bin + dem.json
├── src/
│   ├── config.js                # 研究区中心、环境变量
│   ├── cesium-base.js           # Cesium 静态资源路径
│   ├── layers/basemaps.js       # 底图定义（天地图 / OSM / Esri）
│   ├── terrain/demGrid.js       # DEM 格网读取与双线性插值
│   ├── terrain/demTerrainProvider.js  # 用 DEM 格网生成 Cesium 地形瓦片
│   ├── stores/map.js            # Pinia 状态：显示模式、主导视图、底图、选中要素
│   ├── sync/viewMath.js         # 分辨率 ↔ 视距、旋转 ↔ 方位 的换算公式
│   ├── sync/viewSync.js         # 二三维相机同步
│   ├── components/
│   │   ├── TopBar.vue           # 顶栏：视图模式、底图切换
│   │   ├── MapView2D.vue        # OpenLayers 二维地图
│   │   ├── SceneView3D.vue      # Cesium 三维场景
│   │   └── InfoPanel.vue        # 要素属性面板
│   └── App.vue                  # 分屏布局，组装同步
└── tests/                       # 单元测试：比例换算、DEM 插值
```

## 同步原理（论文可用）

让两个视图“每个屏幕像素代表的地面距离”相等：

- 二维：OpenLayers 的分辨率 r 是 EPSG:3857 下的米/像素，墨卡托投影在纬度 φ 处有 1/cosφ 的长度变形，地面米/像素 g = r·cosφ。
- 三维：竖直视场角为 fovy、相机到视点距离为 d 时，画面竖直方向覆盖地面 2·d·tan(fovy/2)，故 g = 2·d·tan(fovy/2) / H（H 为画布高度，像素）。
- 二维 → 三维：d = g·H / (2·tan(fovy/2))，以地表点为视点，保持三维当前俯仰角，方位角 heading = −rotation。
- 三维 → 二维：取画面中心射线与地形（无地形时为椭球面）的交点为二维中心，用该点到相机的距离 d 反算 r。
- 防止循环触发：记录用户最近在哪个视图上按下鼠标或滚动滚轮，只让该视图驱动另一个。
- 消除延迟：二维变化只打标记，在 Cesium 每帧渲染前（preRender）统一更新相机；三维在每帧渲染后（postRender）比较相机姿态，一有变化就更新二维并立即重绘（renderSync），两边在同一帧内完成。

## 本地地形原理（论文可用）

研究区只有十几千米见方，不必搭建地形切片服务：

1. 预处理（Python）：裁剪 Copernicus DEM，加大地水准面差距 N 换算为椭球高，编码成 uint16 格网（约 570 KB）。
2. 前端（`CustomHeightmapTerrainProvider`）：Cesium 请求某个地形瓦片时，按瓦片经纬度范围生成 33×33 个采样点，
   在 DEM 格网上双线性插值得到高度图；相邻瓦片共用边界采样点，拼接无缝。
3. 研究区外高程在 0.02° 内线性降到 0，避免格网边缘出现陡崖；完全在研究区外的瓦片直接返回全 0 高度图。

## 注意

- 研究区中心 `PARK.center` 和 `poi.geojson` 里的坐标已在天地图影像上人工标定（2026-12-08），寒假实地 GNSS 采集后再核对替换。
- 天地图会拒绝境外 IP。开着代理（尤其是 Clash 的 TUN 模式）时地图会一片空白，顶栏会提示“底图加载失败”。在代理规则里给 `tianditu.gov.cn` 设直连，或者关掉代理。
- 修正景点位置：点顶栏“编辑点位”，在二维地图上把点拖到正确位置（三维同步更新），再点“导出”下载 `poi.geojson`，替换 `public/data/poi.geojson` 后刷新即可保存。
- 校准坐标：鼠标在二维地图上移动时，状态栏右侧显示该点经纬度（WGS84，6 位小数约 0.1 m）；在二维空白处单击，坐标会复制到剪贴板。顶栏“复位”回到公园中心、正北俯视。
- 不要使用高德、百度底图：它们是 GCJ-02 / BD-09 加偏坐标，叠加实测数据会偏几百米。
