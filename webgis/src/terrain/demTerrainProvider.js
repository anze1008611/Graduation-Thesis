// 用本地 DEM 格网构造 Cesium 地形：每个地形瓦片由格网实时插值生成高度图。
// 适合研究区范围小（几十平方千米）的场景，无需额外的地形切片服务。

import * as Cesium from 'cesium'

const TILE_SIZE = 33 // 每块高度图 33×33 个采样点（相邻瓦片共用边界采样）

/** @param {ReturnType<import('./demGrid').createDemGrid>} grid */
export function createDemTerrainProvider(grid) {
  const tilingScheme = new Cesium.GeographicTilingScheme()
  const flat = new Float32Array(TILE_SIZE * TILE_SIZE) // 研究区外的瓦片全部为 0
  const toDeg = Cesium.Math.toDegrees

  return new Cesium.CustomHeightmapTerrainProvider({
    width: TILE_SIZE,
    height: TILE_SIZE,
    tilingScheme,
    credit: grid.meta.credit,
    callback(x, y, level) {
      const r = tilingScheme.tileXYToRectangle(x, y, level)
      const w = toDeg(r.west), e = toDeg(r.east), s = toDeg(r.south), n = toDeg(r.north)
      if (!grid.covers(w, s, e, n)) return flat
      const heights = new Float32Array(TILE_SIZE * TILE_SIZE)
      for (let i = 0; i < TILE_SIZE; i++) {
        const lat = n - ((n - s) * i) / (TILE_SIZE - 1)
        for (let j = 0; j < TILE_SIZE; j++) {
          const lon = w + ((e - w) * j) / (TILE_SIZE - 1)
          heights[i * TILE_SIZE + j] = grid.sample(lon, lat)
        }
      }
      return heights
    }
  })
}
