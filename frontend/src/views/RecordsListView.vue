<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { apiRequest } from '../api'

interface PassRecord {
  id?: number | string
  cnic?: string
  guest_name?: string
  room_number?: string
  hours?: number
}

const records = ref<PassRecord[]>([])
const error = ref('')
const loading = ref(true)

async function loadRecords() {
  loading.value = true
  error.value = ''
  try {
    const data = await apiRequest<PassRecord[] | { records: PassRecord[] }>('/api/v1/records')
    records.value = Array.isArray(data) ? data : data.records || []
  } catch (err) {
    error.value = err instanceof Error ? err.message : 'Failed to load records'
  } finally {
    loading.value = false
  }
}

onMounted(loadRecords)
</script>

<template>
  <section>
    <h2>Stored Records</h2>
    <button type="button" @click="loadRecords">Refresh</button>
    <p v-if="loading">Loading...</p>
    <p v-if="error">{{ error }}</p>
    <table v-if="!loading && records.length > 0" border="1" cellpadding="6">
      <thead>
        <tr>
          <th>ID</th>
          <th>CNIC</th>
          <th>Guest Name</th>
          <th>Room</th>
          <th>Hours</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="(item, idx) in records" :key="item.id ?? idx">
          <td>{{ item.id ?? idx + 1 }}</td>
          <td>{{ item.cnic }}</td>
          <td>{{ item.guest_name }}</td>
          <td>{{ item.room_number }}</td>
          <td>{{ item.hours }}</td>
        </tr>
      </tbody>
    </table>
    <p v-if="!loading && !error && records.length === 0">No records found.</p>
  </section>
</template>
