<script setup>
// "What should I do with this mod?" Describe a mod; the server finds which squad members' builds want it
// (in squad-priority order), rates the mod, and returns rule-based advice: equip / compare / keep / sell.
import { computed, reactive, ref, watch } from 'vue'
import SetChip from './SetChip.vue'
import SlotIcon from './SlotIcon.vue'
import { ALL_SLOTS, FIXED_PRIMARIES, VALID_PRIMARIES, VALID_SETS } from '../constants'
import { useTracker } from '../composables/useTracker'
import * as api from '../api'

const { profileId, squads, notify } = useTracker()

const EMPTY = { set: null, slot: null, primary: null, dots: null, color: null, speed: null }
const mod = reactive({ ...EMPTY })
const loading = ref(false)
const result = ref(null)
const askedFor = ref('') // the form as it was when `result` came back, to spot edits since
const open = ref(true)
const CHIP_LIMIT = 8
const showAllChips = ref(false)

const slotItems = ALL_SLOTS.map((s) => ({ title: s[0].toUpperCase() + s.slice(1), value: s }))
const primaryItems = computed(() => (!mod.slot ? [] : FIXED_PRIMARIES[mod.slot] ? [FIXED_PRIMARIES[mod.slot]] : VALID_PRIMARIES[mod.slot]))
const dotItems = [1, 2, 3, 4, 5, 6].map((d) => ({ title: `${d} dot${d > 1 ? 's' : ''}`, value: d }))
const colorItems = ['grey', 'green', 'blue', 'purple', 'gold'].map((c) => ({ title: c[0].toUpperCase() + c.slice(1), value: c }))

// A Speed arrow's primary IS its speed: it can't also roll a Speed secondary.
const speedArrow = computed(() => mod.slot === 'arrow' && mod.primary === 'Speed')
watch(speedArrow, (yes) => { if (yes) mod.speed = null })

// Square/diamond primaries are fixed: fill them in; clear a primary the new slot can't have.
watch(() => mod.slot, (slot) => {
  if (FIXED_PRIMARIES[slot]) mod.primary = FIXED_PRIMARIES[slot]
  else if (!primaryItems.value.includes(mod.primary)) mod.primary = null
})
// Speed secondary: optional, a whole number 0-40 (same limits the server enforces).
const speedRules = [(v) => v === null || v === '' || (Number.isInteger(Number(v)) && Number(v) >= 0 && Number(v) <= 40) || 'Enter a whole number from 0 to 40']
const speedValid = computed(() => speedRules[0](mod.speed) === true)
const canAsk = computed(() => mod.set && mod.slot && mod.primary && speedValid.value && !loading.value)

function requestBody() {
  const body = Object.fromEntries(Object.entries(mod).filter(([, v]) => v !== null && v !== ''))
  if (body.speed !== undefined) body.speed = Number(body.speed)
  return body
}
// The answer no longer matches the form once the player edits it: dim it and ask them to re-ask.
const stale = computed(() => !!result.value && JSON.stringify(requestBody()) !== askedFor.value)

async function ask() {
  if (!canAsk.value) return
  loading.value = true
  try {
    const body = requestBody()
    result.value = await api.askAdvisor(profileId.value, body)
    askedFor.value = JSON.stringify(body)
    showAllChips.value = false
  } catch (err) {
    notify(api.errorMessage(err), 'error', ask)
  } finally {
    loading.value = false
  }
}

function reset() {
  Object.assign(mod, EMPTY)
  result.value = null
  askedFor.value = ''
}

const VERDICTS = {
  equip: { label: 'Equip', cls: 'v-equip', icon: 'mdi-arrow-up-bold-circle-outline' },
  compare: { label: 'Compare', cls: 'v-compare', icon: 'mdi-scale-balance' },
  keep: { label: 'Keep', cls: 'v-keep', icon: 'mdi-archive-outline' },
  sell: { label: 'Sell', cls: 'v-sell', icon: 'mdi-currency-usd' },
}
const verdict = computed(() => VERDICTS[result.value?.advice.verdict ?? 'sell'])
const pick = computed(() => result.value?.candidates.find((c) => c.slug === result.value.advice.pick) ?? null)
const STATUS = { needs: 'Needs mods', outdated: 'Build changed', modded: 'Already modded' }
const shownChips = computed(() => {
  const all = result.value?.candidates ?? []
  return showAllChips.value ? all : all.slice(0, CHIP_LIMIT)
})
const hiddenChips = computed(() => (result.value?.candidates.length ?? 0) - shownChips.value.length)
const qualityText = computed(() => {
  const q = result.value?.advice.quality
  return q ? `Rated: ${q.label}${q.estimated ? ' (estimate)' : ''} · ${q.score}/100` : ''
})
</script>

<template>
  <section class="advisor panel" aria-labelledby="advisor-title">
    <button type="button" class="head" :aria-expanded="open" @click="open = !open">
      <v-icon icon="mdi-compass-outline" class="text-primary" />
      <div class="head-text">
        <h2 id="advisor-title" class="title">Mod advisor</h2>
      </div>
      <v-icon :icon="open ? 'mdi-chevron-up' : 'mdi-chevron-down'" class="text-2" />
    </button>

    <div v-if="open" class="body">
      <div class="grid">
        <div class="field" :class="{ 'has-value': mod.set }">
          <label id="adv-set-label" class="field-label t-label" for="adv-set">Set</label>
          <v-select id="adv-set" v-model="mod.set" :items="VALID_SETS" placeholder="Pick a set" persistent-placeholder>
            <template #selection="{ item }"><SetChip :name="item.value" /></template>
            <template #item="{ props, item }">
              <v-list-item v-bind="props" :title="undefined"><SetChip :name="item.value" /></v-list-item>
            </template>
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
          <v-text-field id="adv-speed" v-model="mod.speed" type="number" min="0" max="40" step="1" :placeholder="speedArrow ? 'Not on a Speed arrow' : 'Optional, e.g. 12'" :disabled="speedArrow" :rules="speedRules" hide-details="auto" @keyup.enter="ask" />
        </div>
      </div>
      <div class="actions">
        <span v-if="!squads.length" class="t-small text-muted">Tip: add squads below so the advisor knows who matters most.</span>
        <v-btn v-if="mod.set || mod.slot || result" variant="text" @click="reset">Clear</v-btn>
        <v-btn color="primary" variant="flat" prepend-icon="mdi-account-search-outline" :disabled="!canAsk" :loading="loading" @click="ask">{{ stale ? 'Ask again' : 'Ask the advisor' }}</v-btn>
      </div>

      <div v-if="result" class="result" :class="[verdict.cls, { stale }]" aria-live="polite">
        <p v-if="stale" class="stale-note"><v-icon icon="mdi-information-outline" size="16" /> You changed the mod since this answer. Ask again to update it.</p>
        <div class="verdict-row">
          <span class="verdict"><v-icon :icon="verdict.icon" size="18" />{{ verdict.label }}</span>
          <p class="headline">{{ result.advice.headline }}</p>
          <span class="quality" :class="`q-${result.advice.quality.label}`" :title="result.advice.quality.estimated ? 'Add the dots, color and Speed secondary for an exact rating' : undefined">{{ qualityText }}</span>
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
            <span v-for="c in shownChips" :key="c.slug" class="who-chip" :class="[`st-${c.status}`, { picked: c.slug === result.advice.pick }]">
              <span class="rank">#{{ c.squadRank }}</span>{{ c.name }}
              <span class="st">{{ STATUS[c.status] }}</span>
            </span>
            <button v-if="hiddenChips > 0 || showAllChips" type="button" class="more-chip" @click="showAllChips = !showAllChips">
              {{ showAllChips ? 'Show fewer' : `+${hiddenChips} more` }}
            </button>
          </div>
        </div>
        <p v-if="result.others.length && result.advice.verdict !== 'keep'" class="t-small text-muted">
          Outside your squads it would also suit: {{ result.others.map((o) => o.name).join(', ') }}.
        </p>
        <p class="t-small text-muted disclaimer">Advice from built-in rules based on your squad priorities and the mod's dots, color and Speed. Double-check the other secondaries in game.</p>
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
.result.v-keep { --tone: #a78bfa; }
.result > * { transition: opacity 0.15s; }
.result.stale > :not(.stale-note) { opacity: 0.5; }
.stale-note { display: flex; gap: 6px; align-items: center; font-size: 13px; color: var(--c-text); }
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
.who-chip.picked { border-color: var(--tone); box-shadow: 0 0 0 1px var(--tone); }
.more-chip { padding: 3px 10px; border-radius: 8px; font: inherit; font-size: 13px; color: var(--c-primary); background: none; border: 1px dashed var(--c-border-strong); cursor: pointer; }
.more-chip:hover { border-color: var(--c-primary); }
.disclaimer { font-style: italic; }
@media (max-width: 1100px) { .grid { grid-template-columns: repeat(3, minmax(0, 1fr)); } }
@media (max-width: 599px) { .grid { grid-template-columns: 1fr 1fr; } .head { padding: 14px 16px; } .body { padding: 0 16px 16px; } }
</style>
