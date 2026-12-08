// 全局配置。坐标统一用 WGS84 经纬度（EPSG:4326），二维地图内部为 Web 墨卡托（EPSG:3857）。

export const PARK = {
  name: '和平县阳明公园',
  // TODO: 研究区中心为近似值（和平县城附近），拿到天地图 Key 后在影像上校准公园实际位置。
  center: [114.9400, 24.4430],
  zoom: 16
}

const env = import.meta.env

export const TDT_KEY = env.VITE_TDT_KEY || ''
export const CESIUM_ION_TOKEN = env.VITE_CESIUM_ION_TOKEN || ''
export const TERRAIN_URL = env.VITE_TERRAIN_URL || ''

export const DATA_URL = {
  poi: `${env.BASE_URL}data/poi.geojson`
}
