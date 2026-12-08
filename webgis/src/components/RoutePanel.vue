<script setup>
// 路径分析面板：两条路线的坡度指标对比、各段明细、高程剖面图
import { computed } from 'vue'
import { useMapStore } from '../stores/map'
import { GRADE_CLASSES, gradeClass } from '../analysis/slope'
import ProfileChart from './ProfileChart.vue'

const store = useMapStore()
const routes = computed(() => store.routeResults.filter((r) => r.stats))

const f0 = (v) => Math.round(v).toLocaleString()
const f1 = (v) => v.toFixed(1)

const rows = [
  { label: '水平长度', fmt: (s) => `${f0(s.length)} m` },
  { label: '沿地表长度', fmt: (s) => `${f0(s.surface)} m` },
  { label: '起点 → 终点高程', fmt: (s) => `${f0(s.hStart)} → ${f0(s.hEnd)} m` },
  { label: '高差', fmt: (s) => `${s.dh >= 0 ? '+' : ''}${f1(s.dh)} m` },
  { label: '累计爬升 / 下降', fmt: (s) => `${f0(s.ascent)} / ${f0(s.descent)} m` },
  { label: '平均坡度', fmt: (s) => `${f1(s.grade)}%（${f1(s.gradeDeg)}°）` },
  { label: '最大坡度（30 m）', fmt: (s) => `${f1(s.maxGrade)}%（${f1(s.maxGradeDeg)}°）` },
  { label: '坡度 ≥18% 路段', fmt: (s) => `${f0(s.steepLength)} m` },
  { label: '估计用时（Tobler）', fmt: (s) => `${f0(s.minutes)} 分钟` }
]

// 路径规划（后端 pgRouting）
const plan = computed(() => store.plan)
function pick(which) {
  store.plan = { ...store.plan, picking: store.plan.picking === which ? null : which }
}
const planHint = computed(() => {
  const p = plan.value
  if (p.picking) return `在二维地图上单击选择${p.picking === 'start' ? '起点' : '终点'}，会吸附到最近的路口`
  if (p.loading) return '正在规划…'
  if (p.error) return p.error
  const r = p.result
  if (!r) return '未选起终点时，下面显示 trails.geojson 中两条典型路线（天梯直上 / 缓坡步道）的对比。'
  const snap = `起点、终点分别吸附到最近的路口（相距 ${f0(r.start.snap_m)} m、${f0(r.end.snap_m)} m）。`
  return r.same
    ? snap + '在当前路网上，最短路线和平缓路线是同一条路。'
    : snap + '最短路线以水平长度为代价，平缓路线以 Tobler 步行用时为代价（上坡、下坡分别计算）。'
})

// 一句话结论：长度差多少、陡坡集中在哪里、用时差多少
const summary = computed(() => {
  const [a, b] = routes.value
  if (!a || !b) return ''
  if (store.plan.result?.same) return ''
  const A = a.stats, B = b.stats
  const diff = Math.abs(A.length - B.length) / Math.max(A.length, B.length)
  const len = diff < 0.1
    ? `两条路线水平长度相近（${f0(A.length)} m / ${f0(B.length)} m），`
    : `${a.name}比${b.name}${A.length < B.length ? '短' : '长'} ${f0(Math.abs(A.length - B.length))} m，`
  return len +
    `但${a.name}的最大坡度 ${f1(A.maxGrade)}%、坡度 ≥18% 的路段 ${f0(A.steepLength)} m，` +
    `${b.name}分别为 ${f1(B.maxGrade)}% 和 ${f0(B.steepLength)} m；` +
    `按 Tobler 徒步函数估计用时 ${f0(A.minutes)} 分钟对 ${f0(B.minutes)} 分钟。`
})
</script>

<template>
  <aside class="routes">
    <header>
      <strong>{{ plan.result ? '路径规划结果' : '顾及坡度的路径分析' }}</strong>
      <label><input v-model="store.slopeColoring" type="checkbox" /> 按坡度着色</label>
      <button title="关闭" @click="store.routesOn = false">×</button>
    </header>
    <section class="plan">
      <span class="tag">路径规划</span>
      <button :class="{ on: plan.picking === 'start' }" @click="pick('start')">{{ plan.start ? '起点 ✓' : '选起点' }}</button>
      <button :class="{ on: plan.picking === 'end' }" @click="pick('end')">{{ plan.end ? '终点 ✓' : '选终点' }}</button>
      <button v-if="plan.start || plan.end || plan.result" @click="store.clearPlan()">清除</button>
      <p :class="['plan-hint', { err: plan.error }]">{{ planHint }}</p>
    </section>
    <div v-if="!routes.length" class="body muted">{{ store.demLoaded ? '没有可分析的路线' : '正在加载 DEM…' }}</div>
    <div v-else class="body">
      <table class="compare">
        <thead>
          <tr>
            <th />
            <th v-for="r in routes" :key="r.id" :style="{ color: r.color }">{{ r.name }}</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="row in rows" :key="row.label">
            <td>{{ row.label }}</td>
            <td v-for="r in routes" :key="r.id">{{ row.fmt(r.stats) }}</td>
          </tr>
        </tbody>
      </table>
      <p class="summary">{{ summary }}</p>

      <ProfileChart :routes="routes" />

      <details>
        <summary>各段明细（点击行在地图上高亮）</summary>
        <table class="segs">
          <thead>
            <tr><th>路段</th><th>类型</th><th>长度</th><th>高差</th><th>平均坡度</th><th>最大坡度</th></tr>
          </thead>
          <tbody v-for="r in routes" :key="r.id">
            <tr class="route-row"><td colspan="6" :style="{ color: r.color }">{{ r.name }}：{{ r.desc || r.parts.map((p) => p.name).join(' → ') }}</td></tr>
            <tr
              v-for="p in r.parts.filter((x) => x.stats)"
              :key="p.id"
              :class="{ on: store.selectedTrail === p.id }"
              @click="store.selectedTrail = store.selectedTrail === p.id ? null : p.id"
            >
              <td><i class="dot" :style="{ background: gradeClass(p.stats.grade).color }" />{{ p.name }}</td>
              <td>{{ p.kind }}</td>
              <td>{{ f0(p.stats.length) }} m</td>
              <td>{{ p.stats.dh >= 0 ? '+' : '' }}{{ f1(p.stats.dh) }} m</td>
              <td>{{ f1(p.stats.grade) }}%</td>
              <td>{{ f1(p.stats.maxGrade) }}%</td>
            </tr>
          </tbody>
        </table>
      </details>

      <div v-if="store.slopeColoring" class="legend">
        <span v-for="c in GRADE_CLASSES" :key="c.label"><i class="dot" :style="{ background: c.color }" />{{ c.label }}</span>
      </div>
      <p class="note">
        高程取自 Copernicus 30 m DSM（含树冠和建筑高度），台阶处的实际坡度以实地测量为准。
        步道线为影像描绘初稿，点顶栏“编辑步道”可拖动折点修改。
      </p>
    </div>
  </aside>
</template>

<style scoped>
.routes {
  position: absolute; left: 12px; bottom: 12px; z-index: 10; width: 440px; max-width: calc(100% - 24px);
  max-height: calc(100% - 24px); display: flex; flex-direction: column;
  background: #fff; border-radius: 6px; box-shadow: 0 2px 12px rgba(0,0,0,.18); font-size: 13px;
}
header { display: flex; align-items: center; gap: 12px; padding: 8px 12px; border-bottom: 1px solid #e9ecef; }
header label { margin-left: auto; font-size: 12px; color: #495057; cursor: pointer; }
header button { border: none; background: none; font-size: 18px; line-height: 1; color: #868e96; }
.plan { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; padding: 6px 12px; border-bottom: 1px solid #e9ecef; }
.plan .tag { color: #495057; font-weight: 600; margin-right: 4px; }
.plan button { border: 1px solid #ced4da; background: #fff; border-radius: 4px; padding: 2px 8px; font-size: 12px; cursor: pointer; }
.plan button.on { background: #1d3c34; color: #fff; border-color: #1d3c34; }
.plan-hint { flex-basis: 100%; margin: 0; font-size: 12px; color: #495057; line-height: 1.5; }
.plan-hint.err { color: #c92a2a; }
.body { padding: 8px 12px 10px; overflow: auto; }
table { width: 100%; border-collapse: collapse; font-variant-numeric: tabular-nums; }
th, td { padding: 3px 6px; text-align: left; border-bottom: 1px solid #f1f3f5; white-space: nowrap; }
.compare td:first-child { color: #868e96; }
.segs { font-size: 12px; margin-top: 4px; }
.segs tbody tr:not(.route-row) { cursor: pointer; }
.segs tbody tr:not(.route-row):hover, .segs tr.on { background: #fff4e6; }
.route-row td { font-weight: 600; white-space: normal; padding-top: 6px; }
.summary { margin: 6px 0; color: #343a40; line-height: 1.5; }
details { margin-top: 6px; }
summary { cursor: pointer; color: #495057; }
.dot { display: inline-block; width: 9px; height: 9px; border-radius: 50%; margin-right: 5px; vertical-align: 0; }
.legend { display: flex; flex-wrap: wrap; gap: 4px 12px; margin-top: 6px; font-size: 12px; }
.note { margin: 6px 0 0; font-size: 12px; color: #868e96; line-height: 1.5; }
.muted { color: #868e96; }
</style>
