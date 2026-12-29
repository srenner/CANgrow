# Widget Architecture and Catalog

Reference for the Vue widget system in `src/farm/web`. This documents the current
working tree: shared board infrastructure, the three widget families, every
widget and supporting component, and review findings.

## 1. Core model

A **widget** is a card rendered by `WidgetBoard` on one of three pages:

- **Dashboard** (`pages/Dashboard.vue`)
- **Environment detail** (`pages/EnvironmentDetail.vue`)
- **Plant detail** (`pages/PlantDetail.vue`)

Each widget has three possible states:

| State | Rendering |
| --- | --- |
| `dismissed` | Compact one-line row with icon, title, drag handle, and restore button |
| `status` | Header plus the always-visible status-summary footer; body hidden |
| `full` | Header plus body content plus status-summary footer |

Widgets are not data containers. With the exception of the Dashboard widgets,
pages own data loading and pass props into presentational widget components.

## 2. Architecture

```text
Page
├── data composables / stores (page-specific or shared dashboard store)
└── WidgetBoard
    ├── useWidgetLayout (localStorage persistence, ordering, reconciliation)
    └── WidgetShell × N
        ├── #icon    slot (family icon component)
        ├── #status  slot (collapsed summary component)
        └── default  slot (full-body component, only mounted in `full`)
```

### Shared board layer

- `components/widgets/types.ts` defines `BoardWidget`: `id`, `kind`, `title`,
  `defaultState`, and optional `primaryLink` (`{ to, label?, ariaLabel? }`) for a
  widget-level navigation link.
- `components/widgets/WidgetBoard.vue` renders an ordered vertical list of
  `WidgetShell`s. It owns:
  - layout state through `useWidgetLayout(scopeKey)`;
  - native HTML drag-and-drop reordering using before/after drop indicators;
  - scoped slots (`icon`, `status`, default) parameterized by the widget.
- `components/widgets/WidgetShell.vue` owns the card chrome and controls:
  - drag handle, header/title button, expand/minimize chevron, dismiss button;
  - dismissed compact row with restore button;
  - animated body mount/unmount (140 ms height/opacity transition);
  - status footer always visible while not dismissed.
- `composables/useWidgetLayout.ts` defines:
  - `WidgetState = 'dismissed' | 'status' | 'full'`;
  - persisted shape `{ order, states, restoreStates }`;
  - safe loading/validation, fallback to empty layout, and localStorage writes;
  - default order resolution (`orderedIds`), state lookup (`stateFor`), state
    updates, dismiss, restore, reorder, and `reconcile`.
- `reconcile()` drops widget IDs no longer present and preserves saved order for
  remaining IDs. `reconcileReady` prevents pruning before dynamic data loads:
  - Dashboard: `dataLoaded` (environments, plants, crops loaded).
  - Environment detail: `!!environment`.
  - Plant detail: `!!plant`.
- `components/widgets/DataRateBadge.vue` is page-level telemetry (bytes/second
  over the last 5 seconds), shown in each page title's action area; it is not a
  board widget.

### Layout scopes

| Page | Storage key | Notes |
| --- | --- | --- |
| Dashboard | `cangrow.dashboard.v1` | Constant `DASHBOARD_LAYOUT_STORAGE_KEY` |
| Environment detail | `cangrow.environment.v1:<environmentId>` | One saved layout per environment |
| Plant detail | `cangrow.plant.v1:<plantId>` | One saved layout per plant |

### Data flow patterns

Two patterns coexist:

1. **Detail-page widgets are page-driven.** The page runs composables
   (`useEnvironmentPage`, `useEnvironmentSchedule`, `useEnvironmentLiveCharts`,
   `usePlantPage`, `usePlantHistoryData`, `usePlantLiveCharts`) and passes data
   into presentational widget components through props. Widgets only emit UI
   intents (for example, `change-crop`).
2. **Dashboard widgets self-fetch.** Dashboard widgets subscribe through
   `useDashboardLive(topics)`, a module-level shared store with refcounted topic
   subscriptions. It maintains one dashboard WebSocket, sends `set_topics`, and
   falls back to HTTP polling plus a CAN frame WebSocket when disconnected.
   Multiple widgets subscribing to the same topic share transport and cached
   state.

Chart widgets share a separate singleton `useFeedRate()` (chart density). The
feed rate survives navigation and resets on reload. `LiveChart.vue` is the only
place canonical millisecond timestamps are converted to uPlot seconds.

### Directory organization

```text
src/farm/web/src/
├── components/
│   ├── widgets/
│   │   ├── types.ts
│   │   ├── WidgetBoard.vue
│   │   ├── WidgetShell.vue
│   │   └── DataRateBadge.vue
│   ├── dashboard/
│   │   ├── NodeDiagram.vue
│   │   └── widgets/
│   │       ├── registry.ts
│   │       ├── WidgetIcon.vue
│   │       ├── EnvironmentStatus.vue / EnvironmentFullView.vue
│   │       ├── NodeMapStatus.vue / NodeMapFullView.vue
│   │       └── CanBusStatus.vue / CanBusTerminal.vue
│   ├── environment/widgets/
│   │   ├── registry.ts
│   │   ├── EnvironmentWidgetIcon.vue
│   │   ├── EnvironmentSummaryWidget.vue / EnvironmentSummaryStatus.vue
│   │   ├── StageScheduleWidget.vue / StageScheduleStatus.vue
│   │   ├── EnvironmentLiveSensorsWidget.vue / EnvironmentLiveSensorsStatus.vue
│   │   ├── EnvironmentLiveChartWidget.vue
│   │   └── EnvironmentLiveValueStatus.vue
│   └── plant/widgets/
│       ├── registry.ts
│       ├── PlantWidgetIcon.vue
│       ├── PlantSummaryWidget.vue / PlantSummaryStatus.vue
│       ├── LiveSensorsWidget.vue / LiveSensorsStatus.vue
│       ├── PlantHistoryWidget.vue / PlantHistoryStatus.vue
│       ├── LiveMoistureWidget.vue / LiveMoistureStatus.vue
│       ├── LiveTemperatureWidget.vue / LiveTemperatureStatus.vue
│       └── ReadingsByStageWidget.vue / ReadingsByStageStatus.vue
└── composables/
    ├── useWidgetLayout.ts
    ├── useDashboardLive.ts
    ├── useFeedRate.ts
    ├── useEnvironmentLiveCharts.ts / useEnvironmentLiveFeed.ts
    ├── usePlantLiveCharts.ts / usePlantLiveFeed.ts
    └── usePlantHistoryData.ts
```

### Registration and defaults

The registries hold **metadata only**; component selection still lives in each
page's template as `v-if`/`v-else-if` branches on `widget.kind`.

| Family | Registry | Widgets | Default states |
| --- | --- | --- | --- |
| Dashboard | `dashboard/widgets/registry.ts` | Dynamic `environment` widgets plus `node-map`, `can-bus` | environment: `status`; node-map: `full`; can-bus: `dismissed` |
| Environment | `environment/widgets/registry.ts` | `environment-summary`, `stage-schedule`, `live-sensors`, `node` | All `full` |
| Plant | `plant/widgets/registry.ts` | `plant-summary`, `live-sensors`, `plant-history`, `node` | All `full` |

Dashboard environment widgets are created only for active environments that
contain at least one plant. Their IDs are `environment:<id>`.

## 3. Shared component details

### `WidgetBoard.vue`

- Props: `widgets: readonly T[]`, `scopeKey: string`, `reconcileReady?: boolean`.
- Watches `[reconcileReady, widgetIdsKey]` and calls `reconcile()` when ready.
- Computes display order by filtering the persisted order to currently supplied
  IDs, then appending new IDs in registry order.
- Implements drag start/end, drag-over position detection (top/bottom half of the
  hovered widget), drag leave containment checks, and drop reordering.
- Passes state and drag props into each `WidgetShell`; translates shell events to
  `useWidgetLayout` operations.

### `WidgetShell.vue`

- Props: `widgetId`, `title`, `state`, optional `primaryLink`, `dragging`, and
  `dropPosition`. When `primaryLink` is set, an external-link icon button appears
  in the header and dismissed row; an optional `label` renders as text beside it.
- Emits: `expand`, `minimize`, `dismiss`, `restore`, `drag-start`, `drag-end`.
- Header title and chevron both toggle between `status` and `full`.
- Body slot is rendered only in `full`; status slot is always rendered for
  `status` and `full`; icon slot is reused in the dismissed row.
- Accessibility tradeoff noted in code: reordering is mouse drag-handle only,
  with no keyboard alternative.

### `useWidgetLayout.ts`

- `stateFor(id, defaultState)` falls back to registry default.
- `setState()` updates state and records non-dismissed state in `restoreStates`.
- `dismiss(id, defaultState)` captures the current non-dismissed state into
  `restoreStates`, then sets `dismissed`.
- `restore(id)` currently always sets `status` (see review findings).
- `orderedIds()` preserves saved order, ignores unknown/stale IDs, de-duplicates,
  and appends missing IDs in default order.
- `reconcile()` rewrites order and deletes state entries for IDs no longer
  supplied, persisting if anything changed.

## 4. Dashboard widgets

Dashboard widgets live in `components/dashboard/widgets/`. The page dynamically
builds the widget list, renders `WidgetIcon` by kind, and switches between status
and full components.

### `environment:<id>` — Environment

- **Kind / title / default:** `environment`; environment name; `status`.
- **Primary link:** links to the environment detail page (`/environment/<id>`).
- **Files:** `EnvironmentStatus.vue` (status), `EnvironmentFullView.vue` (full),
  `WidgetIcon.vue` (icon).
- **Data:** self-subscribes through `useDashboardLive`.
- **Icon:** raw greenhouse SVG asset (`assets/ai/placeholder-greenhouse.svg`).
- **Status view:**
  - Topics: `snapshots`, `nodes`, `crops`, `plants`,
    `schedule:<environmentId>`.
  - Shows node connectivity dot/label, temperature and humidity with `RangeBar`
    against active stage target tolerance, light and heat on/off dots, plant
    count, and a consolidated live error.
- **Full view:**
  - Topics: `crops`, `plants`, `nodes`, `plant-snapshots`,
    `schedule:<environmentId>`.
  - Shows today's and tomorrow's light schedule via `LightScheduleBar`.
  - Embeds `EnvironmentCard` with `embedded`.
  - Renders a grid of plant links with connectivity icon, moisture, and soil
    temperature; `—` while waiting or on sensor fault.
  - Runs a local 1-second clock to age node `last_seen_at` connectivity.
  - Links to plant detail pages and receives plant contents from
    `buildEnvironmentContents`.
- **Notes:** status and full views independently subscribe to overlapping topics;
  refcounting in `useDashboardLive` deduplicates the underlying transport.

### `node-map` — Node map

- **Kind / title / default:** `node-map`; `Node map`; `full`.
- **Files:** `NodeMapStatus.vue`, `NodeMapFullView.vue`, `WidgetIcon.vue`, plus
  supporting `components/dashboard/NodeDiagram.vue`.
- **Data:** self-subscribes through `useDashboardLive`.
- **Icon:** inline custom SVG node diagram glyph.
- **Status view:**
  - Topics: `nodes`, `system-status`.
  - Shows service status badge/dot, active node count and online count,
    discovered count, empty state, and live errors.
- **Full view:**
  - Topics: `nodes`, `environments`, `plants`, `crops`, `system-status`.
  - Renders `NodeDiagram` and handles its actions:
    - `place-plant`: creates a plant via `PlantService.createPlant`, marks a
      discovered node assigned via `NodeService.updateNode`, then refreshes
      topics.
    - `create-environment`: creates an environment via
      `EnvironmentService.createEnvironment`, marks a discovered node assigned,
      then refreshes topics.
  - Tracks busy/error state for actions.
  - Freezes displayed data while dragging (`watchEffect` skips updates when
    `dragging` is true) so live heartbeats do not re-render and cancel a drag.

### `can-bus` — CAN bus

- **Kind / title / default:** `can-bus`; `CAN bus`; `dismissed`.
- **Files:** `CanBusStatus.vue`, `CanBusTerminal.vue`, `WidgetIcon.vue`.
- **Data:** self-subscribes through `useDashboardLive`; availability is derived
  from `system-status` via `canBusUnavailableMessage`.
- **Icon:** `CanChipGlyph` inline SVG.
- **Status view:**
  - Always subscribes to `system-status`; adds `can-summary` only while the CAN
    service is available.
  - Shows online dot, frames per second, or unavailable message; shows summary
    error when present.
- **Full view (`CanBusTerminal.vue`):**
  - Starts with `system-status`, `nodes`; adds `can-frames` only while available.
  - Displays a scrollable monospace log of RX/TX frames with timestamp, sender,
    CAN ID, DLC, data bytes, and label.
  - Resolves senders from node `node_id` and highlights new-node registration
    frames (`frameClass 0`, `subtype 1`) with the token hash.
  - Auto-follows the tail unless the user scrolls up; provides "Jump to latest".
  - Toolbar: copy formatted frames, pause/resume (`toggleCanFramesPaused`),
    clear (`clearCanFrames`).
  - Pause/clear/frame buffer state lives in the shared dashboard store (max frame
    buffer is capped by `MAX_CAN_BUS_FRAMES`).
  - Keeps row striping stable across trimming with a `WeakMap` keyed by frame.

## 5. Environment detail widgets

Static registry order and defaults are in
`components/environment/widgets/registry.ts`. Scope key is
`cangrow.environment.v1:<environmentId>`. The page supplies all data props.

### `environment-summary` — Environment Summary

- **Kind / default:** `environment-summary`; `full`.
- **Icon:** `EnvironmentWidgetIcon` uses `HomeModernIcon`.
- **Full (`EnvironmentSummaryWidget.vue`):**
  - Props: latest `record` (`EnvironmentHistoryPublic | null`), `cropLabel`,
    optional `temperatureRange`, `humidityRange`.
  - Emits `change-crop`; the page opens `PrimaryCropDialog`.
  - Shows crop label plus "Change" action, then pill/chips for Light, Heat,
    Temp, Humid with icons, status dots, numeric formatting, and optional
    `RangeBar` for targets.
  - Shows a waiting message when no reading exists.
- **Status (`EnvironmentSummaryStatus.vue`):**
  - Compact one-line Light/Heat/Temp/Humid summary plus "as of" formatted
    datetime when a record exists.
- **Data:** page passes `charts.latestReading`, current crop/stage label from
  `environment` + active schedule, and target ranges from
  `useEnvironmentLiveCharts`.

### `stage-schedule` — Stage Schedule

- **Kind / default:** `stage-schedule`; `full`.
- **Icon:** `CalendarDaysIcon`.
- **Full (`StageScheduleWidget.vue`):**
  - Props: active `schedule`, active target `activeTargets`.
  - Shows stage name and Mon–Sun light bands using `LightScheduleBar`.
  - Marks current minute on the active day; toggle between all days and today
    only (enabled when active targets exist).
  - Shows "No active stage schedule" / "No light bands scheduled" fallbacks.
- **Status (`StageScheduleStatus.vue`):**
  - Stage name or "No active stage".
- **Data:** page passes `useEnvironmentSchedule` results.

### `live-sensors` — Live Sensors

- **Kind / default:** `live-sensors`; `full`.
- **Icon:** `SignalIcon`.
- **Full (`EnvironmentLiveSensorsWidget.vue`):**
  - Props: temperature chart data/series/time-region bands/value bands; humidity
    chart data/series/value bands; shared `xRange`.
  - Two chart sections (Temperature with relay bands; Humidity without time
    bands), each using `EnvironmentLiveChartWidget`.
  - Bottom `RateSlider` bound to shared `useFeedRate`.
- **Status (`EnvironmentLiveSensorsStatus.vue`):**
  - Renders `EnvironmentLiveValueStatus` for temperature and humidity; displays
    one decimal or `—`.
- **Supporting components:**
  - `EnvironmentLiveChartWidget.vue`: thin wrapper around `LiveChart` with
    pass-through props and default `maxHeight: 200`.
  - `EnvironmentLiveValueStatus.vue`: reusable `label value unit` formatter.
- **Data:** page passes `useEnvironmentLiveCharts` output (live feed bootstrap +
  WebSocket, downsampling, target value bands, relay bands) and shared feed rate.

### `node` — Node

- **Kind / default:** `node`; `full`.
- **Icon:** `CpuChipIcon`.
- Reuses the shared `NodeStatus` and `NodeWidget` components for the linked
  environment node, including firmware, CAN node statistics, and recent frames.
- Shows a "No node linked" fallback when the environment has no node.

## 6. Plant detail widgets

Static registry order and defaults are in `components/plant/widgets/registry.ts`.
Scope key is `cangrow.plant.v1:<plantId>`. The page supplies all data props.

### `plant-summary` — Plant Summary

- **Kind / default:** `plant-summary`; `full`.
- **Icon:** `PlantWidgetIcon` uses `InformationCircleIcon`.
- **Full (`PlantSummaryWidget.vue`):**
  - Props: latest `reading`, linked `environment`, `node`,
    `environmentTemperature`, `environmentHumidity`.
  - Shows environment link, CAN connectivity pill via `CanNodeIcon` and
    `nodeConnectivity`, soil moisture (formatted + raw tooltip), soil
    temperature, environment temperature, environment humidity, and sensor
    fault badge.
  - Shows waiting message when no plant reading exists.
- **Status (`PlantSummaryStatus.vue`):**
  - One-line environment name, soil moisture, soil temperature, environment
    temperature/humidity, and sensor fault notice.
- **Data:** page passes latest live plant reading or latest persisted history
  fallback, plus values from `usePlantLiveCharts`.

### `live-sensors` — Live Sensors

- **Kind / default:** `live-sensors`; `full`.
- **Icon:** `SignalIcon`.
- **Full (`LiveSensorsWidget.vue`):**
  - Props: temperature chart data/series/time bands/value bands; moisture chart
    data/series/value bands; optional moisture axis ranges; shared `xRange`.
  - Temperature section uses `LiveTemperatureWidget`; Moisture section uses
    `LiveMoistureWidget`; bottom `RateSlider` bound to shared `useFeedRate`.
- **Status (`LiveSensorsStatus.vue`):**
  - Composes `LiveTemperatureStatus` and `LiveMoistureStatus` showing latest
    environment temperature/humidity and soil temperature/moisture.
- **Supporting components:**
  - `LiveTemperatureWidget.vue`: `LiveChart` wrapper passing `bands` and
    `valueBands`.
  - `LiveMoistureWidget.vue`: `LiveChart` wrapper passing `valueBands` and
    `axisRanges` (used for configured moisture axis range).
  - `LiveTemperatureStatus.vue`: env temp / soil temp formatted text.
  - `LiveMoistureStatus.vue`: env humidity / soil moisture formatted text.
- **Data:** page passes `usePlantLiveCharts` output, which joins plant and
  environment live feeds by nearest timestamp (within 5 s), applies shared
  downsampling/feed rate, and computes target bands and relay bands. Page also
  computes the moisture axis range from configured soil range or live data.

### `plant-history` — Plant History

- **Kind / default:** `plant-history`; `full`.
- **Icon:** `ClockIcon`.
- **Full (`PlantHistoryWidget.vue`):**
  - Props: `records` newest-first, aggregated `stages`.
  - "Readings by stage" section renders `ReadingsByStageWidget`.
  - "History" section renders a scrollable table (max height 20rem) with sticky
    header: time, soil moisture, soil temperature.
  - Empty state when no persisted history exists.
- **Status (`PlantHistoryStatus.vue`):**
  - Composes `ReadingsByStageStatus` (stage count) plus reading count.
- **Supporting components:**
  - `ReadingsByStageWidget.vue`: table of stage name, period, reading count,
    moisture average/min/max, soil temperature average/min/max.
  - `ReadingsByStageStatus.vue`: stage count label.
- **Data:** page passes `usePlantHistoryData`, which loads plant history
  (limit 5000) and crop stage history, computes stage summaries by timestamp
  window, provides latest history fallback, and refreshes every 60 seconds.

### `node` — Node

- **Kind / default:** `node`; `full`.
- **Icon:** `CpuChipIcon`.
- Reuses the shared `NodeStatus` and `NodeWidget` components for the linked
  plant node, including firmware, CAN node statistics, and recent frames.
- Shows a "No node linked" fallback when the plant has no node.

## 7. Icons and conventions

- Dashboard `WidgetIcon` switches on `WidgetKind`: greenhouse SVG, inline node
  map SVG, or `CanChipGlyph`.
- Environment `EnvironmentWidgetIcon` switches on `EnvironmentWidgetKind`:
  home, calendar, signal, or chip.
- Plant `PlantWidgetIcon` switches on `PlantWidgetKind`: information, signal,
  clock, or chip.
- Full-body content convention: widgets add their own top padding (`pt-4`) or
  spacing wrappers because `WidgetShell` supplies horizontal/bottom padding only.
- Status footers use a shared wrapping flex-row style: label/value pairs with
  `gap-x-4 gap-y-1`, muted gray text, tabular numerals for readings.
- Detail widgets are presentational and take explicit props; no widget calls the
  API directly except Dashboard's `NodeMapFullView` (node assignment actions).
- Dark mode is handled with paired Tailwind `dark:` classes; icons and chart
  colors use CSS variables where applicable.

## 8. Review findings and recommendations

Observations only; no code changes were made as part of this document.

### Strengths

- Shared `WidgetBoard`/`WidgetShell`/`useWidgetLayout` give all three pages the
  same collapse, dismiss, restore, reorder, and persistence behavior.
- Scoped layout keys isolate saved layouts per environment/plant.
- `reconcileReady` avoids deleting saved layout state while dynamic data loads.
- Detail-page widgets are mostly pure and prop-driven, which keeps data loading
  and widget rendering separate.
- Shared dashboard topics, refcounted subscriptions, WebSocket fallback, and
  shared chart feed rate avoid duplicate transport connections.

### Gaps and inconsistencies

1. **Restore ignores saved previous state.** `dismiss()` persists the prior state
   in `restoreStates`, but `restore()` always calls `setState(id, 'status')`.
   A dismissed `full` widget restores collapsed; `restoreStates` is effectively
   write-only. Either restore the saved state or remove the unused field.
2. **Naming diverges between dashboard and detail widgets.** Dashboard uses
   `*Status` + `*FullView` (and `CanBusTerminal` instead of `CanBusFullView`)
   and defines a kind-definition map in its registry. Environment/plant use
   `*Widget` + `*Status` and plain metadata arrays. Standardizing naming would
   make the families easier to scan.
3. **Component mapping is duplicated in page templates.** Registries do not
   resolve components; every page repeats an icon dispatch and `v-if`/`v-else`
   component ladder. Adding a widget requires editing registry, page template,
   and icon component. A central definition map could remove drift, though the
   current explicit approach is easy to follow.
4. **Two data-loading architectures coexist.** Dashboard widgets self-subscribe
   via `useDashboardLive`; detail widgets receive props from page composables.
   This is defensible (dashboard widgets are independently composed, detail
   pages own one entity), but it means dashboard status and full components
   maintain separate projections of overlapping data (for example,
   `EnvironmentStatus` and `EnvironmentFullView`). Refcounted topics share
   transport, not derived state or error reporting.
5. **Thin pass-through wrappers add indirection.** `EnvironmentLiveChartWidget`,
   `LiveTemperatureWidget`, and `LiveMoistureWidget` mostly forward props to
   `LiveChart`. They enforce consistent chart configuration/axis behavior, but
   could be consolidated or renamed as chart preset components.
6. **Inconsistent error surfacing outside the dashboard store.** Detail data
   composables generally log errors (`console.error`) and show fallback/empty
   state, while dashboard widgets surface `errors` in status/footer text. For
   example, plant history and schedule load failures are not shown in the
   widget UI.
7. **Accessibility gap in reordering.** Drag handles are mouse/touch oriented;
   the shell comment acknowledges there is no keyboard reorder alternative.
8. **No widget-specific tests.** The only web test is the template
   `App.spec.ts`; layout reconciliation, state transitions, and widget renders
   are untested.
9. **Icon dispatch is repetitive.** Each family has its own icon switch, and
   dashboard uses a `v-html` raw SVG for the environment glyph. Works today, but
   adding widget kinds requires keeping three icon components and the dashboard
   registry in sync.

## 9. Adding a widget checklist

1. Add metadata (`id`, `kind`, `title`, `defaultState`) to the family registry;
   for dashboard, add the kind definition and widget descriptor.
2. Create full (`*Widget`/`*FullView`) and collapsed (`*Status`) components.
3. Add an icon branch to the family icon component.
4. Wire the page's `#status` and default slots for the new kind.
5. If dashboard-backed, subscribe only to the topics the widget needs via
   `useDashboardLive`; if page-backed, add/extend a composable and pass props.
6. Follow the chart time rule: keep milliseconds in data/composables and let
   `LiveChart.vue` convert to seconds once.
7. Confirm layout persistence, dismissal/restore, drag reorder, empty/loading
   states, dark mode, and accessible labels.
