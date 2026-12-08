# server — 阳明公园 WebGIS 后端

PostgreSQL + PostGIS + pgRouting 存储步道路网，FastAPI 提供接口。目前实现了**顾及坡度的路径规划**：
在地图上选起点、终点，返回“最短路线”和“平缓路线”两条推荐，前端在二维、三维中同时显示，并给出高程剖面和坡度对比。

GeoServer 图层发布、数据管理等后续也放在这里。

## 运行

需要 Python 3.10 以上，以及一个带 PostGIS 和 pgRouting 的 PostgreSQL 数据库。

### 1. 启动数据库（二选一）

**方式一：Docker（推荐）。** 安装 Docker Desktop 后，在 `server/` 目录下：

```bash
docker compose up -d
```

会启动 PostgreSQL 16 + PostGIS 3.5 + pgRouting 3.7，用户名、密码、库名都是 `park`，端口 5432。

**方式二：安装包。** 在 Windows 上用 PostgreSQL 官方安装包装好 PostgreSQL 16 后，在 Stack Builder 里勾选
“Spatial Extensions → PostGIS”（PostGIS 安装包自带 pgRouting）。然后用 pgAdmin 或 psql 建用户和库：

```sql
CREATE ROLE park LOGIN PASSWORD 'park';
CREATE DATABASE park OWNER park;
-- 连到 park 库后，用超级用户执行：
CREATE EXTENSION postgis;
CREATE EXTENSION pgrouting;
```

用户名、密码、端口不同时，设置环境变量 `PARK_DB_DSN`（Windows：`set PARK_DB_DSN=postgresql://用户:密码@localhost:5432/park`）。

### 2. 安装依赖、导入路网、启动接口

```bash
cd server
python -m venv .venv
.venv\Scripts\activate            # Windows；Linux/macOS 用 source .venv/bin/activate
pip install -r requirements.txt

python scripts/load_network.py    # 读 trails.geojson 和 DEM，建路网写入数据库
uvicorn app.main:app --reload --port 8000
```

### 3. 启动前端

另开一个终端，`cd webgis && npm run dev`。开发服务器会把 `/api` 代理到 `http://127.0.0.1:8000`。
打开顶栏“路径分析”，在面板里点“选起点”“选终点”，再在二维地图上单击即可。

后端没启动时，前端照常显示 `trails.geojson` 里两条典型路线的对比，只是不能规划路线。

### 测试

```bash
python -m pytest -q    # 路网构建的单元测试；数据库可用时还会测接口
```

`PARK_TEST_SYNTHETIC_DB=1 python -m pytest -q -k synthetic` 会在数据库里装一张人工路网，
验证坡度差异足够大时“最短”和“平缓”会选不同的路。它会覆盖数据库中的路网，测完要重新运行 `load_network.py`。

## 接口

| 接口 | 说明 |
|---|---|
| `GET /api/health` | 数据库、PostGIS、pgRouting 版本和边数 |
| `GET /api/network` | 路网的边（GeoJSON），带两个方向的长度、用时、爬升、最大坡度 |
| `GET /api/route?start=经度,纬度&end=经度,纬度` | 最短路线与平缓路线 |

`/api/route` 的返回示例（从公园入口到阳明博物馆）：

```json
{
  "start": { "vertex": 1, "lon": 114.936509, "lat": 24.442021, "snap_m": 5.5 },
  "end":   { "vertex": 4, "lon": 114.940902, "lat": 24.444301, "snap_m": 2.0 },
  "same": true,
  "routes": [
    { "id": "plan-shortest", "mode": "shortest", "name": "最短路线", "segments": ["road1", "road2", "path3", "road4", "plaza_s"],
      "cost": 792.75, "cost_unit": "m", "length_m": 792.8, "geometry": { "type": "LineString", "coordinates": [] } },
    { "id": "plan-gentle", "mode": "gentle", "name": "平缓路线", "segments": ["road1", "road2", "path3", "road4", "plaza_s"],
      "cost": 14.27, "cost_unit": "min", "length_m": 792.8, "geometry": { "type": "LineString", "coordinates": [] } }
  ]
}
```

`segments` 是途经的步道段 id，写 `-id` 表示逆着该段坐标方向走（即下山）。前端据此复用已有的路线显示、剖面图和坡度统计。

## 原理（论文可用）

### 路网构建（`network/builder.py`、`scripts/load_network.py`）

1. **节点与边。** `webgis/public/data/trails.geojson` 中每段步道是一条边，坐标顺序为“正向”（上山方向）；
   两个端点是节点，端点相距 1 m 以内视为同一路口。步道只在端点处相连，若某个端点落在另一段步道中间，
   脚本会给出警告，需要把那段步道在该处打断（这是 pgRouting 对路网拓扑的要求）。
2. **高程剖面。** 与前端 `slope.js` 相同：沿边每 5 m 加密采样，在 DEM 格网上双线性插值得到椭球高，减去研究区平均大地水准面差距得到近似海拔。
3. **双向代价。** 每条边存两组代价：

   | 模式 | cost（正向，source→target） | reverse_cost（反向，target→source） |
   |---|---|---|
   | 最短路线 | 水平长度 L | 水平长度 L |
   | 平缓路线 | 正向步行用时 T⁺ | 反向步行用时 T⁻ |

   步行用时按 Tobler 徒步函数 v = 6·e^(−3.5·|S + 0.05|) km/h（S 为坡度，上坡为正）对每个 5 m 小段计算再累加。
   同一段台阶上山时 S 为正、下山时 S 为负，所以 T⁺ ≠ T⁻，例如天梯上山约 10.7 分钟、下山约 7.6 分钟。
   坡度越陡速度越慢（坡度 40% 时约 1.2 km/h，平地约 5 km/h），用时代价自然会避开陡坡，因此作为“平缓路线”的代价。
4. **入库。** 节点写入 `trail_vertex`，边写入 `trail_edge`（`sql/schema.sql`），并用 `pgr_connectedComponents` 检查路网是否连通。

### 路径求解（`app/main.py`）

1. 起点、终点分别吸附到最近的路网节点（PostGIS 的 `<->` 最近邻排序，距离用 geography 计算，单位米）。
2. 对两种模式分别调用 `pgr_dijkstra(边表 SQL, 起点, 终点, directed => true)`，边表 SQL 中把对应的列作为 `cost`、`reverse_cost`。
   有向图中沿边从 source 走到 target 用 `cost`，反方向用 `reverse_cost`，于是上山、下山的代价不同。
3. 按 Dijkstra 返回的节点顺序判断每条边的行进方向（从 source 出发为正向），拼出 `segments` 和整条路线的几何。

### 当前结果与局限

- 现有 8 段步道只构成“公园入口—博物馆”之间的一个环，两种模式在多数起终点上选出的是同一条路
  （从入口出发，缓坡步道 793 m、约 14 分钟，天梯路线 920 m、约 20 分钟，缓坡步道既短又省时）。
  寒假采集全园步道 GNSS 轨迹、补齐路网后，两种模式的差别才会充分体现；人工路网的测试已验证两种模式会选出不同的路。
- 起终点只吸附到路口，不能从一段步道的中间出发。路网补齐后路口变密，影响会变小；以后可以改用 pgRouting 的 `pgr_withPoints` 支持任意点。
- Tobler 公式针对山地步道，用在台阶上只是近似；台阶的真实通行时间以实地计时为准。
