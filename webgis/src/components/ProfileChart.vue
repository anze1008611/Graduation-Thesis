<script setup>
// 高程剖面图（SVG 手绘，不引入图表库）。横轴为沿线水平距离，纵轴为高程。
// 鼠标悬停时在图上画竖线，并把各路线该距离处的位置写入 store.hoverPoint，二三维同步显示标记。
import { computed, ref } from 'vue'
import { useMapStore } from '../stores/map'

const props = defineProps({
  /** [{ id, name, color, profile: [{ d, h, lon, lat, seg }], parts }] */
  routes: { type: Array, required: true },
  height: { type: Number, default: 190 }
})

const store = useMapStore()
const W = 560
const pad = { l: 44, r: 12, t: 22, b: 30 }
const svg = ref(null)
const hoverD = ref(null)

const extent = computed(() => {
  let dMax = 0, hMin = Infinity, hMax = -Infinity
  for (const r of props.routes) {
    for (const p of r.profile) {
      dMax = Math.max(dMax, p.d)
      hMin = Math.min(hMin, p.h)
      hMax = Math.max(hMax, p.h)
    }
  }
  if (!isFinite(hMin)) return null
  // 纵轴取整到 20 m
  hMin = Math.floor(hMin / 20) * 20
  hMax = Math.ceil(hMax / 20) * 20
  dMax = Math.ceil(dMax / 100) * 100
  return { dMax, hMin, hMax }
})

const x = (d) => pad.l + (d / extent.value.dMax) * (W - pad.l - pad.r)
const y = (h) => props.height - pad.b - ((h - extent.value.hMin) / (extent.value.hMax - extent.value.hMin)) * (props.height - pad.t - pad.b)

const paths = computed(() =>
  extent.value
    ? props.routes.map((r) => ({
        id: r.id,
        color: r.color,
        line: r.profile.map((p, i) => `${i ? 'L' : 'M'}${x(p.d).toFixed(1)},${y(p.h).toFixed(1)}`).join(''),
        area:
          r.profile.map((p, i) => `${i ? 'L' : 'M'}${x(p.d).toFixed(1)},${y(p.h).toFixed(1)}`).join('') +
          `L${x(r.profile.at(-1).d).toFixed(1)},${y(extent.value.hMin)}L${x(0)},${y(extent.value.hMin)}Z`
      }))
    : []
)

const xTicks = computed(() => {
  if (!extent.value) return []
  const step = extent.value.dMax > 800 ? 200 : 100
  const t = []
  for (let d = 0; d <= extent.value.dMax; d += step) t.push(d)
  return t
})
const yTicks = computed(() => {
  if (!extent.value) return []
  const t = []
  for (let h = extent.value.hMin; h <= extent.value.hMax; h += 20) t.push(h)
  return t
})

/** 在剖面上按距离线性插值 */
function at(profile, d) {
  if (d > profile.at(-1).d) return null
  let i = profile.findIndex((p) => p.d >= d)
  if (i <= 0) return profile[0]
  const a = profile[i - 1], b = profile[i]
  const t = (d - a.d) / (b.d - a.d || 1)
  return { d, h: a.h + (b.h - a.h) * t, lon: a.lon + (b.lon - a.lon) * t, lat: a.lat + (b.lat - a.lat) * t, seg: b.seg }
}

const hoverInfo = computed(() => {
  if (hoverD.value === null) return []
  return props.routes
    .map((r) => {
      const p = at(r.profile, hoverD.value)
      if (!p) return null
      const part = r.parts.find((s) => s.id === p.seg)
      return { ...p, color: r.color, name: r.name, segName: part?.name }
    })
    .filter(Boolean)
})

function onMove(evt) {
  if (!extent.value) return
  const rect = svg.value.getBoundingClientRect()
  const px = ((evt.clientX - rect.left) / rect.width) * W
  const d = ((px - pad.l) / (W - pad.l - pad.r)) * extent.value.dMax
  hoverD.value = Math.min(Math.max(d, 0), extent.value.dMax)
  store.hoverPoint = hoverInfo.value.map(({ lon, lat, color }) => ({ lon, lat, color }))
}
function onLeave() {
  hoverD.value = null
  store.hoverPoint = null
}
</script>

<template>
  <div class="profile">
    <svg
      v-if="extent"
      ref="svg"
      :viewBox="`0 0 ${W} ${height}`"
      @pointermove="onMove"
      @pointerleave="onLeave"
    >
      <g class="grid">
        <line v-for="h in yTicks" :key="'y' + h" :x1="pad.l" :x2="W - pad.r" :y1="y(h)" :y2="y(h)" />
      </g>
      <g class="axis">
        <text v-for="h in yTicks" :key="'yt' + h" :x="pad.l - 6" :y="y(h) + 4" text-anchor="end">{{ h }}</text>
        <text v-for="d in xTicks" :key="'xt' + d" :x="x(d)" :y="height - pad.b + 16" text-anchor="middle">{{ d }}</text>
        <text :x="W - pad.r" :y="height - 2" text-anchor="end">沿线水平距离 / m</text>
        <text :x="4" :y="11">高程 / m</text>
      </g>
      <path v-for="p in paths" :key="'a' + p.id" :d="p.area" :fill="p.color" fill-opacity="0.08" />
      <path v-for="p in paths" :key="'l' + p.id" :d="p.line" :stroke="p.color" fill="none" stroke-width="2.2" />
      <g v-if="hoverD !== null">
        <line class="cursor" :x1="x(hoverD)" :x2="x(hoverD)" :y1="pad.t" :y2="height - pad.b" />
        <circle v-for="p in hoverInfo" :key="p.name" :cx="x(p.d)" :cy="y(p.h)" r="4" :fill="p.color" stroke="#fff" stroke-width="1.5" />
      </g>
    </svg>
    <div class="readout">
      <template v-if="hoverInfo.length">
        <span>距起点 {{ Math.round(hoverD) }} m</span>
        <span v-for="p in hoverInfo" :key="p.name" :style="{ color: p.color }">
          {{ p.name }}：{{ p.h.toFixed(1) }} m（{{ p.segName }}）
        </span>
      </template>
      <span v-else class="muted">在剖面图上移动鼠标，二维、三维中同步显示位置</span>
    </div>
  </div>
</template>

<style scoped>
svg { display: block; width: 100%; height: auto; cursor: crosshair; touch-action: none; }
.grid line { stroke: #e9ecef; }
.axis text { font-size: 11px; fill: #868e96; font-variant-numeric: tabular-nums; }
.cursor { stroke: #495057; stroke-dasharray: 3 3; }
.readout { display: flex; flex-wrap: wrap; gap: 4px 12px; min-height: 18px; font-size: 12px; font-variant-numeric: tabular-nums; }
.muted { color: #adb5bd; }
</style>
