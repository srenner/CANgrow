# AGENTS.md — Farm Web

Inherits `../../AGENTS.md`.

## Stack

Vue 3 + TypeScript + Vite, Tailwind CSS 4, DaisyUI, uPlot, Pinia, and a generated
OpenAPI client.

## Commands

Ask before installing dependencies, starting the dev server, running tests, or
regenerating the client.

```bash
cd src/farm/web
npm ci
npm run dev
npm run type-check
npm run lint
npm run test:unit -- --run
npm run build
```

## Rules

- Use `<script setup lang="ts">` and the Composition API.
- No new `any`. Keep TypeScript strict.
- **Never edit** `src/api/**/*.gen.ts`; regenerate with `npm run openapi-ts`.
- Call the API through the generated SDK only.
- uPlot expects **seconds**. Convert once at the chart boundary from canonical
  milliseconds.
- Put reusable state in composables; reserve Pinia for app-wide state.
- Use Tailwind/DaisyUI; support light and dark mode.
- Add `alt` text and form labels.
- Remove debug `console.log` and dead components before finishing.
- If a runtime package is imported, declare it in `dependencies` (for example,
  the generated client imports `axios`).

## Known issue

- `LiveChart.vue` renders the initial series in milliseconds and later updates in
  seconds. Keep milliseconds canonical and convert once at the chart boundary;
  do not replicate the current mixed handling.

## Testing

Add or rewrite tests only when explicitly asked. When asked, use Vitest + Vue
Test Utils and mock `window.matchMedia`.
