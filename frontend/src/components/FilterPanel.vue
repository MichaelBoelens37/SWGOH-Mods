<script setup>
// Search + filters. Desktop: full panel. Mobile: search + "Filters" button opening a bottom sheet.
// Set/Slot/Primary/Faction/Tag are sent to the API (useTracker watches them); name search and
// Modded status are applied in the browser.
import { computed, ref } from 'vue'
import { useDisplay } from 'vuetify'
import SlotIcon from './SlotIcon.vue'
import { SLOTS, VALID_SETS } from '../constants'
import { useTracker } from '../composables/useTracker'

const { filters, rows, factionOptions, tagOptions, primaryOptions, activeFilterCount, clearFilters } = useTracker()
const { smAndDown } = useDisplay()
const sheet = ref(false)

const slotItems = SLOTS.map((s) => ({ title: s[0].toUpperCase() + s.slice(1), value: s }))
const fields = computed(() => [
  { key: 'set', label: 'Mod set', items: VALID_SETS, placeholder: 'Any' },
  { key: 'slot', label: 'Slot', items: slotItems, placeholder: 'Any' },
  { key: 'primary', label: 'Primary', items: primaryOptions.value, placeholder: filters.slot ? 'Any' : 'Pick a slot first', disabled: !filters.slot },
  { key: 'faction', label: 'Faction', items: factionOptions.value, placeholder: 'Any' },
  { key: 'tag', label: 'Role / tag', items: tagOptions.value, placeholder: 'Any' },
])

const statusItems = [
  { value: 'all', label: 'All' },
  { value: 'modded', label: 'Modded' },
  { value: 'unmodded', label: 'Not modded' },
]

const summary = computed(() => {
  const parts = []
  if (filters.set) parts.push(`use the ${filters.set} set`)
  if (filters.slot && filters.primary) parts.push(`want ${filters.primary} on ${filters.slot}`)
  if (filters.faction) parts.push(`in ${filters.faction}`)
  if (filters.tag) parts.push(`tagged ${filters.tag}`)
  return parts.join(' · ')
})

const chips = computed(() => [
  filters.set && { key: 'set', text: `Set: ${filters.set}` },
  filters.slot && filters.primary && { key: 'primary', text: `${filters.slot}: ${filters.primary}` },
  filters.faction && { key: 'faction', text: filters.faction },
  filters.tag && { key: 'tag', text: filters.tag },
  filters.status !== 'all' && { key: 'status', text: filters.status === 'modded' ? 'Modded' : 'Not modded' },
].filter(Boolean))

function removeChip(key) {
  if (key === 'status') filters.status = 'all'
  else if (key === 'primary') { filters.slot = null; filters.primary = null }
  else filters[key] = null
}
</script>

<template>
  <!-- ===== Desktop ===== -->
  <section v-if="!smAndDown" class="panel filters" aria-label="Search and filters">
    <div class="row1">
      <v-text-field
        v-model="filters.search"
        class="search"
        placeholder="Search characters…"
        prepend-inner-icon="mdi-magnify"
        clearable
        aria-label="Search characters by name"
      />
      <v-btn-toggle v-model="filters.status" mandatory class="segmented" aria-label="Modded status">
        <v-btn v-for="s in statusItems" :key="s.value" :value="s.value" size="small">{{ s.label }}</v-btn>
      </v-btn-toggle>
    </div>
    <div class="selects">
      <div v-for="f in fields" :key="f.key" class="field" :class="{ 'has-value': filters[f.key] }">
        <label :id="`filter-${f.key}-label`" class="field-label t-label" :for="`filter-${f.key}`">{{ f.label }}</label>
        <v-select
          :id="`filter-${f.key}`"
          v-model="filters[f.key]"
          :items="f.items"
          :placeholder="f.placeholder"
          :disabled="f.disabled"
          persistent-placeholder
          clearable
        >
          <template v-if="f.key === 'slot'" #item="{ props, item }">
            <v-list-item v-bind="props">
              <template #prepend><SlotIcon :kind="item.value" class="me-3 text-primary" /></template>
            </v-list-item>
          </template>
        </v-select>
      </div>
      <v-btn variant="text" class="clear" :disabled="!activeFilterCount && !filters.search" @click="clearFilters">Clear filters</v-btn>
    </div>
    <div class="summary">
      <span class="t-label text-primary-strong">{{ rows.length }} {{ rows.length === 1 ? 'character' : 'characters' }}</span>
      <span v-if="summary" class="t-small text-muted">{{ summary }}</span>
    </div>
  </section>

  <!-- ===== Mobile ===== -->
  <section v-else class="mobile-filters" aria-label="Search and filters">
    <div class="m-row">
      <v-text-field v-model="filters.search" placeholder="Search characters…" prepend-inner-icon="mdi-magnify" clearable aria-label="Search characters by name" />
      <v-btn class="filters-btn" variant="tonal" color="primary" height="48" aria-label="Open filters" @click="sheet = true">
        <v-icon icon="mdi-tune-variant" />
        <span v-if="activeFilterCount" class="ms-1">{{ activeFilterCount }}</span>
      </v-btn>
    </div>
    <div class="m-chips">
      <v-chip v-for="c in chips" :key="c.key" size="small" closable variant="outlined" class="filter-chip" @click:close="removeChip(c.key)">{{ c.text }}</v-chip>
      <span class="t-small text-muted">{{ rows.length }} characters</span>
    </div>

    <v-bottom-sheet v-model="sheet">
      <div class="sheet panel">
        <div class="d-flex align-center justify-space-between mb-4">
          <span class="t-label text-2">Filters</span>
          <v-btn variant="text" size="small" :disabled="!activeFilterCount" @click="clearFilters">Clear</v-btn>
        </div>
        <label class="field-label t-label">Status</label>
        <v-btn-toggle v-model="filters.status" mandatory class="segmented mb-4" aria-label="Modded status">
          <v-btn v-for="s in statusItems" :key="s.value" :value="s.value" size="small">{{ s.label }}</v-btn>
        </v-btn-toggle>
        <div v-for="f in fields" :key="f.key" class="mb-3" :class="{ 'has-value': filters[f.key] }">
          <label :id="`m-filter-${f.key}-label`" class="field-label t-label" :for="`m-filter-${f.key}`">{{ f.label }}</label>
          <v-select :id="`m-filter-${f.key}`" v-model="filters[f.key]" :items="f.items" :placeholder="f.placeholder" :disabled="f.disabled" persistent-placeholder clearable />
        </div>
        <v-btn block color="primary" variant="flat" class="mt-2" @click="sheet = false">Show {{ rows.length }} characters</v-btn>
      </div>
    </v-bottom-sheet>
  </section>
</template>

<style scoped>
.filters { padding: 20px; display: flex; flex-direction: column; gap: 16px; }
.row1 { display: flex; gap: 16px; align-items: center; }
.search { flex: 1; }
.selects { display: flex; gap: 12px; align-items: flex-end; }
.field { flex: 1; min-width: 0; }
.clear { color: var(--c-text-2) !important; height: 48px !important; }
.summary { display: flex; gap: 8px; align-items: baseline; }

.segmented { height: 48px !important; padding: 4px; gap: 4px; border-radius: 12px !important; background: var(--c-bg); border: 1px solid var(--c-border); }
.segmented :deep(.v-btn) { height: 38px !important; border-radius: 9px !important; color: var(--c-text-2); border: 1px solid transparent; }
.segmented :deep(.v-btn--active) { color: var(--c-primary-strong); background: rgba(34, 211, 238, 0.14); border-color: rgba(34, 211, 238, 0.5); }
.segmented :deep(.v-btn__overlay) { opacity: 0 !important; }

.m-row { display: flex; gap: 10px; align-items: center; }
.filters-btn { min-width: 52px !important; border: 1px solid rgba(34, 211, 238, 0.6); }
.m-chips { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; margin-top: 10px; }
.filter-chip { border-color: var(--c-border-strong) !important; font-family: var(--font-label); }
.sheet { padding: 20px 16px 24px; border-radius: 20px 20px 0 0 !important; background: var(--c-surface) !important; }
.sheet .segmented { width: 100%; }
.sheet .segmented :deep(.v-btn) { flex: 1; }
</style>
