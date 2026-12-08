<script setup>
import { onMounted, onBeforeUnmount, ref, watch } from 'vue'
import Map from 'ol/Map'
import View from 'ol/View'
import TileLayer from 'ol/layer/Tile'
import VectorLayer from 'ol/layer/Vector'
import VectorSource from 'ol/source/Vector'
import XYZ from 'ol/source/XYZ'
import GeoJSON from 'ol/format/GeoJSON'
import Translate from 'ol/interaction/Translate'
import Modify from 'ol/interaction/Modify'
import Feature from 'ol/Feature'
import Point from 'ol/geom/Point'
import MultiPoint from 'ol/geom/MultiPoint'
import LineString from 'ol/geom/LineString'
import { fromLonLat, toLonLat } from 'ol/proj'
import { defaults as defaultControls, ScaleLine } from 'ol/control'
import { Style, Circle, Fill, Stroke, Text } from 'ol/style'
import { useMapStore } from '../stores/map'
import { BASEMAPS, expandUrls } from '../layers/basemaps'
import { PARK } from '../config'
import { gradeClass, gradeChunks } from '../analysis/slope'

const emit = defineEmits(['ready'])
const store = useMapStore()
const el = ref(null)
let map
const baseGroup = []

function buildBasemap(key) {
  baseGroup.forEach((l) => map.removeLayer(l))
  baseGroup.length = 0
  const cfg = BASEMAPS[key]
  cfg.layers.forEach((url, i) => {
    const layer = new TileLayer({
      source: new XYZ({
        urls: expandUrls(url, cfg.subdomains),
        maxZoom: cfg.maxZoom,
        crossOrigin: 'anonymous',
        attributions: i === 0 ? cfg.credit : undefined
      }),
      zIndex: i
    })
    layer.getSource().on('tileloaderror', () => store.tileErrors++)
    layer.getSource().on('tileloadend', () => (store.tileErrors = 0))
    baseGroup.push(layer)
    map.addLayer(layer)
  })
}

function poiStyle(feature) {
  const selected = feature.get('id') === store.selectedId
  return new Style({
    image: new Circle({
      radius: selected ? 9 : 6,
      fill: new Fill({ color: selected ? '#e8590c' : '#1971c2' }),
      stroke: new Stroke({ color: store.editing ? '#fcc419' : '#fff', width: store.editing ? 3 : 2 })
    }),
    text: new Text({
      text: feature.get('name'),
      offsetY: -18,
      font: '13px "Microsoft YaHei", sans-serif',
      fill: new Fill({ color: '#1f2933' }),
      stroke: new Stroke({ color: '#fff', width: 3 })
    })
  })
}

const poiSource = new VectorSource()
const poiLayer = new VectorLayer({ source: poiSource, style: poiStyle, zIndex: 10 })

// ---------- 步道与路径分析 ----------
/** 步道段 id → 所属路线颜色 */
function routeColorOf(id) {
  const r = store.activeRoutes.find((x) => x.segments.some((s) => s.replace(/^-/, '') === id))
  return r?.color
}

function trailStyle(feature) {
  const id = feature.get('id')
  const selected = id === store.selectedTrail
  const color = (store.routesOn && routeColorOf(id)) || '#a0522d'
  const width = store.routesOn ? (selected ? 7 : 5) : selected ? 5 : 3
  const styles = [
    new Style({ stroke: new Stroke({ color: '#fff', width: width + 3 }) }),
    new Style({
      stroke: new Stroke({ color, width, lineDash: store.routesOn && !routeColorOf(id) ? [6, 6] : undefined }),
      text: new Text({
        text: feature.get('name'),
        placement: 'line',
        font: '12px "Microsoft YaHei", sans-serif',
        fill: new Fill({ color: '#1f2933' }),
        stroke: new Stroke({ color: '#fff', width: 3 }),
        offsetY: -10
      })
    })
  ]
  if (store.trailEditing) {
    // 编辑时显示折点
    styles.push(
      new Style({
        image: new Circle({ radius: 4, fill: new Fill({ color: '#fff' }), stroke: new Stroke({ color, width: 2 }) }),
        geometry: (f) => new MultiPoint(f.getGeometry().getCoordinates())
      })
    )
  }
  return styles
}

const trailSource = new VectorSource()
const trailLayer = new VectorLayer({ source: trailSource, style: trailStyle, zIndex: 8 })

// 按坡度分段着色：每段剖面按约 30 m 切成小段，用平均坡度着色（盖在路线上方）
const slopeSource = new VectorSource()
const slopeLayer = new VectorLayer({ source: slopeSource, zIndex: 9, visible: false })
function buildSlopeFeatures() {
  slopeSource.clear()
  if (!store.routesOn || !store.slopeColoring) return
  for (const r of store.routeResults) {
    for (const c of gradeChunks(r.profile)) {
      const coords = r.profile.slice(c.i, c.j + 1).map((p) => fromLonLat([p.lon, p.lat]))
      const f = new Feature(new LineString(coords))
      f.setStyle(new Style({ stroke: new Stroke({ color: gradeClass(c.grade).color, width: 5 }) }))
      slopeSource.addFeature(f)
    }
  }
}

// 剖面图悬停位置的标记
const hoverSource = new VectorSource()
const hoverLayer = new VectorLayer({ source: hoverSource, zIndex: 11 })
// 路径规划的起点、终点标记（“起”“终”）
const planSource = new VectorSource()
const planLayer = new VectorLayer({ source: planSource, zIndex: 12 })
function buildPlanMarkers() {
  planSource.clear()
  const r = store.plan.result
  const pts = [
    ['起', store.plan.start, r?.start, '#2f9e44'],
    ['终', store.plan.end, r?.end, '#c92a2a']
  ]
  for (const [label, clicked, snapped, color] of pts) {
    if (!clicked) continue
    const at = snapped ? [snapped.lon, snapped.lat] : clicked
    const f = new Feature(new Point(fromLonLat(at)))
    f.setStyle(
      new Style({
        image: new Circle({ radius: 11, fill: new Fill({ color }), stroke: new Stroke({ color: '#fff', width: 2 }) }),
        text: new Text({ text: label, font: 'bold 12px "Microsoft YaHei", sans-serif', fill: new Fill({ color: '#fff' }) })
      })
    )
    planSource.addFeature(f)
  }
}

function buildHover() {
  hoverSource.clear()
  for (const p of store.hoverPoint || []) {
    const f = new Feature(new Point(fromLonLat([p.lon, p.lat])))
    f.setStyle(
      new Style({
        image: new Circle({ radius: 7, fill: new Fill({ color: p.color }), stroke: new Stroke({ color: '#fff', width: 3 }) })
      })
    )
    hoverSource.addFeature(f)
  }
}

onMounted(() => {
  map = new Map({
    target: el.value,
    layers: [trailLayer, slopeLayer, poiLayer, hoverLayer, planLayer],
    controls: defaultControls().extend([new ScaleLine()]),
    view: new View({ center: fromLonLat(PARK.center), zoom: PARK.zoom, maxZoom: 20 })
  })
  buildBasemap(store.basemap)

  // 编辑模式：直接拖动景点，松手后写回数据，三维随之更新
  const translate = new Translate({ layers: [poiLayer] })
  translate.setActive(store.editing)
  translate.on('translateend', (evt) => {
    evt.features.forEach((f) => {
      const [lon, lat] = toLonLat(f.getGeometry().getCoordinates())
      store.movePoi(f.get('id'), lon, lat)
      store.select(f.get('id'))
    })
  })
  map.addInteraction(translate)
  watch(() => store.editing, (on) => translate.setActive(on))

  // 步道编辑：拖动折点改走向，在线上拖动可新增折点，Alt+单击删除折点
  const modify = new Modify({ source: trailSource })
  modify.setActive(store.trailEditing)
  modify.on('modifyend', (evt) => {
    evt.features.forEach((f) => {
      store.setTrailCoords(f.get('id'), f.getGeometry().getCoordinates().map((c) => toLonLat(c)))
      store.selectedTrail = f.get('id')
    })
  })
  map.addInteraction(modify)
  watch(() => store.trailEditing, (on) => modify.setActive(on))

  map.on('singleclick', (evt) => {
    if (store.plan.picking) {
      // 路径规划：单击设起点 / 终点，后端会吸附到最近的路口
      const [lon, lat] = toLonLat(evt.coordinate)
      store.setPlanPoint(lon, lat)
      return
    }
    const f = map.forEachFeatureAtPixel(evt.pixel, (feat) => feat, { layerFilter: (l) => l === poiLayer })
    store.select(f ? f.get('id') : null)
    const t = f ? null : map.forEachFeatureAtPixel(evt.pixel, (feat) => feat, { layerFilter: (l) => l === trailLayer, hitTolerance: 4 })
    if (t) store.selectedTrail = t.get('id')
    if (!f && !t) {
      // 点击空白处：记录并复制经纬度，方便校准坐标
      const [lon, lat] = toLonLat(evt.coordinate)
      const text = `${lon.toFixed(6)}, ${lat.toFixed(6)}`
      store.picked = text
      navigator.clipboard?.writeText(text).catch(() => {})
    }
  })
  map.on('pointermove', (evt) => {
    store.cursor = toLonLat(evt.coordinate)
    if (store.plan.picking) {
      map.getTargetElement().style.cursor = 'crosshair'
      return
    }
    const hit = map.hasFeatureAtPixel(evt.pixel, { layerFilter: (l) => l === poiLayer || l === trailLayer, hitTolerance: 4 })
    map.getTargetElement().style.cursor = hit ? 'pointer' : ''
  })

  map.getViewport().addEventListener('pointerleave', () => (store.cursor = null))
  emit('ready', map)
})

watch(() => store.basemap, (key) => map && buildBasemap(key))
watch(() => [store.selectedId, store.editing], () => poiLayer.changed())
watch(
  () => store.poi,
  (fc) => {
    poiSource.clear()
    if (fc) poiSource.addFeatures(new GeoJSON().readFeatures(fc, { featureProjection: 'EPSG:3857' }))
  },
  { immediate: true }
)

watch(
  () => store.trails,
  (fc) => {
    trailSource.clear()
    if (fc) {
      const feats = new GeoJSON().readFeatures(fc, { featureProjection: 'EPSG:3857' })
      feats.forEach((f) => f.setId(f.get('id')))
      trailSource.addFeatures(feats)
    }
  },
  { immediate: true }
)
watch(() => [store.routesOn, store.selectedTrail, store.trailEditing, store.activeRoutes], () => trailLayer.changed())
watch(() => store.plan, buildPlanMarkers)
watch(
  () => [store.routesOn, store.slopeColoring, store.routeResults],
  () => {
    slopeLayer.setVisible(store.routesOn && store.slopeColoring)
    buildSlopeFeatures()
  },
  { immediate: true }
)
watch(() => store.hoverPoint, buildHover)

// 打开路径分析时把两条路线缩放到视野内，左侧留出分析面板的位置
watch(
  () => store.routesOn,
  (on) => {
    if (!on || !map || trailSource.isEmpty()) return
    const panel = Math.min(470, map.getSize()[0] * 0.55)
    map.getView().fit(trailSource.getExtent(), { padding: [60, 40, 60, panel], duration: 500, maxZoom: 18 })
  }
)

onBeforeUnmount(() => map?.setTarget(undefined))

defineExpose({ getMap: () => map })
</script>

<template>
  <div ref="el" class="map2d" />
</template>

<style scoped>
.map2d { width: 100%; height: 100%; background: #f1f3f5; }
</style>
