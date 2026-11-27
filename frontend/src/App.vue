<script setup>
import { ref } from 'vue'
import api from './api'

const loading = ref(false)
const result = ref(null)
const error = ref(null)

async function checkHealth() {
  loading.value = true
  result.value = null
  error.value = null
  try {
    const { data } = await api.get('/api/health')
    result.value = data
  } catch (e) {
    error.value = e.message
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <v-app>
    <v-app-bar color="primary" title="SWGOH Mod Tracker" />
    <v-main>
      <v-container class="py-8" max-width="600">
        <v-card title="Backend connection check" subtitle="Phase 0 — frontend → API → response">
          <v-card-text>
            <v-btn color="primary" prepend-icon="mdi-heart-pulse" :loading="loading" @click="checkHealth">
              Call /api/health
            </v-btn>
            <v-alert v-if="result" class="mt-4" type="success" variant="tonal">
              <code>{{ JSON.stringify(result) }}</code>
            </v-alert>
            <v-alert v-if="error" class="mt-4" type="error" variant="tonal">
              {{ error }} - is the backend running on {{ api.defaults.baseURL }}?
            </v-alert>
          </v-card-text>
        </v-card>
      </v-container>
    </v-main>
  </v-app>
</template>
