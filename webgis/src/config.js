// 全局配置。坐标统一用 WGS84 经纬度（EPSG:4326），二维地图内部为 Web 墨卡托（EPSG:3857）。

export const PARK = {
  name: '和平县阳明公园',
  // 取 4 个景点外接矩形的中心（据天地图影像标定，2026-12-08）
  center: [114.939246, 24.443382],
  zoom: 16,
  // 三维默认俯仰角（度）：-90 为垂直俯视，-50 左右能看出山体起伏
  pitch: -50
}

const env = import.meta.env

export const TDT_KEY = env.VITE_TDT_KEY || ''
export const CESIUM_ION_TOKEN = env.VITE_CESIUM_ION_TOKEN || ''
export const TERRAIN_URL = env.VITE_TERRAIN_URL || ''
// 后端接口地址。开发时 Vite 把 /api 代理到 http://127.0.0.1:8000（server/ 的 FastAPI）
export const API_URL = env.VITE_API_URL || '/api'

export const DATA_URL = {
  poi: `${env.BASE_URL}data/poi.geojson`,
  trails: `${env.BASE_URL}data/trails.geojson`,
  // 本地 DEM 格网（data/scripts/make_terrain_grid.py 生成）
  terrain: `${env.BASE_URL}terrain/`
}
