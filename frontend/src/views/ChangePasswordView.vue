<script setup lang="ts">
import { ref } from 'vue'
import { apiRequest } from '../api'

const currentPassword = ref('')
const newPassword = ref('')
const error = ref('')
const message = ref('')

async function onSubmit() {
  error.value = ''
  message.value = ''
  try {
    await apiRequest('/api/v1/auth/change-password', {
      method: 'POST',
      body: JSON.stringify({
        current_password: currentPassword.value,
        new_password: newPassword.value,
      }),
    })
    currentPassword.value = ''
    newPassword.value = ''
    message.value = 'Password updated.'
  } catch (err) {
    error.value = err instanceof Error ? err.message : 'Could not change password'
  }
}
</script>

<template>
  <section>
    <h2>Change Password</h2>
    <form @submit.prevent="onSubmit">
      <div>
        <label>Current Password</label><br />
        <input v-model="currentPassword" type="password" required />
      </div>
      <div>
        <label>New Password</label><br />
        <input v-model="newPassword" type="password" required />
      </div>
      <button type="submit">Update Password</button>
    </form>
    <p v-if="message">{{ message }}</p>
    <p v-if="error">{{ error }}</p>
  </section>
</template>
