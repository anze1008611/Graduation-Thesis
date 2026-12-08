import { describe, it, expect } from 'vitest'
import { distance, lineLength, densify, profile, profileStats, toblerSpeed, gradeClass, analyzeRoute, gradeToDeg } from '../src/analysis/slope'

// 赤道附近 0.001° ≈ 111.2 m
const M_PER_DEG = (6371008.8 * Math.PI) / 180

describe('距离与加密', () => {
  it('经差 0.001° 在赤道约 111 m，在纬度 60° 减半', () => {
    expect(distance([0, 0], [0.001, 0])).toBeCloseTo(M_PER_DEG * 0.001, 3)
    expect(distance([0, 60], [0.001, 60])).toBeCloseTo(M_PER_DEG * 0.0005, 2)
  })
  it('加密后保留端点，累计距离等于折线长度', () => {
    const line = [[0, 0], [0.001, 0], [0.001, 0.001]]
    const pts = densify(line, 10)
    expect(pts[0]).toMatchObject({ lon: 0, lat: 0, d: 0 })
    expect(pts.at(-1).d).toBeCloseTo(lineLength(line), 6)
    for (let i = 1; i < pts.length; i++) expect(pts[i].d - pts[i - 1].d).toBeLessThanOrEqual(10 + 1e-9)
  })
})

describe('剖面统计', () => {
  // 东西向 200 m 直线，高程随经度线性升高，坡度 25%
  const L = 200
  const line = [[0, 0], [L / M_PER_DEG, 0]]
  const ramp = (lon) => 100 + lon * M_PER_DEG * 0.25

  it('均匀斜坡：高差、平均坡度、最大坡度一致', () => {
    const s = profileStats(profile(line, ramp, 5))
    expect(s.length).toBeCloseTo(L, 6)
    expect(s.dh).toBeCloseTo(50, 6)
    expect(s.ascent).toBeCloseTo(50, 6)
    expect(s.descent).toBeCloseTo(0, 6)
    expect(s.grade).toBeCloseTo(25, 6)
    expect(s.maxGrade).toBeCloseTo(25, 6)
    expect(s.gradeDeg).toBeCloseTo(14.036, 2)
    expect(s.surface).toBeCloseTo(Math.hypot(200, 50), 6)
    expect(s.steepLength).toBeCloseTo(200, 6) // 25% ≥ 18%，全程算陡坡
  })
  it('先上后下：高差为 0 但累计爬升不为 0', () => {
    const hill = (lon) => 100 + 30 * Math.sin((Math.PI * lon * M_PER_DEG) / L)
    const s = profileStats(profile(line, hill, 2))
    expect(s.dh).toBeCloseTo(0, 6)
    expect(s.ascent).toBeCloseTo(30, 1)
    expect(s.descent).toBeCloseTo(30, 1)
    expect(s.maxGrade).toBeGreaterThan(40) // 两端最陡约 47%
  })
  it('Tobler：平地约 5 km/h，下坡 5% 最快 6 km/h', () => {
    expect(toblerSpeed(0)).toBeCloseTo(5.04, 2)
    expect(toblerSpeed(-0.05)).toBe(6)
    expect(toblerSpeed(0.4)).toBeLessThan(1.3)
  })
  it('坡度分级与角度换算', () => {
    expect(gradeClass(5).label).toMatch('平缓')
    expect(gradeClass(-20).label).toMatch('陡 18')
    expect(gradeClass(40).label).toMatch('很陡')
    expect(gradeToDeg(100)).toBeCloseTo(45, 9)
  })
})

describe('路线拼接', () => {
  it('首尾相接的两段：距离连续、重合点不重复', () => {
    const a = { id: 'a', name: 'A', coords: [[0, 0], [0.001, 0]] }
    const b = { id: 'b', name: 'B', coords: [[0.001, 0], [0.002, 0]] }
    const flat = () => 50
    const r = analyzeRoute([a, b], flat, 10)
    expect(r.parts[1].start).toBeCloseTo(r.parts[0].stats.length, 6)
    expect(r.stats.length).toBeCloseTo(M_PER_DEG * 0.002, 3)
    const ds = r.profile.map((p) => p.d)
    expect(new Set(ds).size).toBe(ds.length)
    expect(r.profile.at(-1).seg).toBe('b')
  })
})
