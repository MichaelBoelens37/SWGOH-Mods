import '@mdi/font/css/materialdesignicons.css'
import 'vuetify/styles'
import { createVuetify } from 'vuetify'

// "Holo" theme = the Figma Foundations board. Vuetify turns each color into a CSS variable
// (e.g. --v-theme-primary) and uses it for color="primary" on any component.
const holo = {
  dark: true,
  colors: {
    background: '#070B14',
    surface: '#0D1524',
    'surface-bright': '#132036',
    'surface-variant': '#132036',
    'on-surface-variant': '#93A6C4',
    primary: '#22D3EE',
    'on-primary': '#03121A',
    secondary: '#F5B841', // "updated recommendation" gold
    'on-secondary': '#03121A',
    error: '#F87171',
    success: '#34D399',
    warning: '#F5B841',
    info: '#38BDF8',
  },
  variables: {
    'border-color': '#1F2D47',
    'border-opacity': 1,
    'high-emphasis-opacity': 1,
    'medium-emphasis-opacity': 0.72,
  },
}

export default createVuetify({
  theme: { defaultTheme: 'holo', themes: { holo } },
  // Defaults so every v-select / v-text-field looks like the design without repeating props.
  defaults: {
    VSelect: { variant: 'outlined', density: 'comfortable', hideDetails: true, color: 'primary', menuIcon: 'mdi-chevron-down' },
    VTextField: { variant: 'outlined', density: 'comfortable', hideDetails: true, color: 'primary' },
    VAutocomplete: { variant: 'outlined', density: 'comfortable', hideDetails: true, color: 'primary', menuIcon: 'mdi-chevron-down' },
    VBtn: { rounded: 'lg' },
    VTooltip: { location: 'top' },
  },
})
