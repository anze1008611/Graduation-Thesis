<script setup>
import { onMounted, onBeforeUnmount, ref, watch } from 'vue'
import Map from 'ol/Map'
import View from 'ol/View'
import TileLayer from 'ol/layer/Tile'
import VectorLayer from 'ol/layer/Vector'
import VectorSource from 'ol/source/Vector'
import XYZ from 'ol/source/XYZ'
import GeoJSON from 'ol/format/GeoJSON'
import { fromLonLat, toLonLat } from 'ol/proj'
import { defaults as defaultControls, ScaleLine } from 'ol/control'
import { Style, Circle, Fill, Stroke, Text } from 'ol/style'
import { useMapStore } from '../stores/map'
import { BASEMAPS, expandUrls } from '../layers/basemaps'
import { PARK } from '../config'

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
      stroke: new Stroke({ color: '#fff', width: 2 })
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

onMounted(() => {
  map = new Map({
    target: el.value,
    layers: [poiLayer],
    controls: defaultControls().extend([new ScaleLine()]),
    view: new View({ center: fromLonLat(PARK.center), zoom: PARK.zoom, maxZoom: 20 })
  })
  buildBasemap(store.basemap)

  map.on('singleclick', (evt) => {
    const f = map.forEachFeatureAtPixel(evt.pixel, (feat) => feat, { layerFilter: (l) => l === poiLayer })
    store.select(f ? f.get('id') : null)
  })
  map.on('pointermove', (evt) => {
    store.cursor = toLonLat(evt.coordinate)
    map.getTargetElement().style.cursor = map.hasFeatureAtPixel(evt.pixel, { layerFilter: (l) => l === poiLayer }) ? 'pointer' : ''
  })

  map.getViewport().addEventListener('pointerleave', () => (store.cursor = null))
  emit('ready', map)
})

watch(() => store.basemap, (key) => map && buildBasemap(key))
watch(() => store.selectedId, () => poiLayer.changed())
watch(
  () => store.poi,
  (fc) => {
    poiSource.clear()
    if (fc) poiSource.addFeatures(new GeoJSON().readFeatures(fc, { featureProjection: 'EPSG:3857' }))
  },
  { immediate: true }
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
