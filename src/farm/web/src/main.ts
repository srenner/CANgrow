import { createApp } from 'vue'
import { createPinia } from 'pinia'
import App from './App.vue'
import './assets/main.css'
import router from './router'
import { client } from './api/client.gen'
import { API_HTTP_BASE } from './util/apiBase'

client.setConfig({ baseURL: API_HTTP_BASE })

const app = createApp(App)

app.use(createPinia())
app.use(router)

app.mount('#app')
