<script setup>
import { onMounted, onBeforeUnmount, ref, watch } from 'vue'
import * as Cesium from 'cesium'
import { useMapStore } from '../stores/map'
import { BASEMAPS } from '../layers/basemaps'
import { PARK, CESIUM_ION_TOKEN, TERRAIN_URL, DATA_URL } from '../config'
import { loadDemGrid } from '../terrain/demGrid'
import { createDemTerrainProvider } from '../terrain/demTerrainProvider'
import { setDem } from '../terrain/demStore'
import { gradeClass, gradeChunks } from '../analysis/slope'
import { viewshedCanvas } from '../layers/viewshedImage'

const emit = defineEmits(['ready', 'terrain-ready'])
const store = useMapStore()
const el = ref(null)
let viewer
const entityById = new Map()

const COLOR_NORMAL = Cesium.Color.fromCssColorString('#1971c2')
const COLOR_SELECTED = Cesium.Color.fromCssColorString('#e8590c')

function buildBasemap(key) {
  const layers = viewer.imageryLayers
  layers.removeAll()
  const cfg = BASEMAPS[key]
  cfg.layers.forEach((url) => {
    layers.addImageryProvider(
      new Cesium.UrlTemplateImageryProvider({
        url,
        subdomains: cfg.subdomains.length ? cfg.subdomains : undefined,
        maximumLevel: cfg.maxZoom,
        credit: cfg.credit
      })
    )
  })
}

async function createTerrain() {
  // 优先级：自建地形服务 > Cesium ion 全球地形 > 本地 DEM 格网 > 无地形（椭球面）
  // 本地 DEM 总会尝试加载，用于属性面板查询高程
  try {
    const grid = await loadDemGrid(DATA_URL.terrain)
    setDem(grid)
    store.demLoaded = true
    if (!TERRAIN_URL && !CESIUM_ION_TOKEN) return createDemTerrainProvider(grid)
  } catch (err) {
    console.warn('本地 DEM 加载失败：', err)
  }
  try {
    if (TERRAIN_URL) return await Cesium.CesiumTerrainProvider.fromUrl(TERRAIN_URL)
    if (CESIUM_ION_TOKEN) return await Cesium.createWorldTerrainAsync()
  } catch (err) {
    console.warn('地形服务加载失败，改用椭球面：', err)
  }
  return new Cesium.EllipsoidTerrainProvider()
}

function renderPoi(fc) {
  entityById.forEach((e) => viewer.entities.remove(e))
  entityById.clear()
  fc?.features.forEach((f) => {
    const [lon, lat] = f.geometry.coordinates
    const id = f.properties.id
    const entity = viewer.entities.add({
      id: `poi:${id}`,
      position: Cesium.Cartesian3.fromDegrees(lon, lat),
      point: {
        pixelSize: 12,
        color: COLOR_NORMAL,
        outlineColor: Cesium.Color.WHITE,
        outlineWidth: 2,
        heightReference: Cesium.HeightReference.CLAMP_TO_GROUND,
        disableDepthTestDistance: Number.POSITIVE_INFINITY
      },
      label: {
        text: f.properties.name,
        font: '14px "Microsoft YaHei", sans-serif',
        fillColor: Cesium.Color.fromCssColorString('#1f2933'),
        outlineColor: Cesium.Color.WHITE,
        outlineWidth: 3,
        style: Cesium.LabelStyle.FILL_AND_OUTLINE,
        pixelOffset: new Cesium.Cartesian2(0, -20),
        heightReference: Cesium.HeightReference.CLAMP_TO_GROUND,
        disableDepthTestDistance: Number.POSITIVE_INFINITY
      },
      properties: { poiId: id }
    })
    entityById.set(id, entity)
  })
  highlight(store.selectedId)
}

// ---------- 步道与路径分析 ----------
// 步道、坡度分段、悬停标记各用一个数据源，便于整体重建
const trailDs = new Cesium.CustomDataSource('trails')
const slopeDs = new Cesium.CustomDataSource('slope')
const hoverDs = new Cesium.CustomDataSource('hover')
const planDs = new Cesium.CustomDataSource('plan')

function routeColorOf(id) {
  const r = store.activeRoutes.find((x) => x.segments.some((s) => s.replace(/^-/, '') === id))
  return r?.color
}

function renderTrails() {
  trailDs.entities.removeAll()
  const fc = store.trails
  if (!fc) return
  for (const f of fc.features) {
    const id = f.properties.id
    const selected = id === store.selectedTrail
    const routeColor = store.routesOn && routeColorOf(id)
    const color = Cesium.Color.fromCssColorString(routeColor || '#a0522d')
    trailDs.entities.add({
      id: `trail:${id}`,
      polyline: {
        positions: Cesium.Cartesian3.fromDegreesArray(f.geometry.coordinates.flat()),
        width: store.routesOn ? (selected ? 9 : 6) : selected ? 6 : 4,
        clampToGround: true,
        material: store.routesOn && !routeColor
          ? new Cesium.PolylineDashMaterialProperty({ color, dashLength: 12 })
          : new Cesium.PolylineOutlineMaterialProperty({ color, outlineColor: Cesium.Color.WHITE, outlineWidth: 1.5 })
      },
      properties: { trailId: id }
    })
  }
}

function renderSlope() {
  slopeDs.entities.removeAll()
  if (!store.routesOn || !store.slopeColoring) return
  for (const r of store.routeResults) {
    for (const c of gradeChunks(r.profile)) {
      slopeDs.entities.add({
        polyline: {
          positions: Cesium.Cartesian3.fromDegreesArray(r.profile.slice(c.i, c.j + 1).flatMap((p) => [p.lon, p.lat])),
          width: 7,
          clampToGround: true,
          zIndex: 1,
          material: Cesium.Color.fromCssColorString(gradeClass(c.grade).color)
        }
      })
    }
  }
}

// 可视域贴地显示、观察点、剖面线
const toolDs = new Cesium.CustomDataSource('tool')
function renderTool() {
  toolDs.entities.removeAll()
  const vs = store.viewshed
  if (store.analysis === 'viewshed' && vs.result) {
    const r = vs.result
    toolDs.entities.add({
      rectangle: {
        coordinates: Cesium.Rectangle.fromDegrees(r.west, r.south, r.east, r.north),
        material: new Cesium.ImageMaterialProperty({ image: viewshedCanvas(r), transparent: true })
      }
    })
  }
  if (store.analysis === 'viewshed' && vs.observer) {
    toolDs.entities.add({
      position: Cesium.Cartesian3.fromDegrees(...vs.observer),
      point: {
        pixelSize: 14,
        color: Cesium.Color.fromCssColorString('#fab005'),
        outlineColor: Cesium.Color.fromCssColorString('#212529'),
        outlineWidth: 2,
        heightReference: Cesium.HeightReference.CLAMP_TO_GROUND,
        disableDepthTestDistance: Number.POSITIVE_INFINITY
      },
      label: {
        text: '观察点',
        font: '14px "Microsoft YaHei", sans-serif',
        fillColor: Cesium.Color.fromCssColorString('#1f2933'),
        outlineColor: Cesium.Color.WHITE,
        outlineWidth: 3,
        style: Cesium.LabelStyle.FILL_AND_OUTLINE,
        pixelOffset: new Cesium.Cartesian2(0, -20),
        heightReference: Cesium.HeightReference.CLAMP_TO_GROUND,
        disableDepthTestDistance: Number.POSITIVE_INFINITY
      }
    })
  }
  if (store.analysis === 'profile' && store.profileLine?.length > 1) {
    toolDs.entities.add({
      polyline: {
        positions: Cesium.Cartesian3.fromDegreesArray(store.profileLine.flat()),
        width: 5,
        clampToGround: true,
        material: new Cesium.PolylineOutlineMaterialProperty({
          color: Cesium.Color.fromCssColorString('#7048e8'),
          outlineColor: Cesium.Color.WHITE,
          outlineWidth: 1.5
        })
      }
    })
  }
}

function renderHover() {
  hoverDs.entities.removeAll()
  for (const p of store.hoverPoint || []) {
    hoverDs.entities.add({
      position: Cesium.Cartesian3.fromDegrees(p.lon, p.lat),
      point: {
        pixelSize: 14,
        color: Cesium.Color.fromCssColorString(p.color),
        outlineColor: Cesium.Color.WHITE,
        outlineWidth: 3,
        heightReference: Cesium.HeightReference.CLAMP_TO_GROUND,
        disableDepthTestDistance: Number.POSITIVE_INFINITY
      }
    })
  }
}

// 路径规划的起点、终点标记，与二维同步
function renderPlan() {
  planDs.entities.removeAll()
  if (!store.routesOn) return
  const r = store.plan.result
  const pts = [
    ['起', store.plan.start, r?.start, '#2f9e44'],
    ['终', store.plan.end, r?.end, '#c92a2a']
  ]
  for (const [label, clicked, snapped, color] of pts) {
    if (!clicked) continue
    const at = snapped ? [snapped.lon, snapped.lat] : clicked
    planDs.entities.add({
      position: Cesium.Cartesian3.fromDegrees(at[0], at[1]),
      point: {
        pixelSize: 20,
        color: Cesium.Color.fromCssColorString(color),
        outlineColor: Cesium.Color.WHITE,
        outlineWidth: 2,
        heightReference: Cesium.HeightReference.CLAMP_TO_GROUND,
        disableDepthTestDistance: Number.POSITIVE_INFINITY
      },
      label: {
        text: label,
        font: 'bold 12px "Microsoft YaHei", sans-serif',
        fillColor: Cesium.Color.WHITE,
        heightReference: Cesium.HeightReference.CLAMP_TO_GROUND,
        disableDepthTestDistance: Number.POSITIVE_INFINITY
      }
    })
  }
}

function highlight(selectedId) {
  entityById.forEach((entity, id) => {
    const on = id === selectedId
    entity.point.color = on ? COLOR_SELECTED : COLOR_NORMAL
    entity.point.pixelSize = on ? 16 : 12
  })
}

onMounted(async () => {
  if (CESIUM_ION_TOKEN) Cesium.Ion.defaultAccessToken = CESIUM_ION_TOKEN

  viewer = new Cesium.Viewer(el.value, {
    baseLayer: false,
    baseLayerPicker: false,
    geocoder: false,
    homeButton: false,
    sceneModePicker: false,
    navigationHelpButton: false,
    animation: false,
    timeline: false,
    fullscreenButton: false,
    infoBox: false,
    selectionIndicator: false,
    terrainProvider: new Cesium.EllipsoidTerrainProvider()
  })
  viewer.scene.globe.depthTestAgainstTerrain = true
  // 按屏幕实际像素渲染（高分屏不发虚），并让瓦片级别与二维 OpenLayers 接近，
  // 否则三维会用低一级的影像和注记，看起来比二维模糊、文字位置也不一致。
  viewer.useBrowserRecommendedResolution = false
  viewer.scene.globe.maximumScreenSpaceError = 1.5
  buildBasemap(store.basemap)

  // 初始视角：研究区中心上方，带一定俯仰角以显示地形起伏（随后由二维同步校正中心与距离）
  viewer.camera.setView({
    destination: Cesium.Cartesian3.fromDegrees(PARK.center[0], PARK.center[1], 2500),
    orientation: { heading: 0, pitch: Cesium.Math.toRadians(PARK.pitch), roll: 0 }
  })

  viewer.screenSpaceEventHandler.setInputAction((click) => {
    if (store.analysis === 'viewshed') {
      // 可视域：单击地表选观察点
      const ray = viewer.camera.getPickRay(click.position)
      const pos = ray && viewer.scene.globe.pick(ray, viewer.scene)
      if (pos) {
        const c = Cesium.Cartographic.fromCartesian(pos)
        store.runViewshed(Cesium.Math.toDegrees(c.longitude), Cesium.Math.toDegrees(c.latitude))
      }
      return
    }
    const picked = viewer.scene.pick(click.position)
    const id = picked?.id?.properties?.poiId?.getValue()
    store.select(id ?? null)
    const trailId = picked?.id?.properties?.trailId?.getValue()
    if (trailId) store.selectedTrail = trailId
  }, Cesium.ScreenSpaceEventType.LEFT_CLICK)

  renderPoi(store.poi)
  await Promise.all([toolDs, trailDs, slopeDs, hoverDs, planDs].map((ds) => viewer.dataSources.add(ds)))
  renderTrails()
  renderSlope()
  emit('ready', viewer)

  // 地形异步加载，不阻塞首屏
  viewer.terrainProvider = await createTerrain()
  emit('terrain-ready')
})

watch(
  () => store.exaggeration,
  (k) => {
    if (viewer) viewer.scene.verticalExaggeration = k
  }
)

watch(() => store.basemap, (key) => viewer && buildBasemap(key))
watch(() => store.selectedId, (id) => viewer && highlight(id))
watch(() => store.poi, (fc) => viewer && renderPoi(fc))
watch(() => [store.trails, store.routesOn, store.selectedTrail, store.activeRoutes], () => viewer && renderTrails())
watch(() => [store.plan, store.analysis], () => viewer && renderPlan())
watch(() => [store.routesOn, store.slopeColoring, store.routeResults], () => viewer && renderSlope())
watch(() => store.hoverPoint, () => viewer && renderHover())
watch(() => [store.analysis, store.viewshed.result, store.viewshed.observer, store.profileLine], () => viewer && renderTool())

onBeforeUnmount(() => viewer?.destroy())

defineExpose({ getViewer: () => viewer })
</script>

<template>
  <div ref="el" class="scene3d" />
</template>

<style scoped>
.scene3d { width: 100%; height: 100%; }
.scene3d :deep(.cesium-viewer-bottom) { font-size: 11px; }
</style>
