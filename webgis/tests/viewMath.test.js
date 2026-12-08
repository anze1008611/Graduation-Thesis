import { describe, it, expect } from 'vitest'
import {
  mercatorResToGround,
  groundToMercatorRes,
  groundResToDistance,
  distanceToGroundRes,
  rotationToHeading,
  headingToRotation
} from '../src/sync/viewMath'

const LAT = 24.443 // 研究区纬度
const FOVY = (60 * Math.PI) / 180

describe('二三维比例换算', () => {
  it('赤道处墨卡托分辨率等于地面分辨率', () => {
    expect(mercatorResToGround(2, 0)).toBeCloseTo(2, 12)
  })

  it('研究区纬度处墨卡托有 1/cos φ 的变形', () => {
    expect(mercatorResToGround(1, LAT)).toBeCloseTo(Math.cos((LAT * Math.PI) / 180), 12)
  })

  it('分辨率 → 视距 → 分辨率 往返一致', () => {
    for (const res of [0.1, 1, 2.39, 50, 1000]) {
      const ground = mercatorResToGround(res, LAT)
      const d = groundResToDistance(ground, 800, FOVY)
      expect(groundToMercatorRes(distanceToGroundRes(d, 800, FOVY), LAT)).toBeCloseTo(res, 9)
    }
  })

  it('视距符合几何关系：画面竖直方向覆盖 2·d·tan(fovy/2)', () => {
    // 60° 视场、1000 m 视距时，竖直方向覆盖约 1154.7 m
    const ground = distanceToGroundRes(1000, 1000, FOVY)
    expect(ground * 1000).toBeCloseTo(2 * 1000 * Math.tan(FOVY / 2), 6)
  })

  it('二维旋转与三维方位角方向相反、往返一致', () => {
    expect(rotationToHeading(0.3)).toBeCloseTo(-0.3)
    expect(headingToRotation(rotationToHeading(1.2))).toBeCloseTo(1.2)
  })
})
