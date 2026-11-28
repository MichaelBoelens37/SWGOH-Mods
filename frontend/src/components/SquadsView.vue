<script setup>
// The Squads tab: list of squads + the create/edit dialog + a delete confirmation.
import { computed, ref } from 'vue'
import SquadCard from './SquadCard.vue'
import SquadEditor from './SquadEditor.vue'
import EmptyState from './EmptyState.vue'
import { useTracker } from '../composables/useTracker'

const { squads, removeSquad } = useTracker()

const editorOpen = ref(false)
const editing = ref(null) // null = new squad
const confirming = ref(null) // squad waiting for delete confirmation
const confirmOpen = computed({ get: () => !!confirming.value, set: (v) => { if (!v) confirming.value = null } })

function openNew() { editing.value = null; editorOpen.value = true }
function openEdit(squad) { editing.value = squad; editorOpen.value = true }
function confirmDelete() {
  const squad = confirming.value
  confirming.value = null
  removeSquad(squad) // never rejects; shows its own error + retry
}
</script>

<template>
  <section aria-label="Squads">
    <div class="intro">
      <p class="text-2">Group up to 5 characters into a squad to see at a glance who still needs mods, and which ones.</p>
      <v-btn v-if="squads.length" color="primary" variant="flat" prepend-icon="mdi-plus" @click="openNew">New squad</v-btn>
    </div>

    <div v-if="squads.length" class="list">
      <SquadCard v-for="s in squads" :key="s.id" :squad="s" @edit="openEdit" @delete="confirming = $event" />
    </div>
    <EmptyState
      v-else
      class="panel"
      icon="mdi-account-group-outline"
      title="No squads yet"
      text="Make one for each team you run, like Starkiller, your GAC defense or a raid team."
      action="Create your first squad"
      @action="openNew"
    />

    <SquadEditor v-model="editorOpen" :squad="editing" />

    <v-dialog v-model="confirmOpen" max-width="420">
      <div class="confirm panel">
        <div class="t-h1 confirm-title">Delete "{{ confirming?.name }}"?</div>
        <p class="text-2 mt-2">This only removes the squad. Your modded checkmarks stay as they are.</p>
        <div class="d-flex justify-end ga-2 mt-6">
          <v-btn variant="text" class="text-2" @click="confirming = null">Cancel</v-btn>
          <v-btn color="error" variant="flat" @click="confirmDelete">Delete squad</v-btn>
        </div>
      </div>
    </v-dialog>
  </section>
</template>

<style scoped>
.intro { display: flex; align-items: center; justify-content: space-between; gap: 16px; margin-bottom: 16px; flex-wrap: wrap; }
.list { display: flex; flex-direction: column; gap: 16px; }
.confirm { padding: 24px; background: var(--c-surface) !important; }
.confirm-title { font-size: 20px; }
</style>
