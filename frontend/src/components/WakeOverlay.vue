<script setup>
// Covers the page until startup finishes. It fades in after a short delay (CSS), so a fast,
// already-awake server never flashes it; a sleeping Render instance shows it for up to ~1 min.
import { computed } from 'vue'
import { useTracker } from '../composables/useTracker'

const { phase, fatalError, start } = useTracker()
const show = computed(() => phase.value !== 'ready')
</script>

<template>
  <v-overlay :model-value="show" persistent class="align-center justify-center" scrim="#070B14" :opacity="0.92">
    <div class="wake" role="status" aria-live="polite">
      <template v-if="phase !== 'error'">
        <svg class="spinner" width="72" height="72" viewBox="0 0 72 72" aria-hidden="true">
          <circle cx="36" cy="36" r="33" fill="none" stroke="#22D3EE" stroke-opacity="0.25" stroke-width="2" />
          <path class="spin" d="M36 3a33 33 0 0 1 33 33" fill="none" stroke="#22D3EE" stroke-width="3" stroke-linecap="round" />
          <circle class="spin-rev" cx="36" cy="36" r="20" fill="none" stroke="#22D3EE" stroke-opacity="0.4" stroke-width="2" stroke-dasharray="4 6" />
          <path d="M36 26L46 36L36 46L26 36Z" fill="#22D3EE" />
        </svg>
        <div class="title">{{ phase === 'waking' ? 'Waking up the server…' : 'Loading characters…' }}</div>
        <p class="text-2">Free hosting naps when nobody's around. This takes up to a minute, and only on the first visit.</p>
        <div class="track"><span /></div>
      </template>
      <template v-else>
        <v-icon icon="mdi-lan-disconnect" size="56" color="error" />
        <div class="title">Couldn't reach the server</div>
        <p class="text-2">{{ fatalError }}</p>
        <v-btn color="primary" variant="flat" @click="start">Try again</v-btn>
      </template>
    </div>
  </v-overlay>
</template>

<style scoped>
.wake { display: flex; flex-direction: column; align-items: center; gap: 14px; max-width: 380px; padding: 24px; text-align: center; animation: fade-in 0.4s ease 0.7s both; }
.title { font-family: var(--font-display); font-weight: 600; font-size: 20px; }
.spinner { filter: drop-shadow(0 0 12px rgba(34, 211, 238, 0.6)); }
.spin { transform-origin: 36px 36px; animation: spin 1.2s linear infinite; }
.spin-rev { transform-origin: 36px 36px; animation: spin 3s linear infinite reverse; }
.track { width: 240px; height: 4px; border-radius: 2px; background: var(--c-raised); overflow: hidden; }
.track span { display: block; width: 40%; height: 100%; background: linear-gradient(90deg, transparent, var(--c-primary-strong), transparent); animation: slide 1.4s ease-in-out infinite; }
@keyframes spin { to { transform: rotate(360deg); } }
@keyframes slide { from { transform: translateX(-100%); } to { transform: translateX(250%); } }
@keyframes fade-in { from { opacity: 0; } to { opacity: 1; } }
@media (prefers-reduced-motion: reduce) { .spin, .spin-rev, .track span { animation: none; } }
</style>
