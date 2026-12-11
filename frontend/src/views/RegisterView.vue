<script setup lang="ts">
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { apiRequest } from '../api'

const router = useRouter()
const name = ref('')
const email = ref('')
const password = ref('')
const error = ref('')
const message = ref('')

async function onSubmit() {
  error.value = ''
  message.value = ''
  try {
    await apiRequest('/api/v1/auth/register', {
      method: 'POST',
      body: JSON.stringify({
        full_name: name.value.trim(),
        email: email.value.trim(),
        password: password.value,
      }),
    })
    message.value = 'Registered successfully. Redirecting to login...'
    setTimeout(() => router.push('/login'), 800)
  } catch (err) {
    error.value = err instanceof Error ? err.message : 'Registration failed'
  }
}
</script>

<template>
  <section>
    <h2>Register</h2>
    <form @submit.prevent="onSubmit">
      <div>
        <label>Full Name</label><br />
        <input v-model="name" type="text" required />
      </div>
      <div>
        <label>Email</label><br />
        <input v-model="email" type="email" required />
      </div>
      <div>
        <label>Password</label><br />
        <input v-model="password" type="password" required />
      </div>
      <button type="submit">Register</button>
    </form>
    <p v-if="message">{{ message }}</p>
    <p v-if="error">{{ error }}</p>
  </section>
</template>
