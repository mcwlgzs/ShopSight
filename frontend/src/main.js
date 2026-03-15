/**
 * ShopSight 应用入口文件
 * 创建 Vue 应用实例，挂载路由并渲染到 #app 根节点
 */
import { createApp } from 'vue'
import { createPinia } from 'pinia'
import App from './App.vue'
import router from './router'

const app = createApp(App)
app.use(createPinia())
app.use(router)
app.mount('#app')
