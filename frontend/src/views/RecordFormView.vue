<script setup lang="ts">
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { apiRequest } from '../api'

const router = useRouter()
const cnic = ref('')
const guestName = ref('')
const roomNumber = ref('')
const hours = ref(24)
const error = ref('')

async function onSubmit() {
  error.value = ''
  try {
    await apiRequest('/api/v1/records', {
      method: 'POST',
      body: JSON.stringify({
        cnic: cnic.value.trim(),
        guest_name: guestName.value.trim(),
        room_number: roomNumber.value.trim(),
        hours: Number(hours.value),
      }),
    })
    router.push('/records')
  } catch (err) {
    error.value = err instanceof Error ? err.message : 'Failed to save record'
  }
}
</script>

<template>
  <section>
    <h2>New Check-In / Pass Record</h2>
    <form @submit.prevent="onSubmit">
      <div>
        <label>CNIC</label><br />
        <input v-model="cnic" type="text" required />
      </div>
      <div>
        <label>Guest Name</label><br />
        <input v-model="guestName" type="text" required />
      </div>
      <div>
        <label>Room Number</label><br />
        <input v-model="roomNumber" type="text" required />
      </div>
      <div>
        <label>Duration (hours)</label><br />
        <input v-model.number="hours" type="number" min="1" required />
      </div>
      <button type="submit">Save Record</button>
    </form>
    <p v-if="error">{{ error }}</p>
  </section>
</template>
