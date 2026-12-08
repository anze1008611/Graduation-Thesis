import { defineStore } from 'pinia'
import { DATA_URL } from '../config'

export const useMapStore = defineStore('map', {
  state: () => ({
    /** 显示模式：split 分屏 / 2d 仅二维 / 3d 仅三维 */
    mode: 'split',
    /** 当前由哪个视图主导同步（用户最近操作的那个） */
    active: '2d',
    /** 底图：vec 矢量 / img 影像 */
    basemap: 'img',
    /** 景点与设施（GeoJSON FeatureCollection） */
    poi: null,
    /** 当前选中要素 id，二三维共享 */
    selectedId: null,
    /** 最近一次同步后的视图状态，供状态栏显示 */
    viewState: null,
    /** 鼠标在二维地图上的经纬度，用于读取坐标 */
    cursor: null,
    /** 底图瓦片加载失败次数（用于提示网络/代理问题） */
    tileErrors: 0,
    /** 最近一次在二维空白处点击的经纬度（已复制到剪贴板） */
    picked: null,
    /** 是否处于点位编辑模式（可拖动景点） */
    editing: false,
    /** 本地 DEM 是否已加载（加载后属性面板显示高程） */
    demLoaded: false,
    /** 地形垂直夸张倍数 */
    exaggeration: 1
  }),
  getters: {
    selectedFeature(state) {
      return state.poi?.features.find((f) => f.properties.id === state.selectedId) ?? null
    }
  },
  actions: {
    async loadPoi() {
      if (this.poi) return
      const res = await fetch(DATA_URL.poi)
      if (!res.ok) throw new Error(`加载景点数据失败：${res.status}`)
      this.poi = await res.json()
    },
    /** 修改某个景点的经纬度（换成新对象，二三维视图都会刷新） */
    movePoi(id, lon, lat) {
      const round = (v) => Math.round(v * 1e6) / 1e6
      this.poi = {
        ...this.poi,
        features: this.poi.features.map((f) =>
          f.properties.id === id
            ? { ...f, geometry: { type: 'Point', coordinates: [round(lon), round(lat)] } }
            : f
        )
      }
    },
    /** 把当前景点导出为 poi.geojson 文件下载 */
    exportPoi() {
      const blob = new Blob([JSON.stringify(this.poi, null, 2) + '\n'], { type: 'application/geo+json' })
      const a = document.createElement('a')
      a.href = URL.createObjectURL(blob)
      a.download = 'poi.geojson'
      a.click()
      URL.revokeObjectURL(a.href)
    },
    select(id) {
      this.selectedId = id ?? null
    }
  }
})
