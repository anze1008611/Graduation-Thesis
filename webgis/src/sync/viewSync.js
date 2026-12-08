// 二三维视图同步：用户正在操作哪个视图，就以哪个视图为准驱动另一个。
// 用“当前操作的视图”判定方向，避免两个视图互相触发造成抖动或死循环。

import { toLonLat, fromLonLat } from 'ol/proj'
import * as Cesium from 'cesium'
import {
  mercatorResToGround,
  groundToMercatorRes,
  groundResToDistance,
  distanceToGroundRes,
  rotationToHeading,
  headingToRotation
} from './viewMath'

/**
 * @param {object} opts
 * @param {import('ol/Map').default} opts.map      OpenLayers 地图
 * @param {Cesium.Viewer} opts.viewer              Cesium Viewer
 * @param {() => '2d'|'3d'} opts.getActive         当前由哪个视图主导
 * @param {(state: object) => void} [opts.onState] 每次同步后回调视图状态（中心、高度等）
 * @param {(lon: number, lat: number) => number|undefined} [opts.groundHeight] 查询地表椭球高（米）
 * @returns {{ push2Dto3D: Function, push3Dto2D: Function, destroy: Function }}
 */
export function setupViewSync({ map, viewer, getActive, onState, groundHeight }) {
  const view = map.getView()
  const scene = viewer.scene
  const camera = viewer.camera

  function canvasHeight() {
    return scene.canvas.clientHeight || scene.canvas.height || 1
  }

  /** 二维 → 三维：保持三维当前俯仰角，只改中心、距离和方位 */
  function push2Dto3D() {
    const center = view.getCenter()
    const resolution = view.getResolution()
    if (!center || !resolution) return
    const [lon, lat] = toLonLat(center)
    const groundRes = mercatorResToGround(resolution, lat)
    const distance = groundResToDistance(groundRes, canvasHeight(), camera.frustum.fovy)
    const heading = rotationToHeading(view.getRotation())
    const pitch = Number.isFinite(camera.pitch) ? camera.pitch : -Cesium.Math.PI_OVER_TWO
    // 有地形时把视点放在地表上，否则山顶附近会出现几百米的高度偏差
    // 优先用 DEM 直接查询（不依赖瓦片是否已加载），再乘以地形夸张倍数
    const h = groundHeight?.(lon, lat) ?? scene.globe.getHeight(Cesium.Cartographic.fromDegrees(lon, lat)) ?? 0
    const ground = h * (scene.verticalExaggeration ?? 1)
    const target = Cesium.Cartesian3.fromDegrees(lon, lat, ground)
    camera.lookAt(target, new Cesium.HeadingPitchRange(heading, pitch, distance))
    camera.lookAtTransform(Cesium.Matrix4.IDENTITY)
    onState?.({ lon, lat, distance, heading, pitch, source: '2d' })
  }

  /** 三维 → 二维：取画面中心对应的地面点作为二维中心 */
  function push3Dto2D() {
    const canvas = scene.canvas
    const screenCenter = new Cesium.Cartesian2(canvas.clientWidth / 2, canvas.clientHeight / 2)
    let target = scene.globe.pick(camera.getPickRay(screenCenter), scene)
    if (!target) target = camera.pickEllipsoid(screenCenter, scene.globe.ellipsoid)
    if (!target) return // 相机看向天空，无法确定中心，跳过
    const carto = Cesium.Cartographic.fromCartesian(target)
    const lon = Cesium.Math.toDegrees(carto.longitude)
    const lat = Cesium.Math.toDegrees(carto.latitude)
    const distance = Cesium.Cartesian3.distance(camera.positionWC, target)
    const groundRes = distanceToGroundRes(distance, canvasHeight(), camera.frustum.fovy)
    view.setCenter(fromLonLat([lon, lat]))
    view.setResolution(groundToMercatorRes(groundRes, lat))
    view.setRotation(headingToRotation(camera.heading))
    onState?.({ lon, lat, distance, heading: camera.heading, pitch: camera.pitch, source: '3d' })
  }

  // ---- 二维 → 三维 ----
  // 二维变化时只做标记，在 Cesium 每帧渲染之前（preRender）统一更新相机，
  // 这样三维画面总是用当帧最新的二维状态绘制，不会慢一帧。
  let dirty2D = false
  const keys = view.on(['change:center', 'change:resolution', 'change:rotation'], () => {
    if (getActive() !== '2d') return
    dirty2D = true
    scene.requestRender()
  })
  const removePreRender = scene.preRender.addEventListener(() => {
    if (!dirty2D) return
    dirty2D = false
    push2Dto3D()
  })

  // ---- 三维 → 二维 ----
  // 每帧渲染之后（postRender，此时惯性滑动等已经作用到相机上）比较相机姿态，
  // 只要有任何变化就立即更新二维并同步重绘，避免阈值造成的“一顿一顿”。
  let last = null
  const removePostRender = scene.postRender.addEventListener(() => {
    if (getActive() !== '3d') {
      last = null
      return
    }
    const p = camera.positionWC
    const sig = [p.x, p.y, p.z, camera.heading, camera.pitch, scene.canvas.clientHeight]
    if (last && sig.every((v, i) => Math.abs(v - last[i]) < 1e-6)) return
    last = sig
    push3Dto2D()
    map.renderSync()
  })

  return {
    push2Dto3D,
    push3Dto2D,
    destroy() {
      ;[].concat(keys).forEach((k) => view.un(k.type, k.listener))
      removePreRender()
      removePostRender()
    }
  }
}
