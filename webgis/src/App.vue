<script setup>
import { nextTick, onBeforeUnmount, watch, computed } from 'vue'
import TopBar from './components/TopBar.vue'
import MapView2D from './components/MapView2D.vue'
import SceneView3D from './components/SceneView3D.vue'
import InfoPanel from './components/InfoPanel.vue'
import RoutePanel from './components/RoutePanel.vue'
import ViewshedPanel from './components/ViewshedPanel.vue'
import TerrainProfilePanel from './components/TerrainProfilePanel.vue'
import { useMapStore } from './stores/map'
import { setupViewSync } from './sync/viewSync'
import * as Cesium from 'cesium'
import { fromLonLat } from 'ol/proj'
import { PARK } from './config'
import { getDem } from './terrain/demStore'

const store = useMapStore()
store.loadPoi().catch((err) => console.error(err))
store.loadTrails().catch((err) => console.error(err))

let map = null
let viewer = null
let sync = null

function onMapReady(m) { map = m; tryInitSync() }
function onViewerReady(v) { viewer = v; tryInitSync() }
// 地形加载完成后按地表高度重新对齐一次
function onTerrainReady() { if (sync && store.active === '2d') sync.push2Dto3D() }

function tryInitSync() {
  if (!map || !viewer || sync) return
  sync = setupViewSync({
    map,
    viewer,
    getActive: () => store.active,
    onState: (s) => (store.viewState = s),
    groundHeight: (lon, lat) => getDem()?.sample(lon, lat)
  })
  sync.push2Dto3D()
}

// 复位：二维回到公园中心、正北朝上；三维恢复默认俯仰角，再由二维带动对齐
function reset() {
  if (!map || !viewer || !sync) return
  store.active = '2d'
  viewer.camera.setView({
    orientation: { heading: 0, pitch: Cesium.Math.toRadians(PARK.pitch), roll: 0 }
  })
  const view = map.getView()
  view.setRotation(0)
  view.setCenter(fromLonLat(PARK.center))
  view.setZoom(PARK.zoom)
  sync.push2Dto3D()
}

// 鼠标/触摸落在哪个视图上，哪个视图就成为同步的主导方
function activate(which) { store.active = which }

// 切换显示模式后容器尺寸变化，需要通知两个引擎重新计算画布大小，再按主导方对齐一次
// 改变地形夸张倍数后，相机按新的地表高度重新对齐
watch(
  () => store.exaggeration,
  () => sync && (store.active === '3d' ? sync.push3Dto2D() : sync.push2Dto3D())
)

watch(
  () => store.mode,
  async (mode) => {
    await nextTick()
    map?.updateSize()
    viewer?.resize()
    if (!sync) return
    if (mode === '3d') { store.active = '3d'; sync.push3Dto2D() }
    else { store.active = '2d'; sync.push2Dto3D() }
  }
)

const status = computed(() => {
  const s = store.viewState
  if (!s) return ''
  return `中心 ${s.lon.toFixed(5)}°E, ${s.lat.toFixed(5)}°N　视距 ${Math.round(s.distance)} m　` +
    `方位 ${((s.heading * 180) / Math.PI + 360).toFixed(0) % 360}°　主导：${s.source === '2d' ? '二维' : '三维'}`
})

onBeforeUnmount(() => sync?.destroy())
</script>

<template>
  <div class="app">
    <TopBar @reset="reset" />
    <main :class="['views', `mode-${store.mode}`]">
      <section
        v-show="store.mode !== '3d'"
        class="pane"
        @pointerdown.capture="activate('2d')"
        @wheel.capture.passive="activate('2d')"
      >
        <MapView2D @ready="onMapReady" />
        <span class="pane-label">二维 OpenLayers</span>
      </section>
      <section
        v-show="store.mode !== '2d'"
        class="pane"
        @pointerdown.capture="activate('3d')"
        @wheel.capture.passive="activate('3d')"
      >
        <SceneView3D @ready="onViewerReady" @terrain-ready="onTerrainReady" />
        <span class="pane-label">三维 Cesium</span>
      </section>
      <InfoPanel />
      <RoutePanel v-if="store.analysis === 'routes'" />
      <ViewshedPanel v-if="store.analysis === 'viewshed'" />
      <TerrainProfilePanel v-if="store.analysis === 'profile'" />
    </main>
    <footer class="status">
      <span>{{ status }}</span>
      <span v-if="store.picked">已复制坐标 {{ store.picked }}</span>
      <span v-if="store.cursor" class="cursor">鼠标 {{ store.cursor[0].toFixed(6) }}, {{ store.cursor[1].toFixed(6) }}</span>
    </footer>
  </div>
</template>

<style scoped>
.app { display: flex; flex-direction: column; height: 100%; }
.views { position: relative; flex: 1; display: flex; gap: 2px; min-height: 0; background: #adb5bd; }
.pane { position: relative; flex: 1; min-width: 0; }
.pane-label {
  position: absolute; left: 50%; top: 8px; transform: translateX(-50%); z-index: 5; pointer-events: none;
  padding: 2px 8px; border-radius: 3px; font-size: 12px;
  background: rgba(29, 60, 52, .82); color: #fff;
}
.status {
  display: flex; justify-content: space-between;
  height: 26px; line-height: 26px; padding: 0 12px;
  font-size: 12px; color: #495057; background: #f8f9fa; border-top: 1px solid #dee2e6;
  font-variant-numeric: tabular-nums;
}
</style>
