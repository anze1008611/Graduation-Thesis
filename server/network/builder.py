"""步道线 → 路网（节点、边、双向通行代价）。纯函数，不依赖数据库，便于单元测试。

与前端 webgis/src/analysis/slope.js、webgis/src/terrain/demGrid.js 使用同一套算法：
5 m 加密采样、DEM 双线性插值、Tobler 徒步函数，保证后端求出的路线代价与前端剖面统计一致。

路网的约定：
- 每段步道（trails.geojson 中的一个 LineString）是一条边，线的两个端点是节点；
- 端点相距不超过 snap_tol 米视为同一节点（路口）；
- 步道只能在端点处相连。若某端点落在另一段步道的中间，说明那里是路口但没有打断，
  find_unsplit_junctions() 会把它找出来，需在 trails.geojson 中把那段步道在该处断开。
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Iterable

import numpy as np

R = 6371008.8  # 地球平均半径（米），与 slope.js 一致
FADE_DEG = 0.02  # 与 demGrid.js 一致：格网外 0.02° 内高程线性衰减到 0
STEP = 5.0  # 加密采样步长（米）

HeightFn = Callable[[float, float], float]


# ---------------------------------------------------------------- DEM


def load_dem(terrain_dir: Path) -> tuple[HeightFn, dict]:
    """读取 webgis/public/terrain/ 下的 dem.json + dem.bin，返回 (近似海拔查询函数, 元数据)。

    查询结果 = 椭球高 − 研究区平均大地水准面差距 N，与前端属性面板、剖面图的口径相同。
    """
    meta = json.loads((terrain_dir / "dem.json").read_text(encoding="utf-8"))
    raw = np.fromfile(terrain_dir / "dem.bin", dtype="<u2")
    cols, rows = meta["cols"], meta["rows"]
    if raw.size != cols * rows:
        raise ValueError(f"DEM 尺寸不符：{raw.size} ≠ {cols}×{rows}")
    grid = raw.reshape(rows, cols).astype(np.float64) / 10 - meta["offset"]
    west, east, south, north = meta["west"], meta["east"], meta["south"], meta["north"]
    dx, dy = (east - west) / cols, (north - south) / rows
    n_mean = meta.get("geoid_N_m", {}).get("mean", 0.0)

    def inner(lon: float, lat: float) -> float:
        x = min(max((lon - west) / dx - 0.5, 0), cols - 1)
        y = min(max((north - lat) / dy - 0.5, 0), rows - 1)
        j0, i0 = math.floor(x), math.floor(y)
        j1, i1 = min(j0 + 1, cols - 1), min(i0 + 1, rows - 1)
        fx, fy = x - j0, y - i0
        top = grid[i0, j0] * (1 - fx) + grid[i0, j1] * fx
        bottom = grid[i1, j0] * (1 - fx) + grid[i1, j1] * fx
        return float(top * (1 - fy) + bottom * fy)

    def ellipsoidal(lon: float, lat: float) -> float:
        ox = max(west - lon, 0, lon - east)
        oy = max(south - lat, 0, lat - north)
        d = max(ox, oy)
        if d >= FADE_DEG:
            return 0.0
        h = inner(lon, lat)
        return h if d == 0 else h * (1 - d / FADE_DEG)

    return (lambda lon, lat: ellipsoidal(lon, lat) - n_mean), meta


# ---------------------------------------------------------------- 几何与坡度


def distance(a: tuple[float, float], b: tuple[float, float]) -> float:
    """两点间地面距离（米），等距圆柱近似，与 slope.js 相同。"""
    phi = math.radians((a[1] + b[1]) / 2)
    dx = math.radians(b[0] - a[0]) * math.cos(phi)
    dy = math.radians(b[1] - a[1])
    return R * math.hypot(dx, dy)


def densify(coords: list, step: float = STEP) -> list[tuple[float, float, float]]:
    """沿折线按步长加密，保留原始折点。返回 [(lon, lat, 累计距离)]。"""
    out = []
    d0 = 0.0
    for a, b in zip(coords[:-1], coords[1:]):
        length = distance(a, b)
        n = max(1, math.ceil(length / step))
        for k in range(n):
            t = k / n
            out.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, d0 + length * t))
        d0 += length
    if coords:
        out.append((coords[-1][0], coords[-1][1], d0))
    return out


def tobler_speed(slope: float) -> float:
    """Tobler 徒步函数（km/h），slope 为坡度（高差/水平距离，上坡为正）。"""
    return 6 * math.exp(-3.5 * abs(slope + 0.05))


@dataclass
class EdgeCost:
    length: float  # 水平长度（米），两个方向相同
    time_fwd: float  # 沿线方向（坐标顺序）步行用时（分钟）
    time_rev: float  # 逆线方向步行用时（分钟）
    ascent: float  # 沿线方向累计爬升（米）；逆向时的爬升即为 descent
    descent: float
    max_grade: float  # 30 m 窗口最大坡度（%，绝对值）


def edge_cost(coords: list, height_at: HeightFn, step: float = STEP, window: float = 30.0) -> EdgeCost:
    """一段步道两个方向的代价。用时按 5 m 小段逐段套用 Tobler 公式再累加，与 slope.js 一致。"""
    prof = [(lon, lat, d, height_at(lon, lat)) for lon, lat, d in densify(coords, step)]
    t_fwd = t_rev = ascent = descent = 0.0
    for (_, _, d0, h0), (_, _, d1, h1) in zip(prof[:-1], prof[1:]):
        dd, dh = d1 - d0, h1 - h0
        if dh > 0:
            ascent += dh
        else:
            descent -= dh
        if dd > 0:
            t_fwd += dd / 1000 / tobler_speed(dh / dd) * 60
            t_rev += dd / 1000 / tobler_speed(-dh / dd) * 60
    max_grade = 0.0
    j = 0
    n = len(prof)
    length = prof[-1][2] - prof[0][2]
    for i in range(n):
        while j < n and prof[j][2] - prof[i][2] < window:
            j += 1
        if j >= n:
            if i == 0 and length > 0:
                max_grade = abs(prof[-1][3] - prof[0][3]) / length * 100
            break
        max_grade = max(max_grade, abs((prof[j][3] - prof[i][3]) / (prof[j][2] - prof[i][2])) * 100)
    return EdgeCost(length, t_fwd, t_rev, ascent, descent, max_grade)


# ---------------------------------------------------------------- 拓扑


@dataclass
class Vertex:
    id: int
    lon: float
    lat: float


@dataclass
class Edge:
    id: int
    trail_id: str
    name: str
    kind: str
    source: int
    target: int
    coords: list
    cost: EdgeCost = field(repr=False)


def build_network(trails: dict, height_at: HeightFn, snap_tol: float = 1.0) -> tuple[list[Vertex], list[Edge]]:
    """把 trails.geojson 转成节点和边。端点在 snap_tol 米内合并为同一节点。"""
    vertices: list[Vertex] = []

    def vertex_of(pt) -> int:
        for v in vertices:
            if distance((v.lon, v.lat), pt) <= snap_tol:
                return v.id
        vertices.append(Vertex(len(vertices) + 1, pt[0], pt[1]))
        return vertices[-1].id

    edges: list[Edge] = []
    for f in trails["features"]:
        if f["geometry"]["type"] != "LineString":
            continue
        p = f["properties"]
        coords = f["geometry"]["coordinates"]
        source, target = vertex_of(coords[0]), vertex_of(coords[-1])
        if source == target:
            raise ValueError(f"步道 {p['id']} 首尾吸附到同一节点（闭合环），请把它拆成两段")
        edges.append(
            Edge(len(edges) + 1, p["id"], p.get("name", p["id"]), p.get("kind", ""), source, target, coords,
                 edge_cost(coords, height_at))
        )
    return vertices, edges


def _point_segment_distance(p, a, b) -> float:
    """点到线段的地面距离（米），在局部平面上近似。"""
    phi = math.radians(p[1])
    kx, ky = R * math.cos(phi) * math.pi / 180, R * math.pi / 180
    px, py = (p[0] - a[0]) * kx, (p[1] - a[1]) * ky
    bx, by = (b[0] - a[0]) * kx, (b[1] - a[1]) * ky
    seg2 = bx * bx + by * by
    t = 0.0 if seg2 == 0 else max(0.0, min(1.0, (px * bx + py * by) / seg2))
    return math.hypot(px - t * bx, py - t * by)


def find_unsplit_junctions(edges: Iterable[Edge], vertices: list[Vertex], tol: float = 2.0) -> list[tuple[str, int]]:
    """找出“落在另一段步道中间”的节点：返回 [(步道 id, 节点 id)]，这些步道需要在该节点处打断。"""
    problems = []
    for e in edges:
        for v in vertices:
            if v.id in (e.source, e.target):
                continue
            pt = (v.lon, v.lat)
            if any(_point_segment_distance(pt, a, b) <= tol for a, b in zip(e.coords[:-1], e.coords[1:])):
                problems.append((e.trail_id, v.id))
    return problems
