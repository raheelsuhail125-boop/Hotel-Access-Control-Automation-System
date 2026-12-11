import { createRouter, createWebHistory } from 'vue-router'
import RegisterView from '../views/RegisterView.vue'
import LoginView from '../views/LoginView.vue'
import ChangePasswordView from '../views/ChangePasswordView.vue'
import RecordFormView from '../views/RecordFormView.vue'
import RecordsListView from '../views/RecordsListView.vue'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', redirect: '/records' },
    { path: '/register', component: RegisterView },
    { path: '/login', component: LoginView },
    { path: '/change-password', component: ChangePasswordView },
    { path: '/records/new', component: RecordFormView },
    { path: '/records', component: RecordsListView },
  ],
})

export default router
