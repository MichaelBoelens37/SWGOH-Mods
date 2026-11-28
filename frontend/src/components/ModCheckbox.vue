<script setup>
// The "modded" toggle. A real <button role="checkbox"> so it works with keyboard + screen readers.
// states: unchecked | checked (modded, current build) | outdated (modded, build changed) | disabled
import { computed } from 'vue'

const props = defineProps({
  state: { type: String, default: 'unchecked' },
  name: { type: String, required: true },
  busy: { type: Boolean, default: false },
})
const emit = defineEmits(['toggle'])

const label = computed(() => ({
  checked: `${props.name}: modded. Click to unmark.`,
  outdated: `${props.name}: recommendation changed since you modded. Click to unmark.`,
  disabled: `${props.name}: no recommended build yet`,
  unchecked: `Mark ${props.name} as modded`,
})[props.state])
</script>

<template>
  <v-tooltip :text="label" :disabled="state === 'unchecked' || state === 'checked'">
    <template #activator="{ props: tip }">
      <button
        v-bind="tip"
        type="button"
        role="checkbox"
        class="mod-checkbox"
        :class="[state, { busy }]"
        :aria-checked="state === 'checked' || state === 'outdated'"
        :aria-label="label"
        :disabled="state === 'disabled'"
        @click.stop="emit('toggle')"
      >
        <svg v-if="state === 'checked' || state === 'outdated'" width="14" height="14" viewBox="0 0 14 14" aria-hidden="true">
          <path d="M2.5 7.5l3 3 6-7" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" />
        </svg>
      </button>
    </template>
  </v-tooltip>
</template>

<style scoped>
.mod-checkbox {
  width: 20px; height: 20px; flex: none;
  display: inline-flex; align-items: center; justify-content: center;
  border-radius: 6px;
  border: 1.5px solid var(--c-border-strong);
  background: var(--c-surface);
  color: #03121a;
  cursor: pointer;
  transition: background 0.15s, border-color 0.15s, box-shadow 0.15s, transform 0.1s;
}
.mod-checkbox:hover:not(:disabled) { border-color: var(--c-primary); }
.mod-checkbox:active:not(:disabled) { transform: scale(0.9); }
.mod-checkbox.checked { background: var(--c-primary); border-color: var(--c-primary); box-shadow: 0 0 10px rgba(34, 211, 238, 0.45); }
.mod-checkbox.outdated { background: var(--c-updated); border-color: var(--c-updated); box-shadow: 0 0 10px rgba(245, 184, 65, 0.45); }
.mod-checkbox.disabled { background: transparent; border: 1.5px dashed rgba(90, 108, 136, 0.6); cursor: not-allowed; }
.mod-checkbox.busy { opacity: 0.6; }
</style>
