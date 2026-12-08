// 当前加载的 DEM 格网（非响应式单例），供视图同步、属性面板查询高程
let grid = null
export const setDem = (g) => (grid = g)
export const getDem = () => grid
