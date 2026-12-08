<script setup>
// 可视域分析面板：选观察点、设眼高和半径，显示可见面积和各景点是否可见
import { computed, watch } from 'vue'
import { useMapStore } from '../stores/map'

const store = useMapStore()
const vs = store.viewshed
const r = computed(() => vs.result)
const presets = computed(() => (store.poi?.features || []).map((f) => ({ id: f.properties.id, name: f.properties.name, c: f.geometry.coordinates })))

// 改参数后按原观察点重算
watch(() => [vs.eye, vs.radius], () => vs.observer && store.runViewshed(...vs.observer))

const km2 = (m2) => (m2 / 1e6).toFixed(2)
</script>

<template>
  <aside class="tool-panel">
    <header>
      <strong>可视域分析</strong>
      <button title="关闭" @click="store.analysis = null">×</button>
    </header>
    <div class="body">
      <p class="hint">在二维或三维地图上单击选择观察点，或直接选一个景点：</p>
      <div class="presets">
        <button v-for="p in presets" :key="p.id" @click="store.runViewshed(p.c[0], p.c[1])">{{ p.name }}</button>
      </div>
      <div class="params">
        <label>眼高
          <select v-model.number="vs.eye">
            <option :value="1.6">1.6 m（站立）</option>
            <option :value="10">10 m（观景塔）</option>
            <option :value="30">30 m</option>
          </select>
        </label>
        <label>半径
          <select v-model.number="vs.radius">
            <option :value="500">500 m</option>
            <option :value="1000">1 km</option>
            <option :value="1500">1.5 km</option>
            <option :value="2500">2.5 km</option>
          </select>
        </label>
      </div>

      <p v-if="vs.busy" class="muted">计算中…</p>
      <template v-else-if="r">
        <dl>
          <dt>观察点</dt><dd>{{ vs.observer[0].toFixed(5) }}, {{ vs.observer[1].toFixed(5) }}，眼睛高程 {{ r.eyeH.toFixed(1) }} m</dd>
          <dt>可见面积</dt><dd>{{ km2(r.visibleArea) }} / {{ km2(r.totalArea) }} km²（{{ (r.ratio * 100).toFixed(1) }}%）</dd>
          <dt>计算</dt><dd>{{ r.cols }}×{{ r.rows }} 格网（{{ r.cell }} m），用时 {{ Math.round(r.ms) }} ms</dd>
        </dl>
        <table v-if="vs.points.length">
          <thead><tr><th>景点</th><th>距离</th><th>能否看到</th></tr></thead>
          <tbody>
            <tr v-for="p in vs.points" :key="p.id">
              <td>{{ p.name }}</td>
              <td>{{ Math.round(p.distance) }} m</td>
              <td :class="p.visible ? 'yes' : 'no'">{{ p.visible ? '可见' : '被遮挡' }}</td>
            </tr>
          </tbody>
        </table>
        <div class="legend">
          <span><i style="background: rgba(47,158,68,.6)" />可见</span>
          <span><i style="background: rgba(201,42,42,.45)" />不可见</span>
        </div>
      </template>
      <p class="note">
        高程取自 Copernicus 30 m DSM，含树冠和建筑高度：林中观察点相当于站在树顶，林下实际视野会更小。
        已考虑地球曲率与大气折光（k = 0.13）。
      </p>
    </div>
  </aside>
</template>

<style scoped>
@import './toolPanel.css';
.presets { display: flex; flex-wrap: wrap; gap: 4px; margin-bottom: 6px; }
.presets button { border: 1px solid #ced4da; background: #f8f9fa; border-radius: 4px; padding: 2px 8px; font-size: 12px; }
.params { display: flex; gap: 14px; margin-bottom: 6px; font-size: 12px; color: #495057; }
.yes { color: #2f9e44; font-weight: 600; }
.no { color: #c92a2a; }
</style>
