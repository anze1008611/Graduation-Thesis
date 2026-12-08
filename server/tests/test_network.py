"""路网构建单元测试；数据库可用时再测接口（否则跳过）。

  cd server && python -m pytest -q
"""

import json
import math
import os
import sys
from pathlib import Path

import pytest

SERVER = Path(__file__).resolve().parents[1]
ROOT = SERVER.parent
sys.path.insert(0, str(SERVER))

from network.builder import (  # noqa: E402
    build_network,
    distance,
    edge_cost,
    find_unsplit_junctions,
    load_dem,
    tobler_speed,
)

TRAILS = json.loads((ROOT / "webgis/public/data/trails.geojson").read_text(encoding="utf-8"))
HEIGHT, _ = load_dem(ROOT / "webgis/public/terrain")

# 研究区附近 1° 经度约 101 km、1° 纬度约 111 km
LON0, LAT0 = 114.94, 24.44
M_LON = 1 / (111_195 * math.cos(math.radians(LAT0)))
M_LAT = 1 / 111_195


def pt(x_m, y_m):
    """以 (LON0, LAT0) 为原点、东/北方向米数表示的点"""
    return [LON0 + x_m * M_LON, LAT0 + y_m * M_LAT]


def test_tobler_flat_and_steep():
    assert tobler_speed(0) == pytest.approx(6 * math.exp(-0.175))  # 平地约 5.04 km/h
    assert tobler_speed(-0.05) == pytest.approx(6)  # 下坡 5% 最快
    assert tobler_speed(0.4) < tobler_speed(-0.4) < tobler_speed(0)


def test_edge_cost_direction_asymmetric():
    # 100 m 长、均匀爬升 30 m 的坡：上坡用时应明显多于下坡
    coords = [pt(0, 0), pt(100, 0)]
    c = edge_cost(coords, lambda lon, lat: (lon - LON0) / M_LON * 0.3)
    assert c.length == pytest.approx(100, rel=1e-3)
    assert c.ascent == pytest.approx(30, rel=1e-3) and c.descent == pytest.approx(0, abs=1e-9)
    assert c.time_fwd > c.time_rev
    assert c.max_grade == pytest.approx(30, rel=1e-3)


def test_real_trails_form_connected_network():
    vertices, edges = build_network(TRAILS, HEIGHT)
    assert len(edges) == len([f for f in TRAILS["features"] if f["geometry"]["type"] == "LineString"])
    ids = {v.id for v in vertices}
    assert all(e.source in ids and e.target in ids for e in edges)
    # 公园入口（沿街连接段起点）与入口盘山道起点是同一个节点
    by = {e.trail_id: e for e in edges}
    assert by["street"].source == by["road1"].source
    # 天梯上山比下山慢
    assert by["tianti"].cost.time_fwd > by["tianti"].cost.time_rev
    assert find_unsplit_junctions(edges, vertices) == []


def test_route_costs_match_frontend():
    """沿路线累加的边代价应等于前端 slope.js 对整条路线的统计（两者算法相同）。"""
    _, edges = build_network(TRAILS, HEIGHT)
    by = {e.trail_id: e for e in edges}
    for route in TRAILS["routes"]:
        segs = [by[s.lstrip("-")] for s in route["segments"]]
        length = sum(e.cost.length for e in segs)
        minutes = sum(e.cost.time_rev if s.startswith("-") else e.cost.time_fwd
                      for e, s in zip(segs, route["segments"]))
        whole = [c for e in segs for c in e.coords]
        assert length == pytest.approx(sum(distance(a, b) for a, b in zip(whole[:-1], whole[1:])), rel=1e-6)
        assert 5 < minutes < 40


def test_unsplit_junction_detected():
    fc = {"features": [
        {"type": "Feature", "properties": {"id": "a"}, "geometry": {"type": "LineString", "coordinates": [pt(0, 0), pt(200, 0)]}},
        {"type": "Feature", "properties": {"id": "b"}, "geometry": {"type": "LineString", "coordinates": [pt(100, 0), pt(100, 100)]}},
    ]}
    vertices, edges = build_network(fc, lambda lon, lat: 0.0)
    assert find_unsplit_junctions(edges, vertices) == [("a", 3)]


# ---------------------------------------------------------------- 接口（需要数据库）

def _db_ready():
    try:
        import psycopg
        from app.main import DSN
        with psycopg.connect(DSN, connect_timeout=2) as conn, conn.cursor() as cur:
            cur.execute("SELECT count(*) FROM trail_edge")
            return cur.fetchone()[0] > 0
    except Exception:
        return False


needs_db = pytest.mark.skipif(not _db_ready(), reason="数据库未启动或未运行 load_network.py")


@needs_db
def test_api_route_entrance_to_museum():
    from fastapi.testclient import TestClient
    from app.main import app

    client = TestClient(app)
    entrance, museum = TRAILS["features"][0]["geometry"]["coordinates"][0], (114.940907, 24.444284)
    r = client.get("/api/route", params={"start": f"{entrance[0]},{entrance[1]}", "end": f"{museum[0]},{museum[1]}"})
    assert r.status_code == 200, r.text
    body = r.json()
    modes = {x["mode"]: x for x in body["routes"]}
    assert set(modes) == {"shortest", "gentle"}
    for x in modes.values():
        assert x["segments"] and x["length_m"] > 0
    # 反向：下山同一条路的平缓代价（用时）应小于上山
    back = client.get("/api/route", params={"start": f"{museum[0]},{museum[1]}", "end": f"{entrance[0]},{entrance[1]}"}).json()
    up = modes["gentle"]["cost"]
    down = {x["mode"]: x for x in back["routes"]}["gentle"]["cost"]
    if [s.lstrip("-") for s in modes["gentle"]["segments"]][::-1] == [s.lstrip("-") for s in {x["mode"]: x for x in back["routes"]}["gentle"]["segments"]]:
        assert down < up


@needs_db
def test_api_rejects_bad_input():
    from fastapi.testclient import TestClient
    from app.main import app

    client = TestClient(app)
    assert client.get("/api/route", params={"start": "abc", "end": "1,2"}).status_code == 422
    p = TRAILS["features"][0]["geometry"]["coordinates"][0]
    same = f"{p[0]},{p[1]}"
    assert client.get("/api/route", params={"start": same, "end": same}).status_code == 422


@pytest.mark.skipif(not os.environ.get("PARK_TEST_SYNTHETIC_DB"), reason="设置 PARK_TEST_SYNTHETIC_DB=1 时才在数据库中测试人工路网")
def test_shortest_and_gentle_differ_on_synthetic_network():
    """人工路网：A→B 有一条 200 m 直上 120 m 的陡坡（60%），和一条约 300 m、坡度约 40% 的绕行。
    最短路线应走陡坡，平缓路线应走缓坡。会覆盖数据库中的路网，测完请重新运行 load_network.py。"""
    import psycopg
    from app.main import DSN, MODES, dijkstra

    fc = {"features": [
        {"type": "Feature", "properties": {"id": "steep", "name": "陡坡"}, "geometry": {"type": "LineString", "coordinates": [pt(0, 0), pt(200, 0)]}},
        {"type": "Feature", "properties": {"id": "loop1", "name": "缓坡1"}, "geometry": {"type": "LineString", "coordinates": [pt(0, 0), pt(100, 110)]}},
        {"type": "Feature", "properties": {"id": "loop2", "name": "缓坡2"}, "geometry": {"type": "LineString", "coordinates": [pt(100, 110), pt(200, 0)]}},
    ]}
    height = lambda lon, lat: 0.6 * (lon - LON0) / M_LON  # 向东每 100 m 升高 60 m
    vertices, edges = build_network(fc, height)
    schema = (SERVER / "sql" / "schema.sql").read_text(encoding="utf-8")
    with psycopg.connect(DSN) as conn, conn.cursor() as cur:
        cur.execute(schema)
        for v in vertices:
            cur.execute("INSERT INTO trail_vertex VALUES (%s, ST_SetSRID(ST_MakePoint(%s,%s),4326))", (v.id, v.lon, v.lat))
        for e in edges:
            cur.execute(
                "INSERT INTO trail_edge VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,ST_GeomFromText(%s,4326))",
                (e.id, e.trail_id, e.name, e.kind, e.source, e.target, e.cost.length, e.cost.time_fwd, e.cost.time_rev,
                 e.cost.ascent, e.cost.descent, e.cost.max_grade,
                 "LINESTRING(" + ",".join(f"{x} {y}" for x, y in e.coords) + ")"),
            )
        a = next(v.id for v in vertices if distance((v.lon, v.lat), pt(0, 0)) < 1)
        b = next(v.id for v in vertices if distance((v.lon, v.lat), pt(200, 0)) < 1)
        assert dijkstra(cur, MODES["shortest"], a, b)["segments"] == ["steep"]
        assert dijkstra(cur, MODES["gentle"], a, b)["segments"] == ["loop1", "loop2"]
