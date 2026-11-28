import { createApp } from 'vue'
import App from './App.vue'
import vuetify from './plugins/vuetify'

// Self-hosted fonts (bundled by Vite, so no request to Google at runtime).
import '@fontsource/orbitron/600.css'
import '@fontsource/orbitron/700.css'
import '@fontsource/chakra-petch/500.css'
import '@fontsource/chakra-petch/600.css'
import '@fontsource/inter/400.css'
import '@fontsource/inter/400-italic.css'
import '@fontsource/inter/500.css'
import '@fontsource/inter/600.css'
import './styles/main.css'

createApp(App).use(vuetify).mount('#app')
