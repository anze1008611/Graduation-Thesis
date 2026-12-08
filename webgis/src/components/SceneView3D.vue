<script setup>
import { onMounted, onBeforeUnmount, ref, watch } from 'vue'
import * as Cesium from 'cesium'
import { useMapStore } from '../stores/map'
import { BASEMAPS } from '../layers/basemaps'
import { PARK, CESIUM_ION_TOKEN, TERRAIN_URL } from '../config'

const emit = defineEmits(['ready'])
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
  // 优先级：自建地形服务 > Cesium ion 全球地形 > 无地形（椭球面）
  try {
    if (TERRAIN_URL) return await Cesium.CesiumTerrainProvider.fromUrl(TERRAIN_URL)
    if (CESIUM_ION_TOKEN) return await Cesium.createWorldTerrainAsync()
  } catch (err) {
    console.warn('地形加载失败，改用椭球面：', err)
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

  // 初始视角：研究区中心正上方
  viewer.camera.setView({
    destination: Cesium.Cartesian3.fromDegrees(PARK.center[0], PARK.center[1], 2500)
  })

  viewer.screenSpaceEventHandler.setInputAction((click) => {
    const picked = viewer.scene.pick(click.position)
    const id = picked?.id?.properties?.poiId?.getValue()
    store.select(id ?? null)
  }, Cesium.ScreenSpaceEventType.LEFT_CLICK)

  renderPoi(store.poi)
  emit('ready', viewer)

  // 地形异步加载，不阻塞首屏
  viewer.terrainProvider = await createTerrain()
})

watch(() => store.basemap, (key) => viewer && buildBasemap(key))
watch(() => store.selectedId, (id) => viewer && highlight(id))
watch(() => store.poi, (fc) => viewer && renderPoi(fc))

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
