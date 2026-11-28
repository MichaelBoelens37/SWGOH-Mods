<script setup>
defineProps({
  title: { type: String, required: true },
  text: { type: String, default: '' },
  action: { type: String, default: '' },
  icon: { type: String, default: 'mdi-magnify-close' },
})
const emit = defineEmits(['action'])
</script>

<template>
  <div class="empty">
    <v-icon :icon="icon" size="40" class="text-muted" />
    <div class="title">{{ title }}</div>
    <div v-if="text" class="text-2">{{ text }}</div>
    <v-btn v-if="action" variant="tonal" color="primary" class="mt-2" @click="emit('action')">{{ action }}</v-btn>
  </div>
</template>

<style scoped>
.empty { display: flex; flex-direction: column; align-items: center; gap: 10px; padding: 48px 16px; text-align: center; }
.title { font-weight: 600; }
</style>
