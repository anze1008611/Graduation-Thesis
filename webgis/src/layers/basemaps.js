// 底图配置。优先使用天地图（球面墨卡托 _w 服务，CGCS2000，与 WGS84 视为一致，无偏移）；
// 未配置 Key 时退回 OpenStreetMap 矢量 / Esri 影像，保证开发阶段可用。
// 注意：不要用高德、百度底图，它们是 GCJ-02 / BD-09 加偏坐标，叠加实测数据会错位几百米。

import { TDT_KEY } from '../config'

function tdt(layer) {
  return (
    `https://t{s}.tianditu.gov.cn/${layer}_w/wmts?SERVICE=WMTS&REQUEST=GetTile&VERSION=1.0.0` +
    `&LAYER=${layer}&STYLE=default&TILEMATRIXSET=w&FORMAT=tiles` +
    `&TILEMATRIX={z}&TILEROW={y}&TILECOL={x}&tk=${TDT_KEY}`
  )
}

const TDT_SUBDOMAINS = ['0', '1', '2', '3', '4', '5', '6', '7']

/**
 * 每种底图由若干 XYZ 瓦片层叠加而成（底图 + 注记）。
 * url 使用 {s} 子域占位，二维、三维各自展开。
 */
export const BASEMAPS = TDT_KEY
  ? {
      vec: { label: '矢量', layers: [tdt('vec'), tdt('cva')], subdomains: TDT_SUBDOMAINS, maxZoom: 18, credit: '天地图' },
      img: { label: '影像', layers: [tdt('img'), tdt('cia')], subdomains: TDT_SUBDOMAINS, maxZoom: 18, credit: '天地图' }
    }
  : {
      vec: {
        label: '矢量',
        layers: ['https://tile.openstreetmap.org/{z}/{x}/{y}.png'],
        subdomains: [],
        maxZoom: 19,
        credit: '© OpenStreetMap contributors'
      },
      img: {
        label: '影像',
        layers: ['https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}'],
        subdomains: [],
        maxZoom: 19,
        credit: 'Esri World Imagery'
      }
    }

export const USING_TDT = Boolean(TDT_KEY)

/** 把 {s} 展开成 OpenLayers 认识的 URL 列表 */
export function expandUrls(url, subdomains) {
  return subdomains.length ? subdomains.map((s) => url.replace('{s}', s)) : [url]
}
