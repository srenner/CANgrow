import Crops from '@/pages/Crops.vue'
import CropDetail from '@/pages/CropDetail.vue'
import Dashboard from '@/pages/Dashboard.vue'
import EnvironmentDetail from '@/pages/EnvironmentDetail.vue'
import Environments from '@/pages/Environments.vue'
import Nodes from '@/pages/Nodes.vue'
import PlantDetail from '@/pages/PlantDetail.vue'
import { createRouter, createWebHistory } from 'vue-router'

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes: [
    {
      path: '/',
      name: 'Dashboard',
      component: Dashboard
    },
    {
      path: '/environments',
      name: 'Environments',
      component: Environments
    },
    {
      path: '/environment/:id',
      name: 'Environment Detail',
      component: EnvironmentDetail
    },
    {
      path: '/plant/:id',
      name: 'Plant Detail',
      component: PlantDetail
    },
    {
      path: '/crops',
      name: 'Crops',
      component: Crops
    },
    {
      path: '/crop/:id',
      name: 'Crop Detail',
      component: CropDetail
    },
    {
      path: '/nodes',
      name: 'Nodes',
      component: Nodes
    }
  ],
})

export default router
