import './cesium-base'
import { createApp } from 'vue'
import { createPinia } from 'pinia'
import 'ol/ol.css'
import 'cesium/Build/Cesium/Widgets/widgets.css'
import './styles.css'
import App from './App.vue'

createApp(App).use(createPinia()).mount('#app')
