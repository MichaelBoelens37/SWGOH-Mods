# PR03 Requirements & Rubric (CSDS 221)

## Assignment summary (from the PR03 instructions)
- Build a full stack application with a **frontend, backend, and database system hosted on the cloud**.
  Any technology or cloud service is allowed.
- Type: game, info-graphic, or **utility** (this project is a utility).
- AI integration is "highly recommended" but **not required and not graded**; the instructions mean real ML
  work (e.g. PyTorch, training on custom data), not calling an LLM API.
- The app must be deployed on the internet (GitHub Pages, Render, etc. are listed as acceptable hosts).
- Submit the live link on Apollo's PR03 submission slab. Deadline = the slab's "end" attribute.

## Grading use cases (total 100)

| ID | Name | Pts | Criterion | How this project meets it |
|---|---|---|---|---|
| use#101 | full stack | 50 | App has a frontend, backend, and database | Vue/Vuetify on Pages → FastAPI on Render → MongoDB Atlas; DB is used for reads AND writes |
| use#102 | quality | 5 | Overall quality (avg = 8/10, above avg = 9/10, masterpiece = 10/10) | Tests, clean layering, polished UI |
| use#103 | bugs | 10 | F12 console shows no red errors after any event | Favicon, CORS config, handled promises, Phase 7 click-through |
| use#125 | originality | 5 | Creativity of idea (tic tac toe = 5/10, Elon Musk tracker = 10/10) | Niche real-user tool with weekly change tracking |
| use#126 | intuition | 5 | Easy to use, needs very little instruction | No login, obvious filters, labeled panels |
| use#127 | installation | 15 | No special install steps; app runs on start | Static link; wake-up overlay + keep-alive ping for Render cold start |
| use#128 | user interface | 5 | UI clean, organized, presentable | Vuetify components, consistent layout |
| use#129 | value | 5 | Entertaining, replay value, or has a purpose (saves time / automates) | Automates checking swgoh.gg for mod changes across ~343 characters |
