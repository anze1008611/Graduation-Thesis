// 本地 DEM 格网的读取与插值（纯函数，不依赖 Cesium，便于单元测试）。
// 数据由 data/scripts/make_terrain_grid.py 生成：public/terrain/dem.bin + dem.json。

/** 格网范围外向 0 高程平滑过渡的宽度（度），避免在格网边缘出现陡崖 */
export const FADE_DEG = 0.02

/**
 * @param {object} meta  dem.json 的内容
 * @param {Uint16Array} raw dem.bin 的内容
 * @returns {{ meta: object, sample: (lon: number, lat: number) => number, covers: Function }}
 */
export function createDemGrid(meta, raw) {
  const { west, east, south, north, cols, rows, offset } = meta
  if (raw.length !== cols * rows) throw new Error(`DEM 尺寸不符：${raw.length} ≠ ${cols}×${rows}`)
  const dx = (east - west) / cols
  const dy = (north - south) / rows

  const cell = (i, j) => raw[i * cols + j] / 10 - offset

  /** 格网内双线性插值，返回 WGS84 椭球高（米）。像元中心为采样点。 */
  function inner(lon, lat) {
    let x = (lon - west) / dx - 0.5
    let y = (north - lat) / dy - 0.5
    x = Math.min(Math.max(x, 0), cols - 1)
    y = Math.min(Math.max(y, 0), rows - 1)
    const j0 = Math.floor(x), i0 = Math.floor(y)
    const j1 = Math.min(j0 + 1, cols - 1), i1 = Math.min(i0 + 1, rows - 1)
    const fx = x - j0, fy = y - i0
    const top = cell(i0, j0) * (1 - fx) + cell(i0, j1) * fx
    const bottom = cell(i1, j0) * (1 - fx) + cell(i1, j1) * fx
    return top * (1 - fy) + bottom * fy
  }

  /** 任意位置的高程：格网内插值，格网外按距离线性衰减到 0 */
  function sample(lon, lat) {
    const ox = Math.max(west - lon, 0, lon - east)
    const oy = Math.max(south - lat, 0, lat - north)
    const d = Math.max(ox, oy)
    if (d >= FADE_DEG) return 0
    const h = inner(lon, lat)
    return d === 0 ? h : h * (1 - d / FADE_DEG)
  }

  /** 矩形（度）是否与“格网 + 过渡带”相交 */
  function covers(w, s, e, n) {
    return e > west - FADE_DEG && w < east + FADE_DEG && n > south - FADE_DEG && s < north + FADE_DEG
  }

  return { meta, sample, covers }
}

/** 从 public/terrain/ 加载格网 */
export async function loadDemGrid(baseUrl) {
  const [metaRes, binRes] = await Promise.all([fetch(`${baseUrl}dem.json`), fetch(`${baseUrl}dem.bin`)])
  if (!metaRes.ok || !binRes.ok) throw new Error('DEM 文件加载失败')
  const meta = await metaRes.json()
  const raw = new Uint16Array(await binRes.arrayBuffer())
  return createDemGrid(meta, raw)
}
