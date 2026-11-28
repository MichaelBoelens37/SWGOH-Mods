<script setup>
// Create / edit dialog. v-model controls visibility; `squad` is null for "new" or the squad to edit.
import { computed, ref, watch } from 'vue'
import { useTracker } from '../composables/useTracker'

const MAX = 5
const open = defineModel({ type: Boolean, default: false })
const props = defineProps({ squad: { type: Object, default: null } })
const { allCharacters, characterBySlug, factionOptions, tagOptions, saveSquad } = useTracker()

const name = ref('')
const members = ref([])
const faction = ref(null)
const tag = ref(null)
const saving = ref(false)

// Reset the form every time the dialog opens.
watch(open, (isOpen) => {
  if (!isOpen) return
  name.value = props.squad?.name ?? ''
  members.value = [...(props.squad?.members ?? [])]
  faction.value = null
  tag.value = null
})

// Faction/tag narrow the picker (handy for mixed teams like Starkiller's), but already-picked
// members always stay in the list so their chips keep their names.
const items = computed(() =>
  allCharacters.value
    .filter((c) => members.value.includes(c.slug) || ((!faction.value || c.factions.includes(faction.value)) && (!tag.value || c.tags.includes(tag.value))))
    .sort((a, b) => a.name.localeCompare(b.name))
    .map((c) => ({ title: c.name, value: c.slug, subtitle: [...c.tags, ...c.factions.slice(0, 2)].join(' · '), noBuild: !c.hasBuild })),
)
const full = computed(() => members.value.length >= MAX)
const itemProps = (item) => ({ subtitle: item.subtitle, disabled: full.value && !members.value.includes(item.value) })
const nameError = computed(() => (name.value.trim().length > 40 ? 'Keep it under 40 characters' : ''))
const canSave = computed(() => name.value.trim() && !nameError.value && members.value.length >= 1 && members.value.length <= MAX)

async function save() {
  saving.value = true
  const ok = await saveSquad({ id: props.squad?.id, name: name.value.trim(), members: members.value })
  saving.value = false
  if (ok) open.value = false
}
</script>

<template>
  <v-dialog v-model="open" max-width="620" scrollable>
    <div class="editor panel">
      <div class="d-flex align-center justify-space-between mb-4">
        <h2 class="t-h1 dialog-title">{{ squad ? 'Edit squad' : 'New squad' }}</h2>
        <v-btn icon="mdi-close" variant="text" size="small" aria-label="Close" @click="open = false" />
      </div>

      <label id="squad-name-label" class="field-label t-label" for="squad-name">Squad name</label>
      <v-text-field id="squad-name" v-model="name" placeholder="e.g. Starkiller, Jedi, GAC defense…" :error-messages="nameError" hide-details="auto" class="mb-4" @keyup.enter="canSave && save()" />

      <div class="narrow">
        <div class="field">
          <label id="squad-faction-label" class="field-label t-label" for="squad-faction">Narrow by faction</label>
          <v-select id="squad-faction" v-model="faction" :items="factionOptions" placeholder="Any" persistent-placeholder clearable />
        </div>
        <div class="field">
          <label id="squad-tag-label" class="field-label t-label" for="squad-tag">Narrow by role / tag</label>
          <v-select id="squad-tag" v-model="tag" :items="tagOptions" placeholder="Any" persistent-placeholder clearable />
        </div>
      </div>

      <div class="d-flex align-baseline justify-space-between mt-4">
        <label id="squad-members-label" class="field-label t-label" for="squad-members">Characters</label>
        <span class="t-label" :class="full ? 'text-primary-strong' : 'text-muted'">{{ members.length }} / {{ MAX }}</span>
      </div>
      <v-autocomplete
        id="squad-members"
        v-model="members"
        :items="items"
        :item-props="itemProps"
        placeholder="Search characters to add…"
        multiple
        chips
        closable-chips
        auto-select-first
        clear-on-select
        :menu-props="{ maxHeight: 320 }"
        no-data-text="No characters match those filters"
      />
      <p class="t-small text-muted mt-2">Up to {{ MAX }} characters, like a GAC or Territory Wars squad. Pick them in any order.</p>
      <p v-if="members.some((s) => !characterBySlug.get(s)?.hasBuild)" class="t-small text-muted">
        Characters without build data on swgoh.gg will show "No build data yet".
      </p>

      <div class="d-flex justify-end ga-2 mt-6">
        <v-btn variant="text" class="text-2" @click="open = false">Cancel</v-btn>
        <v-btn color="primary" variant="flat" :disabled="!canSave" :loading="saving" @click="save">{{ squad ? 'Save changes' : 'Create squad' }}</v-btn>
      </div>
    </div>
  </v-dialog>
</template>

<style scoped>
.editor { padding: 24px; background: var(--c-surface) !important; overflow-y: auto; }
.dialog-title { font-size: 22px; }
.narrow { display: flex; gap: 12px; }
.field { flex: 1; min-width: 0; }
@media (max-width: 599px) { .narrow { flex-direction: column; } .editor { padding: 18px 16px; } }
</style>
