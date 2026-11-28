<script setup>
// "What should I do with this mod?" Describe a mod; the server finds which squad members' builds want it
// (in squad-priority order), rates the mod, and returns rule-based advice: equip / compare / sell.
import { computed, reactive, ref, watch } from 'vue'
import SetChip from './SetChip.vue'
import SlotIcon from './SlotIcon.vue'
import { ALL_SLOTS, FIXED_PRIMARIES, VALID_PRIMARIES, VALID_SETS } from '../constants'
import { useTracker } from '../composables/useTracker'
import * as api from '../api'

const { profileId, squads, notify } = useTracker()

const mod = reactive({ set: null, slot: null, primary: null, dots: null, color: null, speed: null })
const loading = ref(false)
const result = ref(null)
const open = ref(true)

const slotItems = ALL_SLOTS.map((s) => ({ title: s[0].toUpperCase() + s.slice(1), value: s }))
const primaryItems = computed(() => (!mod.slot ? [] : FIXED_PRIMARIES[mod.slot] ? [FIXED_PRIMARIES[mod.slot]] : VALID_PRIMARIES[mod.slot]))
const dotItems = [1, 2, 3, 4, 5, 6].map((d) => ({ title: `${d} dot${d > 1 ? 's' : ''}`, value: d }))
const colorItems = ['grey', 'green', 'blue', 'purple', 'gold'].map((c) => ({ title: c[0].toUpperCase() + c.slice(1), value: c }))

// Square/diamond primaries are fixed: fill them in; clear a primary the new slot can't have.
watch(() => mod.slot, (slot) => {
  if (FIXED_PRIMARIES[slot]) mod.primary = FIXED_PRIMARIES[slot]
  else if (!primaryItems.value.includes(mod.primary)) mod.primary = null
})
const canAsk = computed(() => mod.set && mod.slot && mod.primary && !loading.value)

async function ask() {
  loading.value = true
  try {
    const body = Object.fromEntries(Object.entries(mod).filter(([, v]) => v !== null && v !== ''))
    if (body.speed !== undefined) body.speed = Number(body.speed)
    result.value = await api.askAdvisor(profileId.value, body)
  } catch (err) {
    notify(api.errorMessage(err), 'error', ask)
  } finally {
    loading.value = false
  }
}

const VERDICTS = {
  equip: { label: 'Equip', cls: 'v-equip', icon: 'mdi-arrow-up-bold-circle-outline' },
  compare: { label: 'Compare', cls: 'v-compare', icon: 'mdi-scale-balance' },
  sell: { label: 'Sell', cls: 'v-sell', icon: 'mdi-currency-usd' },
}
const verdict = computed(() => VERDICTS[result.value?.advice.verdict ?? 'sell'])
const pick = computed(() => result.value?.candidates.find((c) => c.slug === result.value.advice.pick) ?? null)
const STATUS = { needs: 'Needs mods', outdated: 'Build changed', modded: 'Already modded' }
</script>

<template>
  <section class="advisor panel" aria-labelledby="advisor-title">
    <button type="button" class="head" :aria-expanded="open" @click="open = !open">
      <v-icon icon="mdi-compass-outline" class="text-primary" />
      <div class="head-text">
        <h2 id="advisor-title" class="title">Mod advisor</h2>
        <span class="t-small text-muted">Got a new mod? Ask who should get it, based on your squad priorities.</span>
      </div>
      <v-icon :icon="open ? 'mdi-chevron-up' : 'mdi-chevron-down'" class="text-2" />
    </button>

    <div v-if="open" class="body">
      <div class="grid">
        <div class="field" :class="{ 'has-value': mod.set }">
          <label id="adv-set-label" class="field-label t-label" for="adv-set">Set</label>
          <v-select id="adv-set" v-model="mod.set" :items="VALID_SETS" placeholder="Pick a set" persistent-placeholder>
            <template #selection="{ item }"><SetChip :name="item.value" /></template>
          </v-select>
        </div>
        <div class="field" :class="{ 'has-value': mod.slot }">
          <label id="adv-slot-label" class="field-label t-label" for="adv-slot">Slot</label>
          <v-select id="adv-slot" v-model="mod.slot" :items="slotItems" placeholder="Pick a slot" persistent-placeholder>
            <template #item="{ props, item }">
              <v-list-item v-bind="props"><template #prepend><SlotIcon :kind="item.value" class="me-3 text-primary" /></template></v-list-item>
            </template>
          </v-select>
        </div>
        <div class="field" :class="{ 'has-value': mod.primary }">
          <label id="adv-primary-label" class="field-label t-label" for="adv-primary">Primary</label>
          <v-select id="adv-primary" v-model="mod.primary" :items="primaryItems" :disabled="!mod.slot || !!FIXED_PRIMARIES[mod.slot]" :placeholder="mod.slot ? 'Pick a primary' : 'Pick a slot first'" persistent-placeholder />
        </div>
        <div class="field">
          <label id="adv-dots-label" class="field-label t-label" for="adv-dots">Dots</label>
          <v-select id="adv-dots" v-model="mod.dots" :items="dotItems" placeholder="Optional" persistent-placeholder clearable />
        </div>
        <div class="field">
          <label id="adv-color-label" class="field-label t-label" for="adv-color">Color</label>
          <v-select id="adv-color" v-model="mod.color" :items="colorItems" placeholder="Optional" persistent-placeholder clearable />
        </div>
        <div class="field">
          <label class="field-label t-label" for="adv-speed">Speed secondary</label>
          <v-text-field id="adv-speed" v-model="mod.speed" type="number" min="0" max="40" placeholder="Optional, e.g. 12" @keyup.enter="canAsk && ask()" />
        </div>
      </div>
      <div class="actions">
        <span v-if="!squads.length" class="t-small text-muted">Tip: add squads below so the advisor knows who matters most.</span>
        <v-btn color="primary" variant="flat" prepend-icon="mdi-creation" :disabled="!canAsk" :loading="loading" @click="ask">Ask the advisor</v-btn>
      </div>

      <div v-if="result" class="result" :class="verdict.cls" aria-live="polite">
        <div class="verdict-row">
          <span class="verdict"><v-icon :icon="verdict.icon" size="18" />{{ verdict.label }}</span>
          <p class="headline">{{ result.advice.headline }}</p>
          <span class="quality" :class="`q-${result.advice.quality.label}`">Rated: {{ result.advice.quality.label }} · {{ result.advice.quality.score }}/100</span>
        </div>

        <div v-if="pick" class="pick">
          <span class="t-label text-muted">Best fit</span>
          <span class="pick-name">{{ pick.name }}</span>
          <span class="t-small text-2">{{ pick.squad }} · priority #{{ pick.squadRank }} · {{ STATUS[pick.status] }}</span>
        </div>

        <ul class="reasons">
          <li v-for="(r, i) in result.advice.reasons" :key="i">{{ r }}</li>
        </ul>
        <p class="tip"><v-icon icon="mdi-lightbulb-on-outline" size="16" /> {{ result.advice.tip }}</p>

        <div v-if="result.candidates.length" class="who">
          <span class="t-label text-muted">In your squads, this mod fits</span>
          <div class="who-list">
            <span v-for="c in result.candidates" :key="c.slug" class="who-chip" :class="`st-${c.status}`">
              <span class="rank">#{{ c.squadRank }}</span>{{ c.name }}
              <span class="st">{{ STATUS[c.status] }}</span>
            </span>
          </div>
        </div>
        <p v-if="result.others.length" class="t-small text-muted">
          Outside your squads it would also suit: {{ result.others.map((o) => o.name).join(', ') }}.
        </p>
        <p class="t-small text-muted disclaimer">Advice from built-in rules based on your squads and the mod's dots, color and Speed. Double-check secondaries in game.</p>
      </div>
    </div>
  </section>
</template>

<style scoped>
.advisor { margin-bottom: 20px; box-shadow: inset 0 2px 0 var(--c-primary), var(--shadow-panel); }
.head { width: 100%; display: flex; align-items: center; gap: 12px; padding: 16px 20px; background: none; border: 0; color: inherit; text-align: left; cursor: pointer; font: inherit; }
.head-text { flex: 1; display: flex; flex-direction: column; }
.title { font-family: var(--font-display); font-weight: 600; font-size: 18px; letter-spacing: 0.02em; }
.body { padding: 0 20px 20px; display: flex; flex-direction: column; gap: 14px; }
.grid { display: grid; grid-template-columns: repeat(6, minmax(0, 1fr)); gap: 12px; }
.field { min-width: 0; }
.actions { display: flex; justify-content: flex-end; align-items: center; gap: 16px; flex-wrap: wrap; }

.result { --tone: var(--c-primary); display: flex; flex-direction: column; gap: 12px; padding: 16px 18px; border-radius: 12px; background: rgba(7, 11, 20, 0.6); border: 1px solid color-mix(in srgb, var(--tone) 45%, transparent); box-shadow: inset 3px 0 0 var(--tone); }
.result.v-compare { --tone: var(--c-updated); }
.result.v-sell { --tone: var(--c-error); }
.verdict-row { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; }
.verdict { display: inline-flex; align-items: center; gap: 6px; padding: 3px 10px; border-radius: 999px; font-family: var(--font-label); font-weight: 600; letter-spacing: 0.08em; text-transform: uppercase; font-size: 12px; color: var(--tone); background: color-mix(in srgb, var(--tone) 14%, transparent); border: 1px solid color-mix(in srgb, var(--tone) 50%, transparent); }
.headline { font-weight: 600; font-size: 15px; }
.quality { margin-left: auto; font-family: var(--font-label); font-size: 12px; letter-spacing: 0.06em; text-transform: uppercase; color: var(--c-text-2); }
.quality.q-excellent { color: var(--c-primary-strong); }
.quality.q-weak { color: var(--c-error); }
.pick { display: flex; align-items: baseline; gap: 10px; flex-wrap: wrap; }
.pick-name { font-family: var(--font-display); font-weight: 600; font-size: 17px; color: var(--tone); }
.reasons { padding-left: 18px; display: flex; flex-direction: column; gap: 4px; color: var(--c-text-2); }
.tip { display: flex; gap: 6px; align-items: flex-start; color: var(--c-text); }
.who { display: flex; flex-direction: column; gap: 8px; }
.who-list { display: flex; flex-wrap: wrap; gap: 8px; }
.who-chip { display: inline-flex; align-items: center; gap: 6px; padding: 3px 10px; border-radius: 8px; font-size: 13px; background: var(--c-raised); border: 1px solid var(--c-border-strong); }
.who-chip .rank { font-family: var(--font-display); font-size: 11px; color: var(--c-muted); }
.who-chip .st { font-size: 11px; color: var(--c-muted); }
.who-chip.st-needs { border-color: rgba(34, 211, 238, 0.5); }
.who-chip.st-outdated { border-color: rgba(245, 184, 65, 0.6); }
.who-chip.st-outdated .st { color: var(--c-updated); }
.who-chip.st-modded { opacity: 0.7; }
.disclaimer { font-style: italic; }
@media (max-width: 1100px) { .grid { grid-template-columns: repeat(3, minmax(0, 1fr)); } }
@media (max-width: 599px) { .grid { grid-template-columns: 1fr 1fr; } .head { padding: 14px 16px; } .body { padding: 0 16px 16px; } }
</style>
