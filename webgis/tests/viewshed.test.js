import { describe, it, expect } from 'vitest'
import { viewshed, lineOfSight, curvatureDrop, visiblePoints, viewshedRGBA } from '../src/analysis/viewshed'

const M = (6371008.8 * Math.PI) / 180 // 每度纬度的米数；在赤道附近经度同样适用
const flat = () => 100

describe('通视判断', () => {
  it('平地上近处互相可见', () => {
    expect(lineOfSight(flat, { lon: 0, lat: 0, h: 101.6 }, { lon: 200 / M, lat: 0, h: 100 })).toBe(true)
  })
  it('中间一道 20 m 高墙挡住视线，站上墙顶则可见', () => {
    const wall = (lon) => (Math.abs(lon * M - 100) < 15 ? 120 : 100)
    const target = { lon: 200 / M, lat: 0, h: 100 }
    expect(lineOfSight(wall, { lon: 0, lat: 0, h: 101.6 }, target, 5)).toBe(false)
    expect(lineOfSight(wall, { lon: 0, lat: 0, h: 150 }, target, 5)).toBe(true)
  })
  it('地球曲率改正：10 km 处约下沉 6.8 m', () => {
    expect(curvatureDrop(10000)).toBeCloseTo(6.83, 1)
  })
})

describe('可视域', () => {
  it('平地全部可见，面积约等于圆面积', () => {
    const vs = viewshed(flat, { lon: 0, lat: 0 }, { radius: 300, cell: 10 })
    expect(vs.ratio).toBe(1)
    expect(vs.totalArea).toBeGreaterThan(Math.PI * 300 * 300 * 0.97)
    expect(vs.totalArea).toBeLessThan(Math.PI * 300 * 300 * 1.03)
    expect(vs.cols).toBe(61)
  })
  it('东侧墙后的区域不可见，西侧可见', () => {
    const wall = (lon) => (lon * M > 80 && lon * M < 110 ? 140 : 100)
    const vs = viewshed(wall, { lon: 0, lat: 0 }, { radius: 300, cell: 10, step: 5 })
    const at = (dx, dy) => vs.data[(30 - dy / 10) * vs.cols + (30 + dx / 10)]
    expect(at(-200, 0)).toBe(2) // 西侧
    expect(at(200, 0)).toBe(1) // 墙后
    expect(at(0, 250)).toBe(2) // 北侧
    expect(vs.ratio).toBeGreaterThan(0.5)
    expect(vs.ratio).toBeLessThan(1)
  })
  it('景点可见性与着色', () => {
    const wall = (lon) => (lon * M > 80 && lon * M < 110 ? 140 : 100)
    const pts = visiblePoints(wall, { lon: 0, lat: 0 }, [{ id: 'w', lon: -150 / M, lat: 0 }, { id: 'e', lon: 200 / M, lat: 0 }], { step: 5 })
    expect(pts.map((p) => p.visible)).toEqual([true, false])
    const vs = viewshed(wall, { lon: 0, lat: 0 }, { radius: 50, cell: 10 })
    const rgba = viewshedRGBA(vs)
    expect(rgba.length).toBe(vs.cols * vs.rows * 4)
    expect(rgba[3]).toBe(0) // 角上在圆外，透明
  })
})
