import { describe, it, expect } from 'vitest'
import { createDemGrid, FADE_DEG } from '../src/terrain/demGrid'

// 2×2 的小格网：范围 0~2°E、0~2°N，像元中心在 0.5 / 1.5
const meta = { west: 0, east: 2, south: 0, north: 2, cols: 2, rows: 2, offset: 100 }
const enc = (h) => Math.round((h + meta.offset) * 10)
// 北行在前：[西北, 东北, 西南, 东南]
const raw = new Uint16Array([enc(100), enc(200), enc(300), enc(400)])
const grid = createDemGrid(meta, raw)

describe('DEM 格网插值', () => {
  it('像元中心取原值', () => {
    expect(grid.sample(0.5, 1.5)).toBeCloseTo(100, 6)
    expect(grid.sample(1.5, 0.5)).toBeCloseTo(400, 6)
  })
  it('四个像元中心的正中为平均值', () => {
    expect(grid.sample(1, 1)).toBeCloseTo(250, 6)
  })
  it('格网外在过渡带内线性衰减，过渡带外为 0', () => {
    const edge = grid.sample(2, 1.5) // 东边缘
    expect(grid.sample(2 + FADE_DEG / 2, 1.5)).toBeCloseTo(edge / 2, 6)
    expect(grid.sample(2 + FADE_DEG, 1.5)).toBe(0)
    expect(grid.sample(50, 50)).toBe(0)
  })
  it('判断瓦片是否与格网相交', () => {
    expect(grid.covers(1, 1, 3, 3)).toBe(true)
    expect(grid.covers(10, 10, 11, 11)).toBe(false)
  })
  it('尺寸不符时报错', () => {
    expect(() => createDemGrid(meta, new Uint16Array(3))).toThrow()
  })
})
