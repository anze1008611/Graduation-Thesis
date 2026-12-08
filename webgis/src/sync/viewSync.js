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
 * @returns {{ push2Dto3D: Function, push3Dto2D: Function, destroy: Function }}
 */
export function setupViewSync({ map, viewer, getActive, onState }) {
  const view = map.getView()
  const scene = viewer.scene
  const camera = viewer.camera
  let frame2D = 0
  let frame3D = 0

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
    const ground = scene.globe.getHeight(Cesium.Cartographic.fromDegrees(lon, lat)) ?? 0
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

  // 二维视图变化：合并到下一帧执行一次
  const on2DChange = () => {
    if (getActive() !== '2d' || frame2D) return
    frame2D = requestAnimationFrame(() => {
      frame2D = 0
      push2Dto3D()
    })
  }
  const keys = view.on(['change:center', 'change:resolution', 'change:rotation'], on2DChange)

  // 三维相机变化
  camera.percentageChanged = 0.001
  const remove3DListener = camera.changed.addEventListener(() => {
    if (getActive() !== '3d' || frame3D) return
    frame3D = requestAnimationFrame(() => {
      frame3D = 0
      push3Dto2D()
    })
  })

  return {
    push2Dto3D,
    push3Dto2D,
    destroy() {
      cancelAnimationFrame(frame2D)
      cancelAnimationFrame(frame3D)
      ;[].concat(keys).forEach((k) => view.un(k.type, k.listener))
      remove3DListener()
    }
  }
}
