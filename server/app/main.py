"""阳明公园 WebGIS 后端接口（FastAPI）。

  uvicorn app.main:app --reload --port 8000     # 在 server/ 目录下运行

前端开发服务器把 /api 代理到 http://127.0.0.1:8000（见 webgis/vite.config.js）。
"""

from __future__ import annotations

import json
import os

import psycopg
from fastapi import FastAPI, HTTPException, Query

DSN = os.environ.get("PARK_DB_DSN", "postgresql://park:park@localhost:5432/park")

# 两种推荐模式。cost / reverse_cost 是 trail_edge 的列名（白名单，不接受用户输入拼进 SQL）
MODES = {
    "shortest": {"name": "最短路线", "color": "#e03131", "cost": "length_m", "reverse_cost": "length_m", "unit": "m"},
    "gentle": {"name": "平缓路线", "color": "#1971c2", "cost": "time_fwd_min", "reverse_cost": "time_rev_min", "unit": "min"},
}

app = FastAPI(title="阳明公园 WebGIS 接口", version="0.1.0")


def connect():
    try:
        return psycopg.connect(DSN, connect_timeout=5)
    except psycopg.OperationalError as err:
        raise HTTPException(503, f"无法连接数据库：{err}") from err


def parse_point(text: str, label: str) -> tuple[float, float]:
    try:
        lon, lat = (float(v) for v in text.split(","))
    except ValueError as err:
        raise HTTPException(422, f"{label}格式应为“经度,纬度”") from err
    if not (-180 <= lon <= 180 and -90 <= lat <= 90):
        raise HTTPException(422, f"{label}经纬度超出范围")
    return lon, lat


NEAREST_SQL = """
SELECT id, ST_X(geom), ST_Y(geom),
       ST_Distance(geom::geography, ST_SetSRID(ST_MakePoint(%(lon)s, %(lat)s), 4326)::geography)
FROM trail_vertex
ORDER BY geom <-> ST_SetSRID(ST_MakePoint(%(lon)s, %(lat)s), 4326)
LIMIT 1
"""


def nearest_vertex(cur, lon: float, lat: float) -> dict:
    cur.execute(NEAREST_SQL, {"lon": lon, "lat": lat})
    row = cur.fetchone()
    if not row:
        raise HTTPException(503, "路网为空，请先运行 scripts/load_network.py")
    return {"vertex": row[0], "lon": row[1], "lat": row[2], "snap_m": round(row[3], 1)}


def dijkstra(cur, mode: dict, start: int, end: int) -> dict | None:
    """有向 Dijkstra：cost 为 source→target 方向代价，reverse_cost 为 target→source 方向代价。"""
    edges_sql = (f"SELECT id, source, target, {mode['cost']} AS cost, {mode['reverse_cost']} AS reverse_cost "
                 "FROM trail_edge")
    cur.execute(
        """
        SELECT d.seq, d.node, d.edge, d.agg_cost, e.trail_id, e.source, e.length_m, ST_AsGeoJSON(e.geom)
        FROM pgr_dijkstra(%s, %s, %s, directed => true) AS d
        LEFT JOIN trail_edge e ON e.id = d.edge
        ORDER BY d.seq
        """,
        (edges_sql, start, end),
    )
    rows = cur.fetchall()
    if not rows:
        return None
    segments, coords, length = [], [], 0.0
    for _, node, edge, _, trail_id, source, length_m, geom in rows:
        if edge == -1:  # 最后一行是终点，没有边
            continue
        forward = node == source  # 从边的 source 出发即沿坐标顺序行进
        line = json.loads(geom)["coordinates"]
        if not forward:
            line = line[::-1]
        segments.append(trail_id if forward else f"-{trail_id}")
        coords.extend(line if not coords else line[1:])
        length += length_m
    return {
        "segments": segments,
        "cost": round(rows[-1][3], 2),
        "length_m": round(length, 1),
        "geometry": {"type": "LineString", "coordinates": coords},
    }


@app.get("/api/health")
def health():
    with connect() as conn, conn.cursor() as cur:
        cur.execute("SELECT pgr_version(), postgis_lib_version(), (SELECT count(*) FROM trail_edge)")
        pgr, postgis, n = cur.fetchone()
    return {"ok": True, "pgrouting": pgr, "postgis": postgis, "edges": n}


@app.get("/api/network")
def network():
    """路网的边（GeoJSON），带两个方向的代价，便于检查和论文出图。"""
    with connect() as conn, conn.cursor() as cur:
        cur.execute(
            """SELECT id, trail_id, name, kind, source, target, length_m, time_fwd_min, time_rev_min,
                      ascent_m, descent_m, max_grade_pct, ST_AsGeoJSON(geom) FROM trail_edge ORDER BY id"""
        )
        cols = [d.name for d in cur.description][:-1]
        features = [
            {"type": "Feature", "properties": dict(zip(cols, row[:-1])), "geometry": json.loads(row[-1])}
            for row in cur.fetchall()
        ]
    return {"type": "FeatureCollection", "features": features}


@app.get("/api/route")
def route(
    start: str = Query(..., description="起点“经度,纬度”"),
    end: str = Query(..., description="终点“经度,纬度”"),
):
    """最短路线与平缓路线推荐。起终点吸附到最近的路网节点。"""
    s_lon, s_lat = parse_point(start, "起点")
    e_lon, e_lat = parse_point(end, "终点")
    with connect() as conn, conn.cursor() as cur:
        s = nearest_vertex(cur, s_lon, s_lat)
        e = nearest_vertex(cur, e_lon, e_lat)
        if s["vertex"] == e["vertex"]:
            raise HTTPException(422, "起点和终点吸附到了同一个路口，请把两点选得远一些")
        routes = []
        for key, mode in MODES.items():
            r = dijkstra(cur, mode, s["vertex"], e["vertex"])
            if r is None:
                raise HTTPException(404, "起点和终点之间没有连通的步道")
            routes.append({"id": f"plan-{key}", "mode": key, "name": mode["name"], "color": mode["color"],
                           "cost_unit": mode["unit"], **r})
    same = routes[0]["segments"] == routes[1]["segments"]
    return {"start": s, "end": e, "routes": routes, "same": same}
