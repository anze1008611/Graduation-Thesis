<script setup>
// 地形剖面面板：显示用户所画折线的高程剖面与统计
import { computed } from 'vue'
import { useMapStore } from '../stores/map'
import ProfileChart from './ProfileChart.vue'

const store = useMapStore()
const res = computed(() => store.profileResult)
const s = computed(() => res.value?.stats)

// 示例：东西向穿过山顶（从山脚街道经天梯、广场到东侧山体）
function example() {
  store.profileLine = [[114.9345, 24.4448], [114.9465, 24.4448]]
}
</script>

<template>
  <aside class="tool-panel">
    <header>
      <strong>地形剖面</strong>
      <button title="关闭" @click="store.analysis = null">×</button>
    </header>
    <div class="body">
      <p class="hint">
        在二维地图上单击逐点画线，双击结束；重新单击即重画。
        <button class="link" @click="example">示例：东西向过山顶</button>
        <button v-if="store.profileLine" class="link" @click="store.profileLine = null">清除</button>
      </p>
      <template v-if="s">
        <dl>
          <dt>水平长度</dt><dd>{{ Math.round(s.length) }} m（沿地表 {{ Math.round(s.surface) }} m）</dd>
          <dt>高程范围</dt><dd>{{ s.hMin.toFixed(1) }} – {{ s.hMax.toFixed(1) }} m，起点 {{ s.hStart.toFixed(1) }}，终点 {{ s.hEnd.toFixed(1) }}</dd>
          <dt>爬升/下降</dt><dd>{{ Math.round(s.ascent) }} / {{ Math.round(s.descent) }} m</dd>
          <dt>坡度</dt><dd>平均 {{ s.grade.toFixed(1) }}%，最大 {{ s.maxGrade.toFixed(1) }}%（{{ s.maxGradeDeg.toFixed(1) }}°，30 m 窗口）</dd>
        </dl>
        <ProfileChart :routes="[res]" />
      </template>
      <p v-else-if="!store.demLoaded" class="muted">正在加载 DEM…</p>
      <p class="note">高程取自 Copernicus 30 m DSM（含树冠和建筑高度），每 5 m 双线性插值采样。</p>
    </div>
  </aside>
</template>

<style scoped>
@import './toolPanel.css';
.link { border: none; background: none; color: #1971c2; padding: 0 4px; font-size: 12px; cursor: pointer; }
</style>
