-- 阳明公园步道路网（pgRouting）
-- 由 server/scripts/load_network.py 执行并写入数据，可重复运行。

CREATE EXTENSION IF NOT EXISTS postgis;
CREATE EXTENSION IF NOT EXISTS pgrouting;

DROP TABLE IF EXISTS trail_edge;
DROP TABLE IF EXISTS trail_vertex;

-- 节点：步道端点（路口、出入口、终点）
CREATE TABLE trail_vertex (
    id   integer PRIMARY KEY,
    geom geometry(Point, 4326) NOT NULL
);

-- 边：一段步道。坐标顺序即“正向”，pgRouting 用 cost 表示 source→target、reverse_cost 表示 target→source
CREATE TABLE trail_edge (
    id            integer PRIMARY KEY,
    trail_id      text    NOT NULL UNIQUE,   -- 对应 trails.geojson 的 properties.id，前端据此显示
    name          text    NOT NULL,
    kind          text,                      -- 台阶 / 车道 / 步道 / 广场 / 街道
    source        integer NOT NULL REFERENCES trail_vertex(id),
    target        integer NOT NULL REFERENCES trail_vertex(id),
    length_m      double precision NOT NULL, -- 水平长度：“最短路线”的代价（两个方向相同）
    time_fwd_min  double precision NOT NULL, -- 正向 Tobler 用时：“平缓路线”的 cost
    time_rev_min  double precision NOT NULL, -- 反向 Tobler 用时：“平缓路线”的 reverse_cost
    ascent_m      double precision NOT NULL, -- 正向累计爬升
    descent_m     double precision NOT NULL, -- 正向累计下降
    max_grade_pct double precision NOT NULL, -- 30 m 窗口最大坡度（%）
    geom          geometry(LineString, 4326) NOT NULL
);

CREATE INDEX trail_vertex_geom_idx ON trail_vertex USING gist (geom);
CREATE INDEX trail_edge_geom_idx ON trail_edge USING gist (geom);
