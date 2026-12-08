// 二维分辨率与三维相机高度之间的换算（纯函数，不依赖 OpenLayers / Cesium，便于单元测试）。
//
// 思路：让两个视图“每个屏幕像素对应的地面距离”相同。
//  - OpenLayers 的 resolution 是 EPSG:3857 投影坐标下每像素的米数，
//    墨卡托在纬度 φ 处有 1/cos φ 的长度变形，所以地面米/像素 = resolution × cos φ。
//  - Cesium 透视相机竖直视场角为 fovy，距地面距离 d 时，
//    画面竖直方向覆盖的地面长度 = 2·d·tan(fovy/2)，再除以画布高度得到地面米/像素。

const DEG = Math.PI / 180

/** EPSG:3857 分辨率 → 地面米/像素 */
export function mercatorResToGround(resolution, latDeg) {
  return resolution * Math.cos(latDeg * DEG)
}

/** 地面米/像素 → EPSG:3857 分辨率 */
export function groundToMercatorRes(groundRes, latDeg) {
  return groundRes / Math.cos(latDeg * DEG)
}

/** 地面米/像素 → 相机到视点的距离（米） */
export function groundResToDistance(groundRes, canvasHeight, fovy) {
  return (groundRes * canvasHeight) / 2 / Math.tan(fovy / 2)
}

/** 相机到视点的距离（米） → 地面米/像素 */
export function distanceToGroundRes(distance, canvasHeight, fovy) {
  return (2 * distance * Math.tan(fovy / 2)) / canvasHeight
}

/** OpenLayers rotation（弧度，逆时针为正） ↔ Cesium heading（弧度，顺时针为正） */
export const rotationToHeading = (rotation) => -rotation
export const headingToRotation = (heading) => -heading
