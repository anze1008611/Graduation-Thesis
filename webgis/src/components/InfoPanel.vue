<script setup>
import { computed } from 'vue'
import { useMapStore } from '../stores/map'
import { getDem } from '../terrain/demStore'

const store = useMapStore()

// DEM 高程：椭球高减去大地水准面差距，得到近似海拔（EGM2008 正常高）
const elevation = computed(() => {
  const f = store.selectedFeature
  const dem = store.demLoaded && getDem()
  if (!f || !dem) return null
  const [lon, lat] = f.geometry.coordinates
  return dem.sample(lon, lat) - (dem.meta.geoid_N_m?.mean ?? 0)
})
</script>

<template>
  <aside v-if="store.selectedFeature" class="panel">
    <header>
      <strong>{{ store.selectedFeature.properties.name }}</strong>
      <button title="关闭" @click="store.select(null)">×</button>
    </header>
    <dl>
      <dt>类型</dt><dd>{{ store.selectedFeature.properties.type }}</dd>
      <dt>经纬度</dt>
      <dd>{{ store.selectedFeature.geometry.coordinates.map((v) => v.toFixed(5)).join(', ') }}</dd>
      <template v-if="elevation !== null">
        <dt>高程</dt>
        <dd>约 {{ elevation.toFixed(1) }} m <small>（Copernicus 30 m DSM，含植被和建筑高度）</small></dd>
      </template>
      <dt>说明</dt><dd>{{ store.selectedFeature.properties.desc }}</dd>
    </dl>
  </aside>
</template>

<style scoped>
.panel {
  position: absolute; top: 12px; right: 12px; z-index: 10; width: 260px;
  background: #fff; border-radius: 6px; box-shadow: 0 2px 12px rgba(0,0,0,.18);
}
header {
  display: flex; justify-content: space-between; align-items: center;
  padding: 8px 12px; border-bottom: 1px solid #e9ecef;
}
header button { border: none; background: none; font-size: 18px; line-height: 1; color: #868e96; }
dl { display: grid; grid-template-columns: 56px 1fr; gap: 6px 8px; margin: 0; padding: 10px 12px; }
dt { color: #868e96; }
dd { margin: 0; }
small { color: #868e96; }
</style>
