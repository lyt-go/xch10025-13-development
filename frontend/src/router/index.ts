import { createRouter, createWebHistory } from 'vue-router'

import Overview from '@/views/Overview.vue'
import CrossLinks from '@/views/CrossLinks.vue'
import WorkbenchView from '@/views/WorkbenchView.vue'
import CensusWorkflow from '@/views/CensusWorkflow.vue'
import AnnualRegionReview from '@/views/AnnualRegionReview.vue'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', name: 'overview', component: Overview },
    { path: '/cross-links', name: 'crossLinks', component: CrossLinks },
    { path: '/census-transect', name: 'censusTransect', component: CensusWorkflow },
    { path: '/annual-region-review', name: 'annualRegionReview', component: AnnualRegionReview },
    { path: '/:moduleKey', name: 'module', component: WorkbenchView, props: true },
  ],
})

export default router
