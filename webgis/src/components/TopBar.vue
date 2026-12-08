<script setup>
import { useMapStore } from '../stores/map'
import { BASEMAPS, USING_TDT } from '../layers/basemaps'

const store = useMapStore()
const emit = defineEmits(['reset'])
const modes = [
  { key: '2d', label: '二维' },
  { key: 'split', label: '分屏' },
  { key: '3d', label: '三维' }
]
</script>

<template>
  <header class="topbar">
    <h1>阳明公园 WebGIS</h1>
    <div class="group">
      <span class="tag">视图</span>
      <button
        v-for="m in modes"
        :key="m.key"
        :class="{ on: store.mode === m.key }"
        @click="store.mode = m.key"
      >{{ m.label }}</button>
    </div>
    <div class="group">
      <span class="tag">底图</span>
      <button
        v-for="(cfg, key) in BASEMAPS"
        :key="key"
        :class="{ on: store.basemap === key }"
        @click="store.basemap = key"
      >{{ cfg.label }}</button>
    </div>
    <div class="group">
      <button title="回到公园中心，正北朝上" @click="emit('reset')">复位</button>
    </div>
    <div class="group">
      <span class="tag">地形</span>
      <button
        v-for="k in [1, 2, 3]"
        :key="k"
        :class="{ on: store.exaggeration === k }"
        :title="k === 1 ? '真实比例' : `高程放大 ${k} 倍`"
        @click="store.exaggeration = k"
      >×{{ k }}</button>
    </div>
    <div class="group">
      <span class="tag">点位</span>
      <button
        :class="{ on: store.editing }"
        title="开启后可在二维地图上拖动景点到正确位置"
        @click="store.editing = !store.editing"
      >{{ store.editing ? '完成编辑' : '编辑点位' }}</button>
      <button title="下载 poi.geojson，替换 webgis/public/data/poi.geojson" @click="store.exportPoi()">导出</button>
    </div>
    <div class="group">
      <span class="tag">分析</span>
      <button
        :class="{ on: store.routesOn }"
        title="对比两条路线的长度、高差、坡度并显示高程剖面；可在面板中选起终点，由后端 pgRouting 推荐最短和平缓路线"
        @click="store.toggleAnalysis('routes')"
      >路径分析</button>
      <button
        :class="{ on: store.analysis === 'viewshed' }"
        title="在地图上单击选择观察点，计算周围哪些地方看得见"
        @click="store.toggleAnalysis('viewshed')"
      >可视域</button>
      <button
        :class="{ on: store.analysis === 'profile' }"
        title="在二维地图上单击画折线、双击结束，查看沿线高程剖面"
        @click="store.toggleAnalysis('profile')"
      >剖面</button>
    </div>
    <div class="group">
      <span class="tag">步道</span>
      <button
        :class="{ on: store.trailEditing }"
        title="开启后可在二维地图上拖动步道折点；在线上拖动新增折点，Alt+单击删除折点"
        @click="store.trailEditing = !store.trailEditing"
      >{{ store.trailEditing ? '完成编辑' : '编辑步道' }}</button>
      <button title="下载 trails.geojson，替换 webgis/public/data/trails.geojson" @click="store.exportTrails()">导出</button>
    </div>
    <span v-if="store.tileErrors >= 8" class="hint warn">底图加载失败：天地图会拒绝境外 IP，请关闭代理或让 tianditu.gov.cn 走直连</span>
    <span v-else-if="!USING_TDT" class="hint" title="在 webgis/.env.local 中填写 VITE_TDT_KEY">未配置天地图 Key，暂用 OSM / Esri 底图</span>
  </header>
</template>

<style scoped>
.topbar {
  display: flex; align-items: center; gap: 14px;
  height: 48px; padding: 0 14px; white-space: nowrap; overflow: hidden;
  background: #1d3c34; color: #fff;
}
h1 { font-size: 16px; font-weight: 600; margin: 0 6px 0 0; letter-spacing: 1px; }
.group { display: flex; align-items: center; gap: 4px; }
.tag { opacity: .7; margin-right: 4px; }
button {
  border: 1px solid rgba(255,255,255,.35); background: transparent; color: #fff;
  padding: 3px 10px; border-radius: 4px;
}
button.on { background: #fff; color: #1d3c34; border-color: #fff; }
.hint { margin-left: auto; min-width: 0; overflow: hidden; text-overflow: ellipsis; font-size: 12px; color: #ffd8a8; }
.hint.warn { color: #ffc9c9; font-weight: 600; }
</style>
