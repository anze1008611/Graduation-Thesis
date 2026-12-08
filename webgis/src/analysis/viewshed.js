// 可视域分析（纯函数，不依赖地图引擎）。
//
// 方法：在观察点周围半径 radius 的范围内铺一张规则格网（cell 米一格），对每个格网中心目标点，
// 从观察点（地面高 + 眼高）向目标点连一条视线，沿视线每 step 米在 DEM 上插值地面高程，
// 若视线途经的地面都低于视线，则目标点可见（R3 逐点视线算法）。
// 实现上等价地比较“仰角正切”：目标点可见 ⇔ 目标点的仰角正切 ≥ 视线途中各点的最大仰角正切。
// 距离较远时考虑地球曲率与大气折光：高程改正 Δh = −(1 − k)·d² / (2R)，k 为折光系数（取 0.13）。

import { distance } from './slope.js'

const R = 6371008.8
const M_PER_DEG_LAT = (R * Math.PI) / 180

/** 地球曲率与折光改正（米），远处地物“下沉”的量 */
export const curvatureDrop = (d, k = 0.13) => ((1 - k) * d * d) / (2 * R)

/**
 * 判断从观察点到目标点是否通视。
 * @param heightAt (lon, lat) => 地面高程
 * @param from {lon, lat, h}  观察点（h 为眼睛高程，已含眼高）
 * @param to   {lon, lat, h}  目标点（h 为目标高程，一般为地面高 + 目标高）
 */
export function lineOfSight(heightAt, from, to, step = 10) {
  const D = distance([from.lon, from.lat], [to.lon, to.lat])
  if (D < 1e-6) return true
  const target = (to.h - curvatureDrop(D) - from.h) / D
  const n = Math.floor(D / step)
  for (let i = 1; i < n; i++) {
    const t = (i * step) / D
    const d = i * step
    const h = heightAt(from.lon + (to.lon - from.lon) * t, from.lat + (to.lat - from.lat) * t)
    if ((h - curvatureDrop(d) - from.h) / d > target) return false
  }
  return true
}

/**
 * 可视域。
 * @param heightAt (lon, lat) => 地面高程（米）
 * @param observer {lon, lat}
 * @param opts.eye     观察者眼高（米），默认 1.6
 * @param opts.target  目标高度（米），默认 0，即看到地面
 * @param opts.radius  分析半径（米）
 * @param opts.cell    结果格网大小（米）
 * @param opts.step    视线采样步长（米）
 * @returns {{ west, south, east, north, cols, rows, cell, data: Uint8Array, eyeH, visibleArea, totalArea, ratio }}
 *   data 按行存储（北行在前）：0 范围外，1 不可见，2 可见
 */
export function viewshed(heightAt, observer, { eye = 1.6, target = 0, radius = 1500, cell = 20, step = 10 } = {}) {
  const { lon, lat } = observer
  const mPerDegLon = M_PER_DEG_LAT * Math.cos((lat * Math.PI) / 180)
  const half = Math.ceil(radius / cell)
  const cols = 2 * half + 1
  const rows = cols
  const dLon = cell / mPerDegLon
  const dLat = cell / M_PER_DEG_LAT
  const eyeH = heightAt(lon, lat) + eye
  const from = { lon, lat, h: eyeH }
  const data = new Uint8Array(cols * rows)
  let visible = 0, total = 0

  for (let r = 0; r < rows; r++) {
    const dy = (half - r) * cell // 北行在前
    for (let c = 0; c < cols; c++) {
      const dx = (c - half) * cell
      if (dx * dx + dy * dy > radius * radius) continue
      total++
      const tLon = lon + (c - half) * dLon
      const tLat = lat + (half - r) * dLat
      const to = { lon: tLon, lat: tLat, h: heightAt(tLon, tLat) + target }
      const ok = lineOfSight(heightAt, from, to, step)
      data[r * cols + c] = ok ? 2 : 1
      if (ok) visible++
    }
  }
  const cellArea = cell * cell
  return {
    west: lon - (half + 0.5) * dLon,
    east: lon + (half + 0.5) * dLon,
    south: lat - (half + 0.5) * dLat,
    north: lat + (half + 0.5) * dLat,
    cols,
    rows,
    cell,
    data,
    eyeH,
    visibleArea: visible * cellArea,
    totalArea: total * cellArea,
    ratio: total ? visible / total : 0
  }
}

/** 判断若干点（如景点）是否在观察点视线内 */
export function visiblePoints(heightAt, observer, points, { eye = 1.6, target = 1.6, step = 10 } = {}) {
  const from = { ...observer, h: heightAt(observer.lon, observer.lat) + eye }
  return points.map((p) => ({
    ...p,
    distance: distance([observer.lon, observer.lat], [p.lon, p.lat]),
    visible: lineOfSight(heightAt, from, { lon: p.lon, lat: p.lat, h: heightAt(p.lon, p.lat) + target }, step)
  }))
}

/**
 * 把结果画成 RGBA 图像（可见绿色、不可见红色、范围外透明），供 OpenLayers ImageStatic 与 Cesium 贴图使用。
 * 返回 ImageData 尺寸的 Uint8ClampedArray。
 */
export function viewshedRGBA(vs, { visible = [47, 158, 68, 150], hidden = [201, 42, 42, 110] } = {}) {
  const out = new Uint8ClampedArray(vs.cols * vs.rows * 4)
  for (let i = 0; i < vs.data.length; i++) {
    const v = vs.data[i]
    if (!v) continue
    out.set(v === 2 ? visible : hidden, i * 4)
  }
  return out
}
