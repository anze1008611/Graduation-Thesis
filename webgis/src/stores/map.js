import { defineStore } from 'pinia'
import { markRaw } from 'vue'
import { DATA_URL, API_URL } from '../config'
import { getDem } from '../terrain/demStore'
import { analyzeRoute, profile, profileStats } from '../analysis/slope'
import { viewshed, visiblePoints } from '../analysis/viewshed'

const round6 = (v) => Math.round(v * 1e6) / 1e6

function download(obj, filename) {
  const blob = new Blob([JSON.stringify(obj, null, 2) + '\n'], { type: 'application/geo+json' })
  const a = document.createElement('a')
  a.href = URL.createObjectURL(blob)
  a.download = filename
  a.click()
  URL.revokeObjectURL(a.href)
}

export const useMapStore = defineStore('map', {
  state: () => ({
    /** 显示模式：split 分屏 / 2d 仅二维 / 3d 仅三维 */
    mode: 'split',
    /** 当前由哪个视图主导同步（用户最近操作的那个） */
    active: '2d',
    /** 底图：vec 矢量 / img 影像 */
    basemap: 'img',
    /** 景点与设施（GeoJSON FeatureCollection） */
    poi: null,
    /** 当前选中要素 id，二三维共享 */
    selectedId: null,
    /** 最近一次同步后的视图状态，供状态栏显示 */
    viewState: null,
    /** 鼠标在二维地图上的经纬度，用于读取坐标 */
    cursor: null,
    /** 底图瓦片加载失败次数（用于提示网络/代理问题） */
    tileErrors: 0,
    /** 最近一次在二维空白处点击的经纬度（已复制到剪贴板） */
    picked: null,
    /** 是否处于点位编辑模式（可拖动景点） */
    editing: false,
    /** 本地 DEM 是否已加载（加载后属性面板显示高程） */
    demLoaded: false,
    /** 地形垂直夸张倍数 */
    exaggeration: 1,
    /** 步道线（GeoJSON，顶层 routes 字段定义路线由哪些段组成） */
    trails: null,
    /** 当前分析工具：null / routes 路径对比 / viewshed 可视域 / profile 地形剖面 */
    analysis: null,
    /** 可视域：观察点、参数、结果 */
    viewshed: { observer: null, eye: 1.6, radius: 1500, result: null, points: [], busy: false },
    /** 地形剖面：用户在二维地图上画的折线 [[lon, lat], ...] */
    profileLine: null,
    /** 路线按坡度分级着色 */
    slopeColoring: false,
    /** 是否处于步道编辑模式（可拖动折点） */
    trailEditing: false,
    /** 当前选中的步道段 id */
    selectedTrail: null,
    /** 剖面图上鼠标所指的位置 [{ lon, lat, color }]（每条路线一个），二三维显示标记 */
    hoverPoint: null,
    /**
     * 路径规划（后端 pgRouting）：
     * picking 为 'start' / 'end' 时，下一次在二维地图上单击设为起点 / 终点；
     * result 为 /api/route 的返回（起终点吸附到的路口、最短与平缓两条路线）。
     */
    plan: { start: null, end: null, picking: null, loading: false, error: '', result: null }
  }),
  getters: {
    /** 是否显示路径分析（两条路线、剖面图） */
    routesOn: (state) => state.analysis === 'routes',
    /** 地形剖面结果，格式与路线结果一致，便于复用剖面图组件 */
    profileResult(state) {
      const dem = state.demLoaded && getDem()
      if (!dem || !state.profileLine || state.profileLine.length < 2) return null
      const N = dem.meta.geoid_N_m?.mean ?? 0
      const prof = profile(state.profileLine, (lon, lat) => dem.sample(lon, lat) - N, 5).map((p) => ({ ...p, seg: 'line' }))
      const stats = profileStats(prof)
      return { id: 'profile', name: '剖面线', color: '#7048e8', profile: prof, parts: [{ id: 'line', name: '剖面线', stats }], stats }
    },
    selectedFeature(state) {
      return state.poi?.features.find((f) => f.properties.id === state.selectedId) ?? null
    },
    /**
     * 两条路线的坡度分析结果。高程用 DEM 椭球高减大地水准面差距，近似为海拔。
     * 路线的 segments 里写 "-id" 表示该段反向通行。
     */
    /** 当前显示的路线定义：有规划结果时用规划结果，否则用 trails.geojson 里的两条对比路线 */
    activeRoutes(state) {
      return state.plan.result?.routes ?? state.trails?.routes ?? []
    },
    routeResults(state) {
      const dem = state.demLoaded && getDem()
      if (!dem || !state.trails) return []
      const N = dem.meta.geoid_N_m?.mean ?? 0
      const heightAt = (lon, lat) => dem.sample(lon, lat) - N
      const byId = new Map(state.trails.features.map((f) => [f.properties.id, f]))
      return this.activeRoutes.map((route) => {
        const segments = route.segments
          .map((ref) => {
            const reverse = ref.startsWith('-')
            const f = byId.get(reverse ? ref.slice(1) : ref)
            if (!f) return null
            const coords = f.geometry.coordinates
            return { ...f.properties, coords: reverse ? [...coords].reverse() : coords }
          })
          .filter(Boolean)
        return { ...route, ...analyzeRoute(segments, heightAt) }
      })
    }
  },
  actions: {
    /** 切换分析工具（再点一次同一个工具即关闭） */
    toggleAnalysis(name) {
      this.analysis = this.analysis === name ? null : name
      this.hoverPoint = null
    },
    /** 以 (lon, lat) 为观察点计算可视域，并判断各景点是否可见 */
    async runViewshed(lon, lat) {
      const dem = getDem()
      if (!dem) return
      const vs = this.viewshed
      vs.observer = [lon, lat]
      vs.busy = true
      await new Promise((r) => setTimeout(r, 20)) // 先让界面显示“计算中”
      const N = dem.meta.geoid_N_m?.mean ?? 0
      const heightAt = (x, y) => dem.sample(x, y) - N
      const t0 = performance.now()
      const result = viewshed(heightAt, { lon, lat }, { eye: vs.eye, radius: vs.radius })
      result.ms = performance.now() - t0
      vs.result = markRaw(result)
      vs.points = visiblePoints(
        heightAt,
        { lon, lat },
        (this.poi?.features || []).map((f) => ({ id: f.properties.id, name: f.properties.name, lon: f.geometry.coordinates[0], lat: f.geometry.coordinates[1] })),
        { eye: vs.eye }
      ).filter((p) => p.distance > 5)
      vs.busy = false
    },
    clearViewshed() {
      Object.assign(this.viewshed, { observer: null, result: null, points: [] })
    },
    async loadTrails() {
      if (this.trails) return
      const res = await fetch(DATA_URL.trails)
      if (!res.ok) throw new Error(`加载步道数据失败：${res.status}`)
      this.trails = await res.json()
    },
    /** 替换某段步道的折线坐标（编辑后写回） */
    setTrailCoords(id, coords) {
      this.trails = {
        ...this.trails,
        features: this.trails.features.map((f) =>
          f.properties.id === id
            ? { ...f, geometry: { type: 'LineString', coordinates: coords.map(([x, y]) => [round6(x), round6(y)]) } }
            : f
        )
      }
    },
    /** 路径规划：记录起点或终点（由二维地图单击调用） */
    setPlanPoint(lon, lat) {
      const which = this.plan.picking
      if (!which) return
      this.plan = { ...this.plan, [which]: [round6(lon), round6(lat)], picking: which === 'start' && !this.plan.end ? 'end' : null }
      if (this.plan.start && this.plan.end) this.planRoute()
    },
    /** 请求后端 pgRouting 求最短路线和平缓路线 */
    async planRoute() {
      const { start, end } = this.plan
      if (!start || !end) return
      this.plan = { ...this.plan, loading: true, error: '' }
      try {
        const q = new URLSearchParams({ start: start.join(','), end: end.join(',') })
        const res = await fetch(`${API_URL}/route?${q}`)
        const body = await res.json().catch(() => null)
        if (!res.ok) throw new Error(body?.detail || `后端返回 ${res.status}`)
        this.plan = { ...this.plan, loading: false, result: body }
        this.analysis = 'routes'
      } catch (err) {
        const msg = err instanceof TypeError || /JSON|代理|ECONNREFUSED|502|504/.test(err.message)
          ? '连不上后端服务，请先启动 server（见 server/README.md）'
          : err.message
        this.plan = { ...this.plan, loading: false, error: msg, result: null }
      }
    },
    /** 清除规划，恢复 trails.geojson 里的两条对比路线 */
    clearPlan() {
      this.plan = { start: null, end: null, picking: null, loading: false, error: '', result: null }
    },
    exportTrails() {
      download(this.trails, 'trails.geojson')
    },
    async loadPoi() {
      if (this.poi) return
      const res = await fetch(DATA_URL.poi)
      if (!res.ok) throw new Error(`加载景点数据失败：${res.status}`)
      this.poi = await res.json()
    },
    /** 修改某个景点的经纬度（换成新对象，二三维视图都会刷新） */
    movePoi(id, lon, lat) {
      this.poi = {
        ...this.poi,
        features: this.poi.features.map((f) =>
          f.properties.id === id
            ? { ...f, geometry: { type: 'Point', coordinates: [round6(lon), round6(lat)] } }
            : f
        )
      }
    },
    /** 把当前景点导出为 poi.geojson 文件下载 */
    exportPoi() {
      download(this.poi, 'poi.geojson')
    },
    select(id) {
      this.selectedId = id ?? null
    }
  }
})
