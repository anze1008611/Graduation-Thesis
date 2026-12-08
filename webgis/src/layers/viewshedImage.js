// 把可视域结果画到 canvas 上，二维（ImageStatic）和三维（SingleTileImageryProvider）共用
import { viewshedRGBA } from '../analysis/viewshed'

export function viewshedCanvas(vs) {
  const canvas = document.createElement('canvas')
  canvas.width = vs.cols
  canvas.height = vs.rows
  const ctx = canvas.getContext('2d')
  ctx.putImageData(new ImageData(viewshedRGBA(vs), vs.cols, vs.rows), 0, 0)
  return canvas
}
