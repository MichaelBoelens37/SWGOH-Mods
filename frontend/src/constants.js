// Mod domain values the UI needs for dropdowns and colors.
// Mirrors shared/mods.py (the backend validates against that file, so if these ever drift the API
// answers 422 instead of returning wrong data).

export const SLOTS = ['arrow', 'triangle', 'circle', 'cross']

// All six slots (for describing a mod you own). Square and diamond primaries are fixed in-game.
export const ALL_SLOTS = ['square', 'arrow', 'diamond', 'triangle', 'circle', 'cross']
export const FIXED_PRIMARIES = { square: 'Offense', diamond: 'Defense' }

export const VALID_SETS =['Health', 'Defense', 'Crit Damage', 'Crit Chance', 'Tenacity', 'Offense', 'Potency', 'Speed']

export const VALID_PRIMARIES = {
  arrow: ['Speed', 'Accuracy', 'Crit Avoidance', 'Health', 'Protection', 'Offense', 'Defense'],
  triangle: ['Crit Chance', 'Crit Damage', 'Health', 'Protection', 'Offense', 'Defense'],
  circle: ['Health', 'Protection'],
  cross: ['Potency', 'Tenacity', 'Health', 'Protection', 'Offense', 'Defense'],
}

export const SET_COLORS = {
  Health: '#F87171',
  Defense: '#4ADE80',
  'Crit Damage': '#FB923C',
  'Crit Chance': '#FACC15',
  Tenacity: '#C084FC',
  Offense: '#F472B6',
  Potency: '#818CF8',
  Speed: '#38BDF8',
}

export const MAX_SPEED_BAR = 600 // avg speed that fills the little speed bar

/** ['Crit Chance', 'Crit Chance', 'Potency'] -> [{ name: 'Crit Chance', count: 2 }, { name: 'Potency', count: 1 }] */
export function groupSets(sets) {
  const out = []
  for (const name of sets ?? []) {
    const hit = out.find((s) => s.name === name)
    if (hit) hit.count += 1
    else out.push({ name, count: 1 })
  }
  return out
}
