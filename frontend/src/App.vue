<script setup lang="ts">
import { onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { fetchCurrentUser, type CurrentUser } from './api'

const route = useRoute()
const user = ref<CurrentUser | null>(null)

async function refreshUser() {
  user.value = await fetchCurrentUser()
}

onMounted(refreshUser)
watch(() => route.fullPath, refreshUser)
</script>

<template>
  <header>
    <nav style="display: flex; gap: 12px; flex-wrap: wrap;">
      <RouterLink to="/register">Register</RouterLink>
      <RouterLink to="/login">Login</RouterLink>
      <RouterLink to="/change-password">Change Password</RouterLink>
      <RouterLink to="/records/new">New Record</RouterLink>
      <RouterLink to="/records">Records</RouterLink>
    </nav>
    <p>
      Current user:
      <strong v-if="user">{{ user.email || user.username }} ({{ user.role || 'user' }})</strong>
      <span v-else>Guest (not signed in)</span>
    </p>
  </header>
  <main>
    <RouterView />
  </main>
</template>
