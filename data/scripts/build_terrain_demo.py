"""生成单文件三维地形展示页：展示/阳明公园三维地形.html

从 webgis/public/terrain/dem.bin 裁出公园周边一小块（默认 ±0.04°，约 8 km 见方），
以 base64 嵌入 HTML，双击即可在浏览器中打开，无需启动开发服务器。
Cesium 从国内镜像 npmmirror 加载，失败时改用 jsDelivr。

用法：python data/scripts/build_terrain_demo.py [--half 0.04]
"""

import argparse
import base64
import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
TERRAIN = ROOT / "webgis" / "public" / "terrain"
POI = ROOT / "webgis" / "public" / "data" / "poi.geojson"
OUT = ROOT / "展示" / "阳明公园三维地形.html"
CENTER = (114.939246, 24.443382)
CESIUM_VERSION = "1.148.1"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--half", type=float, default=0.04)
    args = ap.parse_args()

    meta = json.loads((TERRAIN / "dem.json").read_text(encoding="utf-8"))
    grid = np.frombuffer((TERRAIN / "dem.bin").read_bytes(), dtype="<u2").reshape(meta["rows"], meta["cols"])
    dx = (meta["east"] - meta["west"]) / meta["cols"]
    dy = (meta["north"] - meta["south"]) / meta["rows"]

    c0 = max(int((CENTER[0] - args.half - meta["west"]) / dx), 0)
    c1 = min(int(np.ceil((CENTER[0] + args.half - meta["west"]) / dx)), meta["cols"])
    r0 = max(int((meta["north"] - (CENTER[1] + args.half)) / dy), 0)
    r1 = min(int(np.ceil((meta["north"] - (CENTER[1] - args.half)) / dy)), meta["rows"])
    sub = np.ascontiguousarray(grid[r0:r1, c0:c1])

    dem = {
        "west": meta["west"] + c0 * dx, "east": meta["west"] + c1 * dx,
        "north": meta["north"] - r0 * dy, "south": meta["north"] - r1 * dy,
        "cols": int(sub.shape[1]), "rows": int(sub.shape[0]),
        "offset": meta["offset"], "geoidN": meta["geoid_N_m"]["mean"],
        "credit": meta["credit"],
    }
    poi = json.loads(POI.read_text(encoding="utf-8"))
    html = TEMPLATE
    for key, val in {
        "__DEM_META__": json.dumps(dem, ensure_ascii=False),
        "__DEM_B64__": base64.b64encode(sub.tobytes()).decode(),
        "__POI__": json.dumps(poi, ensure_ascii=False),
        "__CENTER__": json.dumps(CENTER),
        "__V__": CESIUM_VERSION,
    }.items():
        html = html.replace(key, val)
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(html, encoding="utf-8")
    print(f"已生成 {OUT}（{OUT.stat().st_size / 1024:.0f} KB，格网 {dem['cols']}×{dem['rows']}）")


TEMPLATE = r"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>阳明公园三维地形</title>
<style>
  html, body, #globe { width: 100%; height: 100%; margin: 0; overflow: hidden; }
  body { font-family: -apple-system, "PingFang SC", "Microsoft YaHei", sans-serif; font-size: 14px; }
  .card {
    position: absolute; z-index: 10; background: rgba(255,255,255,.94); color: #1f2933;
    border-radius: 8px; box-shadow: 0 2px 12px rgba(0,0,0,.2); padding: 12px 14px;
  }
  #panel { top: 12px; left: 12px; width: 236px; }
  #panel h1 { font-size: 16px; margin: 0 0 2px; color: #1d3c34; }
  #panel .sub { font-size: 12px; color: #868e96; margin-bottom: 10px; }
  .row { margin: 8px 0; }
  .row b { display: block; font-size: 12px; color: #495057; margin-bottom: 4px; font-weight: 600; }
  button {
    font: inherit; font-size: 13px; cursor: pointer; margin: 0 4px 4px 0; padding: 3px 10px;
    border: 1px solid #1d3c34; background: #fff; color: #1d3c34; border-radius: 4px;
  }
  button.on { background: #1d3c34; color: #fff; }
  #exag { width: 150px; vertical-align: middle; }
  #readout { bottom: 34px; left: 12px; font-size: 13px; font-variant-numeric: tabular-nums; min-width: 236px; }
  #msg { top: 50%; left: 50%; transform: translate(-50%, -50%); display: none; }
  .note { font-size: 11px; color: #868e96; line-height: 1.5; margin-top: 8px; }
</style>
</head>
<body>
<div id="globe"></div>

<div id="panel" class="card">
  <h1>阳明公园三维地形</h1>
  <div class="sub">和平县东山岭 · Copernicus 30 m DEM</div>
  <div class="row">
    <b>视角</b>
    <button data-view="overview">总览</button><button data-view="west">西坡</button><button data-view="summit">山顶</button><button data-view="top">俯视</button>
  </div>
  <div class="row">
    <b>地形夸张 <span id="exagVal">×2.0</span></b>
    <input id="exag" type="range" min="1" max="4" step="0.5" value="2">
  </div>
  <div class="row">
    <b>底图</b>
    <button id="baseEsri" class="on">Esri 影像</button><button id="baseTdt">天地图影像</button>
  </div>
  <div class="row">
    <label><input id="spin" type="checkbox"> 绕山旋转</label>
  </div>
  <div class="note">左键拖动平移，右键拖动或滚轮缩放，按住中键（或 Ctrl + 左键）拖动可倾斜旋转。</div>
</div>

<div id="readout" class="card">鼠标移到地面上查看高程</div>
<div id="msg" class="card"></div>

<script>
// ---- 内嵌数据（由 data/scripts/build_terrain_demo.py 生成）----
const DEM = __DEM_META__;
const DEM_B64 = "__DEM_B64__";
const POI = __POI__;
const CENTER = __CENTER__;
const MIRRORS = [
  "https://registry.npmmirror.com/cesium/__V__/files/Build/Cesium/",
  "https://cdn.jsdelivr.net/npm/cesium@__V__/Build/Cesium/"
];

// ---- 依次尝试镜像加载 Cesium ----
function loadCesium(i = 0) {
  if (i >= MIRRORS.length) {
    showMsg("Cesium 加载失败，请检查网络后刷新。");
    return;
  }
  const base = MIRRORS[i];
  window.CESIUM_BASE_URL = base;
  const css = document.createElement("link");
  css.rel = "stylesheet"; css.href = base + "Widgets/widgets.css";
  document.head.appendChild(css);
  const js = document.createElement("script");
  js.src = base + "Cesium.js";
  js.onload = start;
  js.onerror = () => { css.remove(); js.remove(); loadCesium(i + 1); };
  document.head.appendChild(js);
}

function showMsg(text) {
  const el = document.getElementById("msg");
  el.textContent = text; el.style.display = "block";
}

// ---- DEM 格网：双线性插值，格网外 0.01° 内平滑降到 0 ----
const raw = (() => {
  const bin = atob(DEM_B64), buf = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) buf[i] = bin.charCodeAt(i);
  return new Uint16Array(buf.buffer);
})();
const DX = (DEM.east - DEM.west) / DEM.cols, DY = (DEM.north - DEM.south) / DEM.rows, FADE = 0.01;
const cell = (i, j) => raw[i * DEM.cols + j] / 10 - DEM.offset;
function demHeight(lon, lat) {  // WGS84 椭球高（米）
  const out = Math.max(DEM.west - lon, 0, lon - DEM.east, DEM.south - lat, 0, lat - DEM.north);
  if (out >= FADE) return 0;
  let x = Math.min(Math.max((lon - DEM.west) / DX - 0.5, 0), DEM.cols - 1);
  let y = Math.min(Math.max((DEM.north - lat) / DY - 0.5, 0), DEM.rows - 1);
  const j0 = Math.floor(x), i0 = Math.floor(y);
  const j1 = Math.min(j0 + 1, DEM.cols - 1), i1 = Math.min(i0 + 1, DEM.rows - 1);
  const fx = x - j0, fy = y - i0;
  const h = (cell(i0, j0) * (1 - fx) + cell(i0, j1) * fx) * (1 - fy) + (cell(i1, j0) * (1 - fx) + cell(i1, j1) * fx) * fy;
  return h * (1 - out / FADE);
}
const altitude = (lon, lat) => demHeight(lon, lat) - DEM.geoidN; // 近似海拔（EGM2008）

function start() {
  const C = Cesium;
  const scheme = new C.GeographicTilingScheme();
  const N = 33, flat = new Float32Array(N * N), deg = C.Math.toDegrees;
  const terrain = new C.CustomHeightmapTerrainProvider({
    width: N, height: N, tilingScheme: scheme, credit: DEM.credit,
    callback(x, y, level) {
      const r = scheme.tileXYToRectangle(x, y, level);
      const w = deg(r.west), e = deg(r.east), s = deg(r.south), n = deg(r.north);
      if (e < DEM.west - FADE || w > DEM.east + FADE || n < DEM.south - FADE || s > DEM.north + FADE) return flat;
      const out = new Float32Array(N * N);
      for (let i = 0; i < N; i++) for (let j = 0; j < N; j++)
        out[i * N + j] = demHeight(w + (e - w) * j / (N - 1), n - (n - s) * i / (N - 1));
      return out;
    }
  });

  const viewer = new C.Viewer("globe", {
    baseLayer: false, terrainProvider: terrain,
    baseLayerPicker: false, geocoder: false, homeButton: false, sceneModePicker: false,
    navigationHelpButton: false, animation: false, timeline: false, fullscreenButton: false,
    infoBox: false, selectionIndicator: false
  });
  const scene = viewer.scene;
  viewer.useBrowserRecommendedResolution = false;
  scene.globe.depthTestAgainstTerrain = true;
  scene.globe.maximumScreenSpaceError = 1.5;
  scene.verticalExaggeration = 2;

  // ---- 底图：Esri 影像；天地图需要 Key（网址加 ?tk=你的Key，或点按钮时输入，保存在本机浏览器） ----
  const esri = new C.UrlTemplateImageryProvider({
    url: "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
    maximumLevel: 19, credit: "Esri World Imagery"
  });
  const tdtUrl = (layer, tk) =>
    `https://t{s}.tianditu.gov.cn/${layer}_w/wmts?SERVICE=WMTS&REQUEST=GetTile&VERSION=1.0.0&LAYER=${layer}` +
    `&STYLE=default&TILEMATRIXSET=w&FORMAT=tiles&TILEMATRIX={z}&TILEROW={y}&TILECOL={x}&tk=${tk}`;
  function setBase(kind) {
    let tk = new URLSearchParams(location.search).get("tk") || localStorage.getItem("tdt_tk");
    if (kind === "tdt" && !tk) {
      tk = prompt("请输入天地图浏览器端 Key（只保存在本机浏览器）：");
      if (!tk) return;
    }
    viewer.imageryLayers.removeAll();
    if (kind === "tdt") {
      localStorage.setItem("tdt_tk", tk);
      const sub = ["0", "1", "2", "3", "4", "5", "6", "7"];
      for (const layer of ["img", "cia"])
        viewer.imageryLayers.addImageryProvider(new C.UrlTemplateImageryProvider({
          url: tdtUrl(layer, tk), subdomains: sub, maximumLevel: 18, credit: "天地图"
        }));
    } else {
      viewer.imageryLayers.addImageryProvider(esri);
    }
    document.getElementById("baseEsri").classList.toggle("on", kind !== "tdt");
    document.getElementById("baseTdt").classList.toggle("on", kind === "tdt");
  }
  setBase(new URLSearchParams(location.search).get("tk") ? "tdt" : "esri");
  document.getElementById("baseEsri").onclick = () => setBase("esri");
  document.getElementById("baseTdt").onclick = () => setBase("tdt");

  // ---- 景点 ----
  for (const f of POI.features) {
    const [lon, lat] = f.geometry.coordinates;
    viewer.entities.add({
      position: C.Cartesian3.fromDegrees(lon, lat),
      point: { pixelSize: 10, color: C.Color.fromCssColorString("#e8590c"), outlineColor: C.Color.WHITE, outlineWidth: 2,
               heightReference: C.HeightReference.CLAMP_TO_GROUND, disableDepthTestDistance: Infinity },
      label: { text: `${f.properties.name}  ${altitude(lon, lat).toFixed(0)} m`, font: "14px Microsoft YaHei, sans-serif",
               fillColor: C.Color.WHITE, outlineColor: C.Color.fromCssColorString("#1d3c34"), outlineWidth: 4,
               style: C.LabelStyle.FILL_AND_OUTLINE, pixelOffset: new C.Cartesian2(0, -18),
               heightReference: C.HeightReference.CLAMP_TO_GROUND, disableDepthTestDistance: Infinity }
    });
  }

  // ---- 视角 ----
  const spin = document.getElementById("spin");
  let spinning = null;
  const target = () => {
    const k = scene.verticalExaggeration;
    return C.Cartesian3.fromDegrees(CENTER[0], CENTER[1], demHeight(CENTER[0], CENTER[1]) * k);
  };
  const VIEWS = {
    overview: [60, -35, 3600],   // 从西南方向斜看全园（方位、俯仰、距离）
    west:     [95, -15, 1500],   // 从西面看治理后的西坡
    summit:   [200, -22, 700],
    top:      [0, -90, 2200]
  };
  function fly(name) {
    const [h, p, r] = VIEWS[name];
    spinOff();
    viewer.camera.flyToBoundingSphere(new C.BoundingSphere(target(), 1), {
      offset: new C.HeadingPitchRange(C.Math.toRadians(h), C.Math.toRadians(p), r), duration: 1.6
    });
    document.querySelectorAll("[data-view]").forEach(b => b.classList.toggle("on", b.dataset.view === name));
  }
  document.querySelectorAll("[data-view]").forEach(b => (b.onclick = () => fly(b.dataset.view)));
  fly("overview");

  // ---- 地形夸张 ----
  const exag = document.getElementById("exag");
  exag.oninput = () => {
    scene.verticalExaggeration = Number(exag.value);
    document.getElementById("exagVal").textContent = "×" + Number(exag.value).toFixed(1);
  };

  // ---- 绕山旋转 ----
  function spinOff() { spin.checked = false; if (spinning) { spinning(); spinning = null; } viewer.camera.lookAtTransform(C.Matrix4.IDENTITY); }
  spin.onchange = () => {
    if (!spin.checked) return spinOff();
    viewer.camera.lookAt(target(), new C.HeadingPitchRange(viewer.camera.heading, Math.min(viewer.camera.pitch, -0.2), 2200));
    spinning = scene.preRender.addEventListener(() => viewer.camera.rotateRight(0.0025));
  };

  // ---- 鼠标处高程 ----
  const readout = document.getElementById("readout");
  new C.ScreenSpaceEventHandler(scene.canvas).setInputAction(e => {
    const ray = viewer.camera.getPickRay(e.endPosition);
    const p = ray && scene.globe.pick(ray, scene);
    if (!p) return;
    const c = C.Cartographic.fromCartesian(p);
    const lon = deg(c.longitude), lat = deg(c.latitude);
    readout.textContent = `经度 ${lon.toFixed(5)}°  纬度 ${lat.toFixed(5)}°  高程 ${altitude(lon, lat).toFixed(1)} m`;
  }, C.ScreenSpaceEventType.MOUSE_MOVE);
}

loadCesium();
</script>
</body>
</html>
"""

if __name__ == "__main__":
    main()
