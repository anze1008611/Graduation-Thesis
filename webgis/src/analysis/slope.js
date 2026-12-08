// 顾及坡度的路径分析（纯函数，不依赖地图引擎，便于单元测试和论文说明）。
//
// 思路：把步道折线按固定步长加密，在 DEM 上逐点插值高程，得到“沿线距离—高程”剖面；
// 再由剖面计算长度、高差、累计爬升/下降、平均坡度、最大坡度，以及按 Tobler 徒步函数估计的用时。

const R = 6371008.8 // 地球平均半径（米）

/** 两点间地面距离（米）。研究区只有几百米，用等距圆柱近似即可，误差远小于 1‰ */
export function distance([lon1, lat1], [lon2, lat2]) {
  const toRad = Math.PI / 180
  const phi = ((lat1 + lat2) / 2) * toRad
  const dx = (lon2 - lon1) * toRad * Math.cos(phi)
  const dy = (lat2 - lat1) * toRad
  return R * Math.hypot(dx, dy)
}

/** 折线长度（米） */
export function lineLength(coords) {
  let L = 0
  for (let i = 1; i < coords.length; i++) L += distance(coords[i - 1], coords[i])
  return L
}

/**
 * 沿折线按步长 step（米）加密采样，保留所有原始折点。
 * @returns {{lon:number, lat:number, d:number}[]} d 为从起点起算的累计距离
 */
export function densify(coords, step = 5) {
  const out = []
  let d0 = 0
  for (let i = 1; i < coords.length; i++) {
    const a = coords[i - 1], b = coords[i]
    const len = distance(a, b)
    const n = Math.max(1, Math.ceil(len / step))
    for (let k = 0; k < n; k++) {
      const t = k / n
      out.push({ lon: a[0] + (b[0] - a[0]) * t, lat: a[1] + (b[1] - a[1]) * t, d: d0 + len * t })
    }
    d0 += len
  }
  const last = coords[coords.length - 1]
  if (last) out.push({ lon: last[0], lat: last[1], d: d0 })
  return out
}

/**
 * 高程剖面。
 * @param coords   折线坐标 [[lon, lat], ...]
 * @param heightAt (lon, lat) => 高程（米）
 * @returns {{lon, lat, d, h}[]}
 */
export function profile(coords, heightAt, step = 5) {
  return densify(coords, step).map((p) => ({ ...p, h: heightAt(p.lon, p.lat) }))
}

/** 坡度（百分比）换算为角度 */
export const gradeToDeg = (g) => (Math.atan(g / 100) * 180) / Math.PI

/**
 * Tobler 徒步函数：v = 6·e^(−3.5·|S + 0.05|) km/h，S 为坡度（高差/水平距离，上坡为正）。
 * 平地约 5 km/h，下坡 5% 时最快 6 km/h，坡度越陡越慢。
 */
export function toblerSpeed(slope) {
  return 6 * Math.exp(-3.5 * Math.abs(slope + 0.05))
}

/**
 * 把剖面按约 window 米切成小段，求每段平均坡度（%）。用于分段着色和统计陡坡长度。
 * @returns {{i:number, j:number, length:number, grade:number}[]} i、j 为剖面点下标
 */
export function gradeChunks(prof, window = 30) {
  const out = []
  let i = 0
  while (i < prof.length - 1) {
    let j = i + 1
    while (j < prof.length - 1 && prof[j].d - prof[i].d < window) j++
    const length = prof[j].d - prof[i].d
    out.push({ i, j, length, grade: length > 0 ? ((prof[j].h - prof[i].h) / length) * 100 : 0 })
    i = j
  }
  return out
}

/** 坡度 ≥ 18% 视为陡坡（《公园设计规范》GB 51192：园路纵坡超过 18% 宜设台阶） */
export const STEEP_GRADE = 18

/**
 * 由剖面计算统计量。
 * window：求最大坡度时的水平窗口（米）。DEM 为 30 m 格网，窗口取 30 m，避免把插值噪声当成陡坡。
 */
export function profileStats(prof, { window = 30 } = {}) {
  const n = prof.length
  if (n < 2) return null
  const length = prof[n - 1].d - prof[0].d
  let ascent = 0, descent = 0, surface = 0, minutes = 0
  let hMin = Infinity, hMax = -Infinity
  for (let i = 0; i < n; i++) {
    hMin = Math.min(hMin, prof[i].h)
    hMax = Math.max(hMax, prof[i].h)
    if (i === 0) continue
    const dd = prof[i].d - prof[i - 1].d
    const dh = prof[i].h - prof[i - 1].h
    if (dh > 0) ascent += dh
    else descent -= dh
    surface += Math.hypot(dd, dh)
    if (dd > 0) minutes += (dd / 1000 / toblerSpeed(dh / dd)) * 60
  }
  // 最大坡度：在 window 米的滑动窗口内取平均坡度的最大值（按绝对值）
  let maxGrade = 0
  let j = 0
  for (let i = 0; i < n; i++) {
    while (j < n && prof[j].d - prof[i].d < window) j++
    if (j >= n) {
      if (i === 0) maxGrade = Math.abs((prof[n - 1].h - prof[0].h) / length) * 100
      break
    }
    const g = Math.abs((prof[j].h - prof[i].h) / (prof[j].d - prof[i].d)) * 100
    if (g > maxGrade) maxGrade = g
  }
  const steepLength = gradeChunks(prof, window)
    .filter((c) => Math.abs(c.grade) >= STEEP_GRADE)
    .reduce((sum, c) => sum + c.length, 0)
  const dh = prof[n - 1].h - prof[0].h
  const grade = length > 0 ? (dh / length) * 100 : 0
  return {
    length, // 水平长度（米）
    surface, // 沿地表的斜距长度（米）
    hStart: prof[0].h,
    hEnd: prof[n - 1].h,
    hMin,
    hMax,
    dh, // 终点减起点的高差
    ascent, // 累计爬升
    descent, // 累计下降
    grade, // 平均坡度 %（高差 / 水平长度）
    gradeDeg: gradeToDeg(grade),
    maxGrade, // 最大坡度 %（30 m 窗口）
    maxGradeDeg: gradeToDeg(maxGrade),
    steepLength, // 坡度 ≥ 18% 的路段水平长度（30 m 分段统计）
    minutes // Tobler 估计用时（分钟）
  }
}

/** 坡度分级（%），用于线的分段着色和表格说明。参考《公园设计规范》GB 51192 对园路纵坡的要求 */
export const GRADE_CLASSES = [
  { max: 8, label: '平缓 <8%', color: '#2f9e44' },
  { max: 18, label: '较陡 8–18%', color: '#f59f00' },
  { max: 35, label: '陡 18–35%', color: '#e8590c' },
  { max: Infinity, label: '很陡 ≥35%', color: '#c92a2a' }
]

export function gradeClass(gradePercent) {
  const g = Math.abs(gradePercent)
  return GRADE_CLASSES.find((c) => g < c.max)
}

/**
 * 把一条路线（若干步道段首尾相接）的剖面拼成整体。
 * segments：[{ id, name, coords }]，按行进顺序排列，coords 已是行进方向。
 * 返回整条路线的剖面（d 连续累加）、各段统计与整体统计。
 */
export function analyzeRoute(segments, heightAt, step = 5) {
  const all = []
  const parts = []
  let offset = 0
  for (const seg of segments) {
    const prof = profile(seg.coords, heightAt, step)
    const stats = profileStats(prof)
    parts.push({ id: seg.id, name: seg.name, kind: seg.kind, start: offset, stats })
    prof.forEach((p, i) => {
      if (i === 0 && all.length) return // 相邻段首尾重合，去掉重复点
      all.push({ ...p, d: p.d + offset, seg: seg.id })
    })
    offset += stats ? stats.length : 0
  }
  return { profile: all, parts, stats: profileStats(all) }
}
