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
    tileErrors: 0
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
    select(id) {
      this.selectedId = id ?? null
    }
  }
})
