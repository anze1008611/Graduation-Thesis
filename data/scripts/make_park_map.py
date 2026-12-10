"""绘制阳明公园平面图：论文/图/阳明公园平面图.png（300 dpi）和 .svg

数据全部取自仓库：
- 地形：webgis/public/terrain/dem.bin（Copernicus GLO-30，已换算为椭球高，这里减去平均大地水准面差距得近似海拔）
- 步道：webgis/public/data/trails.geojson
- 景点：webgis/public/data/poi.geojson
步道或景点更新后重新运行即可。

用法：pip install matplotlib numpy
      python data/scripts/make_park_map.py
"""

import json
import math
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib import patheffects  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap, LightSource  # noqa: E402
from matplotlib.font_manager import FontProperties, fontManager  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
TERRAIN = ROOT / "webgis" / "public" / "terrain"
DATA = ROOT / "webgis" / "public" / "data"
OUT = ROOT / "论文" / "图" / "阳明公园平面图"

# 制图范围（经纬度）：包住全部步道、景点和山顶，四周留一点余地
WEST, EAST, SOUTH, NORTH = 114.9343, 114.9452, 24.4408, 24.4476
STEP_M = 4  # 重采样格网间距（米），让等高线和晕渲更平滑
CONTOUR = 10  # 等高距（米）
INDEX_CONTOUR = 50  # 计曲线

# 中文字体：Windows 上用微软雅黑 / 黑体，Linux 上用文泉驿或思源黑体
for name in ["Microsoft YaHei", "SimHei", "Noto Sans CJK SC", "Source Han Sans SC", "WenQuanYi Zen Hei"]:
    if any(f.name == name for f in fontManager.ttflist):
        plt.rcParams["font.family"] = name
        break
plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["svg.fonttype"] = "none"  # SVG 中保留文字，方便在 Illustrator / Inkscape 里改

# 步道按类型分样式：(颜色, 线宽, 线型, 图例名)
KIND_STYLE = {
    "台阶": ("#c92a2a", 3.2, "-", "台阶（天梯）"),
    "车道": ("#495057", 3.0, "-", "车行道"),
    "步道": ("#8d5524", 2.2, (0, (4, 2)), "林间步道"),
    "广场": ("#e67700", 2.2, (0, (1, 1.5)), "广场通道"),
    "街道": ("#868e96", 2.6, "-", "城市街道"),
}
POI_STYLE = {
    "出入口": ("s", "#2f9e44"),
    "场馆": ("p", "#1971c2"),
    "观景点": ("^", "#e8590c"),
    "步道": ("o", "#c92a2a"),
}


def load_dem():
    meta = json.loads((TERRAIN / "dem.json").read_text(encoding="utf-8"))
    raw = np.frombuffer((TERRAIN / "dem.bin").read_bytes(), dtype="<u2").reshape(meta["rows"], meta["cols"])
    h = raw / 10.0 - meta["offset"] - meta["geoid_N_m"]["mean"]  # 近似海拔
    return meta, h


def bilinear(meta, h, lon, lat):
    dx = (meta["east"] - meta["west"]) / meta["cols"]
    dy = (meta["north"] - meta["south"]) / meta["rows"]
    x = np.clip((lon - meta["west"]) / dx - 0.5, 0, meta["cols"] - 1.001)
    y = np.clip((meta["north"] - lat) / dy - 0.5, 0, meta["rows"] - 1.001)
    j, i = np.floor(x).astype(int), np.floor(y).astype(int)
    fx, fy = x - j, y - i
    top = h[i, j] * (1 - fx) + h[i, j + 1] * fx
    bot = h[i + 1, j] * (1 - fx) + h[i + 1, j + 1] * fx
    return top * (1 - fy) + bot * fy


def main():
    meta, dem = load_dem()
    lat0 = (SOUTH + NORTH) / 2
    m_per_deg_lat = 6371008.8 * math.pi / 180
    m_per_deg_lon = m_per_deg_lat * math.cos(math.radians(lat0))

    # 在细格网上插值，得到平滑的地形面
    lons = np.arange(WEST, EAST, STEP_M / m_per_deg_lon)
    lats = np.arange(NORTH, SOUTH, -STEP_M / m_per_deg_lat)
    LON, LAT = np.meshgrid(lons, lats)
    Z = bilinear(meta, dem, LON, LAT)

    trails = json.loads((DATA / "trails.geojson").read_text(encoding="utf-8"))
    poi = json.loads((DATA / "poi.geojson").read_text(encoding="utf-8"))

    # 图幅：按实际长宽比（经度方向乘 cos φ）
    w_m = (EAST - WEST) * m_per_deg_lon
    h_m = (NORTH - SOUTH) * m_per_deg_lat
    fig_w = 7.2  # 英寸，约 A4 版心宽
    map_w = 0.72  # 地图占图宽的比例，右侧留给图例
    map_h = fig_w * map_w * h_m / w_m
    bottom = 0.75  # 下方留给经度注记和资料说明（英寸）
    fig_h = map_h + bottom + 0.1
    fig = plt.figure(figsize=(fig_w, fig_h))
    ax = fig.add_axes([0.075, bottom / fig_h, map_w, map_h / fig_h])
    ax.set_xlim(WEST, EAST)
    ax.set_ylim(SOUTH, NORTH)
    ax.set_aspect(1 / math.cos(math.radians(lat0)))

    # 分层设色 + 晕渲
    cmap = LinearSegmentedColormap.from_list(
        "park", ["#e9f2df", "#d4e6c3", "#c9dcae", "#e3d8b0", "#d9c49a", "#c8ad84"]
    )
    zmin, zmax = 140, 320
    ls = LightSource(azdeg=315, altdeg=45)
    rgb = ls.shade(Z, cmap=cmap, vmin=zmin, vmax=zmax, blend_mode="soft",
                   vert_exag=2.0, dx=STEP_M, dy=STEP_M)
    ax.imshow(rgb, extent=(WEST, EAST, SOUTH, NORTH), origin="upper", interpolation="bilinear", zorder=0)

    # 等高线：首曲线 10 m，计曲线 50 m 并注记
    levels = np.arange(math.floor(Z.min() / CONTOUR) * CONTOUR, Z.max() + CONTOUR, CONTOUR)
    minor = [v for v in levels if v % INDEX_CONTOUR]
    major = [v for v in levels if v % INDEX_CONTOUR == 0]
    ax.contour(LON, LAT, Z, levels=minor, colors="#9c7a54", linewidths=0.35, alpha=0.8, zorder=1)
    cs = ax.contour(LON, LAT, Z, levels=major, colors="#7a5a38", linewidths=0.8, zorder=1)
    ax.clabel(cs, fmt="%d", fontsize=6.5, inline=True, inline_spacing=2, colors="#6b4e2e")

    # 步道：先画白色衬底，再按类型画线
    halo = [patheffects.withStroke(linewidth=2.5, foreground="white")]
    for f in trails["features"]:
        kind = f["properties"].get("kind", "步道")
        color, lw, ls_, _ = KIND_STYLE.get(kind, KIND_STYLE["步道"])
        xs, ys = zip(*f["geometry"]["coordinates"])
        ax.plot(xs, ys, color="white", lw=lw + 2.2, solid_capstyle="round", zorder=3)
        ax.plot(xs, ys, color=color, lw=lw, ls=ls_, solid_capstyle="round", zorder=4)
        if kind == "台阶":
            # 台阶符号：沿线画短横线（示意踏步，间距不代表实际级数）
            (x0, y0), (x1, y1) = f["geometry"]["coordinates"][0], f["geometry"]["coordinates"][-1]
            dxm, dym = (x1 - x0) * m_per_deg_lon, (y1 - y0) * m_per_deg_lat
            L = math.hypot(dxm, dym)
            nx, ny = -dym / L * 6 / m_per_deg_lon, dxm / L * 6 / m_per_deg_lat  # 法向 6 m
            for t in np.linspace(0.04, 0.96, 22):
                cx, cy = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t
                ax.plot([cx - nx, cx + nx], [cy - ny, cy + ny], color=color, lw=0.9, zorder=4)

    # 步道段名称：标在线的中部，沿线方向
    for f in trails["features"]:
        p = f["properties"]
        if p.get("kind") in ("广场",):
            continue
        if sum(math.hypot((b[0] - a[0]) * m_per_deg_lon, (b[1] - a[1]) * m_per_deg_lat)
               for a, b in zip(f["geometry"]["coordinates"], f["geometry"]["coordinates"][1:])) < 130:
            continue  # 太短的段不注记，避免与景点名称重叠
        c = np.array(f["geometry"]["coordinates"])
        seg = np.hypot(np.diff(c[:, 0]) * m_per_deg_lon, np.diff(c[:, 1]) * m_per_deg_lat)
        cum = np.concatenate([[0], np.cumsum(seg)])
        k = max(np.searchsorted(cum, cum[-1] / 2) - 1, 0)
        ang = math.degrees(math.atan2((c[k + 1, 1] - c[k, 1]) * m_per_deg_lat, (c[k + 1, 0] - c[k, 0]) * m_per_deg_lon))
        if ang > 90:
            ang -= 180
        if ang < -90:
            ang += 180
        t = (cum[-1] / 2 - cum[k]) / max(seg[k], 1e-9)
        mx, my = c[k] + (c[k + 1] - c[k]) * t
        ax.text(mx, my, p["name"], rotation=ang, rotation_mode="anchor", ha="center", va="bottom",
                fontsize=7, color="#343a40", zorder=6, path_effects=halo,
                transform_rotates_text=True)

    # 景点
    offsets = {"entrance": (6, -12), "stairs": (-6, 8), "museum": (0, -14), "summit": (6, 8)}
    for f in poi["features"]:
        p = f["properties"]
        marker, color = POI_STYLE.get(p["type"], ("o", "#1971c2"))
        x, y = f["geometry"]["coordinates"]
        if p["id"] == "stairs":
            continue  # 天梯已由线符号表示
        ax.plot(x, y, marker=marker, ms=9, mfc=color, mec="white", mew=1.4, zorder=7)
        dx, dy = offsets.get(p["id"], (6, 6))
        ax.annotate(p["name"], (x, y), xytext=(dx, dy), textcoords="offset points",
                    ha="left" if dx > 0 else ("right" if dx < 0 else "center"), va="center",
                    fontsize=8.5, fontweight="bold", color="#212529", zorder=8, path_effects=halo)

    # 高程点：图幅内 DSM 最高点
    iy, ix = np.unravel_index(np.argmax(Z), Z.shape)
    ax.plot(LON[iy, ix], LAT[iy, ix], marker="^", ms=5, color="#212529", zorder=7)
    ax.annotate(f"{Z[iy, ix]:.1f}", (LON[iy, ix], LAT[iy, ix]), xytext=(4, -9), textcoords="offset points",
                fontsize=7, color="#212529", path_effects=halo, zorder=8)

    # 经纬网注记
    xt = np.arange(math.ceil(WEST * 500) / 500, EAST, 0.002)
    yt = np.arange(math.ceil(SOUTH * 500) / 500, NORTH, 0.002)
    ax.set_xticks(xt)
    ax.set_yticks(yt)
    ax.set_xticklabels([f"{v:.3f}°E" for v in xt], fontsize=6.5)
    ax.set_yticklabels([f"{v:.3f}°N" for v in yt], fontsize=6.5, rotation=90, va="center")
    ax.tick_params(direction="in", length=3, top=True, right=True)
    ax.grid(color="white", lw=0.4, alpha=0.6, zorder=2)
    for s in ax.spines.values():
        s.set_linewidth(1.0)

    # 指北针
    ax.annotate("", xy=(0.955, 0.955), xytext=(0.955, 0.875), xycoords="axes fraction",
                arrowprops=dict(arrowstyle="-|>,head_width=0.45,head_length=0.9", lw=1.4, color="#212529"), zorder=9)
    ax.text(0.955, 0.965, "N", transform=ax.transAxes, ha="center", va="bottom", fontsize=10,
            fontweight="bold", path_effects=halo, zorder=9)

    # 比例尺：0–100–200 m，按图幅中心纬度换算
    sb_len = 200
    x0 = WEST + (EAST - WEST) * 0.04
    y0 = SOUTH + (NORTH - SOUTH) * 0.045
    d = sb_len / m_per_deg_lon
    hgt = (NORTH - SOUTH) * 0.012
    for k in range(4):
        ax.add_patch(plt.Rectangle((x0 + d / 4 * k, y0), d / 4, hgt, fc="#212529" if k % 2 == 0 else "white",
                                   ec="#212529", lw=0.8, zorder=9))
    for v in (0, 100, 200):
        ax.text(x0 + d * v / sb_len, y0 + hgt * 1.6, str(v), ha="center", va="bottom", fontsize=7,
                path_effects=halo, zorder=9)
    ax.text(x0 + d * 1.06, y0 + hgt / 2, "米", va="center", fontsize=7, path_effects=halo, zorder=9)

    # 图例（放在图幅右侧）
    handles = []
    for kind in ("台阶", "车道", "步道", "广场", "街道"):
        color, lw, ls_, label = KIND_STYLE[kind]
        handles.append(Line2D([], [], color=color, lw=lw, ls=ls_, label=label))
    for t, (marker, color) in POI_STYLE.items():
        if t == "步道":
            continue
        handles.append(Line2D([], [], ls="", marker=marker, ms=8, mfc=color, mec="white", label=t))
    handles.append(Line2D([], [], ls="", marker="^", ms=5, color="#212529", label="高程点/m"))
    handles.append(Line2D([], [], color="#9c7a54", lw=0.5, label=f"等高线（{CONTOUR} m）"))
    handles.append(Line2D([], [], color="#7a5a38", lw=0.9, label=f"计曲线（{INDEX_CONTOUR} m）"))
    leg = fig.legend(handles=handles, loc="upper left", bbox_to_anchor=(0.075 + map_w + 0.015, (bottom + map_h) / fig_h),
                     fontsize=7, frameon=False, title="图例", title_fontsize=8, handlelength=2.4, labelspacing=0.8)
    leg._legend_box.align = "left"

    # 资料说明
    note = ("坐标系：WGS84    高程：近似海拔（EGM2008）\n"
            "地形：Copernicus GLO-30 DSM（含植被、建筑高度）\n"
            "步道、景点：据卫星影像描绘，经天地图影像核对，待实地 GNSS 校正")
    fig.text(0.075, 0.06 / fig_h, note, fontsize=6.5, color="#495057", va="bottom", linespacing=1.6)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT.with_suffix(".png"), dpi=300)
    fig.savefig(OUT.with_suffix(".svg"))
    print("已生成", OUT.with_suffix(".png"), "和 .svg")


if __name__ == "__main__":
    main()
