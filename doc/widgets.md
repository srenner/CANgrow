# Widget Platform Developer Guide

Reference for building and maintaining widgets in `src/farm/web`. The widget
system is **self-sourcing**: a widget's status and body components acquire the
live data they need through shared composables. Pages provide identity/config
metadata only.

## 1. Core model

A widget is an instance on a `WidgetBoard`:

```text
Page
├── page data (entity metadata / page-only UI state)
└── WidgetBoard
    ├── useWidgetLayout (order, visibility, localStorage)
    └── WidgetShell × N
        ├── #icon   WidgetIcon
        ├── #status Status component (mounted in status + full)
        └── default Body component (mounted only in full)
```

Widget states:

| State | Mounted components | Subscriptions |
| --- | --- | --- |
| `dismissed` | none | none |
| `status` | `Status` only | summary topics/composables only |
| `full` | `Status` + `Body` | status topics plus body streams/charts/history |

The shell enforces mounting:

- Dismissed widgets render a compact restore row, not the status/body slots.
- Status widgets render the header plus the status footer.
- Full widgets keep `Status` mounted and add `Body` under the header.

## 2. Architecture

### Files

```text
src/farm/web/src/
├── components/widgets/
│   ├── types.ts                  widget instance interfaces + WidgetKind
│   ├── registry.ts               kind -> { status, body } components
│   ├── WidgetBoard.vue           layout/state + prop mapping
│   ├── WidgetShell.vue           card chrome and mount transitions
│   ├── WidgetIcon.vue            icon dispatch by kind
│   ├── DataRateBadge.vue         page-level aggregate kb/s badge
│   ├── icons/                    family icon components
│   ├── registries/
│   │   ├── dashboard.ts          Dashboard widget factories
│   │   ├── environment.ts        Environment page widget list
│   │   ├── nodes.ts              Nodes page widget list
│   │   └── plant.ts              Plant page widget list
│   └── kinds/<kind>/
│       ├── Status.vue            summary component
│       ├── Body.vue              expanded component
│       └── parts/                optional presentational children
└── composables/
    ├── useDashboardLive.ts       shared dashboard WebSocket/topic store
    ├── useScheduleTargets.ts     schedule topic + active targets helper
    ├── useEnvironmentLiveFeed.ts per-environment ref-counted live feed
    ├── useEnvironmentLiveCharts.ts
    ├── usePlantLiveFeed.ts       per-plant ref-counted live feed
    ├── usePlantLiveCharts.ts
    ├── usePlantHistoryData.ts    shared plant history summary + polling
    ├── useFeedRate.ts            shared chart density
    ├── useWidgetLayout.ts        persistent board layout
    └── useDataRate.ts            global received-bytes rate
```

### Contracts

**Registry** (`components/widgets/registry.ts`) maps each `WidgetKind` to a
status/body component pair only:

```ts
export interface WidgetDefinition {
  status: Component;
  body: Component;
}
```

Do not add resource declarations, data builders, or board-level data contexts to
the registry.

**Widget instances** (`components/widgets/types.ts`) extend `BoardWidget` with
the identity/config fields needed by the kind, for example:

- `EnvironmentWidget`: already-loaded `environment` metadata
- `EnvironmentLiveSensorsWidget`: `environmentId`
- `NodeWidget`: `node` plus optional linked metadata for forms/display
- `PlantLiveSensorsWidget`: `plantId`, `environmentId`, `soilMoistureRange`
- `PlantHistoryWidget`: `plantId`, `cropId`

Live data does not travel as props.

**`WidgetBoard.vue`** owns ordering, drag/drop, dismiss/restore, expand/minimize,
state visibility, and mounting. It maps widget instance config fields to component
props through `statusPropsFor()` and `bodyPropsFor()`. Adding a kind requires
updating both switches.

**`Status.vue` / `Body.vue`** take explicit typed config props, call shared
composables for live data, and keep markup in the component (extract pure
presentational children where useful). They never open sockets, timers, or
polling loops directly.

## 3. Data sourcing

### Dashboard topics

`useDashboardLive(topics)` is a module-level singleton connection/store. All
consumers share one dashboard WebSocket and cached state. Topic subscriptions are
ref-counted; the socket sends a complete `set_topics` list and closes when no
consumer remains.

Available topics:

```ts
'environments' | 'plants' | 'crops' | 'nodes' | 'snapshots' |
'plant-snapshots' | 'system-status' | 'can-summary' | 'can-frames' |
'can-node-stats' | `schedule:${number}`
```

Pass a computed topic list when topics depend on props:

```ts
const topics = computed<DashboardTopic[]>(() =>
  props.node == null
    ? []
    : ['nodes', 'can-node-stats', 'system-status'],
);
const { nodes, canNodeStats, errors, systemStatus } = useDashboardLive(topics);
```

`useDashboardLive` also exposes shared controls such as `refreshTopics`,
`canFramesPaused`, `toggleCanFramesPaused`, and `clearCanFrames`.

For an environment schedule, prefer `useScheduleTargets(() => props.environmentId)`.
It subscribes to `schedule:${id}` and returns `schedule`, `activeTargets`, and
`scheduleError`.

### Entity live feeds

- `useEnvironmentLiveCharts(environmentId, activeTargets)` builds environment
  temperature/humidity chart data and bands. Internally it uses
  `useEnvironmentLiveFeed`.
- `usePlantLiveCharts(plantId, environmentId, activeTargets)` joins plant and
  environment live feeds into chart datasets. Internally it uses
  `usePlantLiveFeed` and `useEnvironmentLiveFeed`.

Both feed composables:

- keep one ref-counted feed per entity ID at module scope;
- share one WebSocket and one initial history bootstrap across consumers;
- release/close the socket when the last consumer unmounts;
- accept `MaybeRefOrGetter` IDs, so props must be passed as getters when they can
  change.

### Persisted plant history

`usePlantHistorySummary(plantId)` in `usePlantHistoryData.ts` shares one
fetch/entry and one 60-second polling timer per plant key. It loads the 7-day
daily summary, recent events, and per-stage aggregates from
`GET /plant/{id}/summary`. `PlantHistoryStatus` and `PlantHistoryBody` both call
it; they share the same entry instead of double-fetching or double-polling.

### Data-rate accounting

- `useDataRate()` is global; the page header renders one aggregate
  `DataRateBadge`. Do not add per-widget badges.
- Record bytes in the shared transport/composable that receives the data, never
  per consumer.
- Live socket messages are recorded once per received message.
- Initial/catch-up payloads (`initial: true` dashboard topics, history bootstrap,
  persisted history fetches/polls) are excluded from the rate so expanding a
  widget or reconnecting does not spike the badge.
- New shared streams must preserve this behavior.

### Chart/time convention

Keep epoch milliseconds canonical in data and composables. `LiveChart.vue` is the
single conversion point to uPlot seconds. Chart density uses shared
`useFeedRate()`.

## 4. Wiring a widget

1. **Define the instance type** in `components/widgets/types.ts` and add it to
   `WidgetInstance`/`WidgetKind`.
2. **Create components** under `components/widgets/kinds/<kind>/`:
   - `Status.vue`: summary props, summary topics only.
   - `Body.vue`: expanded props, extra streams/charts/history.
   - Optional presentational `parts/`.
3. **Register components** in `components/widgets/registry.ts`.
4. **Map props** in `WidgetBoard.vue` (`statusPropsFor` and `bodyPropsFor`).
5. **Add icon dispatch** in `WidgetIcon.vue` and the relevant family icon.
6. **Create instances** in the page registry under `components/widgets/registries/`
   or add the kind to the page widget list/factory.
7. **Verify** types and lint on touched files (`npm run type-check`, ESLint).
   Ask before running tests/build or regenerating the API client.

### Component skeleton

```vue
<script setup lang="ts">
import { computed } from 'vue';
import type { EnvironmentPublic } from '@/api/types.gen';
import { useDashboardLive } from '@/composables/useDashboardLive';

defineOptions({ name: 'ExampleStatus' });

const props = defineProps<{
  environment: EnvironmentPublic;
}>();

const { snapshots } = useDashboardLive(['snapshots']);
const snapshot = computed(() => snapshots.value.get(props.environment.id) ?? null);
</script>

<template>
  <div class="flex flex-wrap items-center gap-x-4 gap-y-1 text-sm">
    {{ snapshot?.temperature ?? '—' }}
  </div>
</template>
```

## 5. Pages and layout

| Page | Layout key | Widgets | Reconcile ready |
| --- | --- | --- | --- |
| Dashboard | `cangrow.dashboard.v1` | dynamic environment widgets + active crops + CAN bus | inventory loaded |
| Environment detail | `cangrow.environment.v1:<id>` | environment, live sensors, node | environment loaded |
| Plant detail | `cangrow.plant.v1:<id>` | plant summary, live sensors, plant history, node | plant loaded |
| Nodes | `cangrow.nodes.v1` | dynamic node widgets + CAN bus + firmware | board data loaded |

`useWidgetLayout` persists `{ order, states, restoreStates }` and supports
reconcile. `reconcileReady` prevents pruning saved widget IDs before dynamic page
data has loaded. Keep existing storage keys, widget IDs, titles, default states,
and primary links unless intentionally migrating UX.

`WidgetBoard` emits `changed`; `Body` components that mutate persisted state emit
`changed` to trigger page reloads. Dashboard actions that need fresh topic data
call `refreshTopics` from their shared composable.

Current layout limitations (known behavior, not bugs introduced by new widgets):

- `restore()` restores a dismissed widget to `status`.
- Reordering has a drag handle only; there is no keyboard alternative yet.

## 6. Current widget kinds

| Kind | Status/Body | Main data sources |
| --- | --- | --- |
| `environment` | `kinds/environment` | dashboard `snapshots`, `nodes`, `crops`, `plants`, `plant-snapshots`, schedule |
| `environment-live-sensors` | `kinds/environment-live-sensors` | dashboard `snapshots`, schedule; environment live charts/feed |
| `can-bus` | `kinds/can-bus` | dashboard `system-status`, `can-summary`, `nodes`, `can-frames`, inventory topics; NodeMap parts self-source |
| `active-crops` | `kinds/active-crops` | dashboard `crops`, `environments`, `plants` |
| `node` | `kinds/node` | dashboard `nodes`, `can-node-stats`, `system-status`, `can-frames`, optional inventory topics |
| `firmware` | `kinds/firmware` | dashboard `nodes` |
| `plant-summary` | `kinds/plant-summary` | dashboard `plant-snapshots`, `snapshots`, schedule |
| `plant-live-sensors` | `kinds/plant-live-sensors` | dashboard `plant-snapshots`, `snapshots`, schedule; plant/environment live charts/feeds |
| `plant-history` | `kinds/plant-history` | shared `usePlantHistorySummary` |

## 7. Durability rules

- **No live data in page/container props.** Pages supply entity identity/config;
  widgets acquire live data.
- **No page-level live subscriptions** unless the page UI itself displays that
  live data. Otherwise a dismissed board keeps streams alive.
- **Use ref-counted shared composables** for any new shared connection, poll, or
  history resource. Key module-level entries by entity ID and release on last
  unmount; guard async results after release or ID changes.
- **Do not duplicate fetches/polls** between status and body for the same key.
- **Do not call `record*Bytes` per consumer.** Record once in the shared
  transport/handler.
- **Keep connections bounded.** Current pages use a shared dashboard socket plus
  at most one plant and one environment feed. If a future board can show many
  expanded widgets for distinct live entities, prefer moving entity streams onto
  the shared topic socket rather than letting sockets scale per widget.
- **Handle loading/empty/error states locally.** Dashboard errors come from the
  shared `errors` map; composables log unexpected failures and widgets show
  fallbacks.
- **Preserve API boundaries.** Use generated SDK only; never edit `src/api/**/*.gen.ts`.
- **Follow repo rules.** Read `AGENTS.md` and `src/farm/web/AGENTS.md`; ask before
  tests/build, dependency changes, client regeneration, or git state changes.
