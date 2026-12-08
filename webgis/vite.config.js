import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import { viteStaticCopy } from 'vite-plugin-static-copy'

// Cesium 运行时需要的静态资源（Web Worker、第三方库、图标、控件样式）
// 构建时复制到 dist/cesium/，开发时由插件直接提供。
const cesiumSource = 'node_modules/cesium/Build/Cesium'

export default defineConfig({
  plugins: [
    vue(),
    viteStaticCopy({
      targets: ['Workers', 'ThirdParty', 'Assets', 'Widgets'].map((dir) => ({
        src: `${cesiumSource}/${dir}`,
        dest: 'cesium',
        rename: { stripBase: 4 } // 去掉 node_modules/cesium/Build/Cesium/ 前缀
      }))
    })
  ],
  server: {
    host: true,
    port: 5173,
    // 后端 FastAPI（server/）：路径规划等接口
    proxy: { '/api': 'http://127.0.0.1:8000' }
  },
  build: { chunkSizeWarningLimit: 6000 }
})
