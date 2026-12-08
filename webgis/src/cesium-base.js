// 必须在导入 cesium 之前执行：告诉 Cesium 去哪里加载 Workers、Assets 等静态资源（见 vite.config.js）。
window.CESIUM_BASE_URL = `${import.meta.env.BASE_URL}cesium/`
