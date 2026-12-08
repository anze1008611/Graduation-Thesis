"""把步道线构建成路网并写入 PostGIS（pgRouting 用）。

  python scripts/load_network.py                 # 默认连接 postgresql://park:park@localhost:5432/park
  python scripts/load_network.py --dry-run       # 只构建并打印，不连数据库
  set PARK_DB_DSN=postgresql://用户:密码@主机:端口/库名   （Windows；Linux/macOS 用 export）

数据来源：webgis/public/data/trails.geojson（步道线）、webgis/public/terrain/（DEM 格网）。
步道线修改或实地 GNSS 轨迹替换后，重新运行本脚本即可。
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

SERVER = Path(__file__).resolve().parents[1]
ROOT = SERVER.parent
sys.path.insert(0, str(SERVER))

from network.builder import build_network, find_unsplit_junctions, load_dem  # noqa: E402

TRAILS = ROOT / "webgis" / "public" / "data" / "trails.geojson"
TERRAIN = ROOT / "webgis" / "public" / "terrain"
DEFAULT_DSN = "postgresql://park:park@localhost:5432/park"


def wkt_line(coords) -> str:
    return "LINESTRING(" + ", ".join(f"{x} {y}" for x, y in coords) + ")"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dsn", default=os.environ.get("PARK_DB_DSN", DEFAULT_DSN))
    ap.add_argument("--trails", type=Path, default=TRAILS)
    ap.add_argument("--snap", type=float, default=1.0, help="端点合并为同一节点的距离（米），默认 1")
    ap.add_argument("--dry-run", action="store_true", help="只构建并打印，不写数据库")
    args = ap.parse_args()

    trails = json.loads(args.trails.read_text(encoding="utf-8"))
    height_at, _ = load_dem(TERRAIN)
    vertices, edges = build_network(trails, height_at, snap_tol=args.snap)

    print(f"节点 {len(vertices)} 个，边 {len(edges)} 条")
    print(f"{'id':>3} {'步道':<10} {'起→止':>7} {'长度m':>7} {'正向min':>7} {'反向min':>7} {'爬升m':>6} {'下降m':>6} {'最大坡度%':>8}")
    for e in edges:
        c = e.cost
        print(f"{e.id:>3} {e.name:<10} {e.source:>3}→{e.target:<3} {c.length:7.1f} {c.time_fwd:7.2f} {c.time_rev:7.2f} "
              f"{c.ascent:6.1f} {c.descent:6.1f} {c.max_grade:8.1f}")
    problems = find_unsplit_junctions(edges, vertices)
    for trail_id, vid in problems:
        print(f"警告：节点 {vid} 落在步道 {trail_id} 中间，该处是路口却没有打断，请在 trails.geojson 中把 {trail_id} 在此断开")

    if args.dry_run:
        return

    import psycopg

    schema = (SERVER / "sql" / "schema.sql").read_text(encoding="utf-8")
    with psycopg.connect(args.dsn) as conn, conn.cursor() as cur:
        cur.execute(schema)
        cur.executemany(
            "INSERT INTO trail_vertex (id, geom) VALUES (%s, ST_SetSRID(ST_MakePoint(%s, %s), 4326))",
            [(v.id, v.lon, v.lat) for v in vertices],
        )
        cur.executemany(
            """INSERT INTO trail_edge (id, trail_id, name, kind, source, target, length_m, time_fwd_min, time_rev_min,
                                       ascent_m, descent_m, max_grade_pct, geom)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, ST_GeomFromText(%s, 4326))""",
            [
                (e.id, e.trail_id, e.name, e.kind, e.source, e.target, e.cost.length, e.cost.time_fwd,
                 e.cost.time_rev, e.cost.ascent, e.cost.descent, e.cost.max_grade, wkt_line(e.coords))
                for e in edges
            ],
        )
        # 检查路网连通性：pgRouting 的连通分量
        cur.execute("SELECT count(DISTINCT component) FROM pgr_connectedComponents("
                    "'SELECT id, source, target, length_m AS cost, length_m AS reverse_cost FROM trail_edge')")
        n_comp = cur.fetchone()[0]
    print(f"已写入数据库。连通分量 {n_comp} 个" + ("" if n_comp == 1 else "（路网不连通，部分起终点之间无路可走）"))


if __name__ == "__main__":
    main()
