# Chart.js

**Category**: Library / Data Visualization
**Website**: https://www.chartjs.org
**Documentation**: https://www.chartjs.org/docs/latest

---

## Overview

Chart.js is used via the `react-chartjs-2` wrapper to render auto-detected Bar, Line, and Pie charts directly inside chat message bubbles when SQL query results are chartable.

---

## db-chat-nl-master Implementation

**Role**: Render SQL query results as interactive charts (Bar/Line/Pie) embedded in chat messages.

**File**: `frontend/src/components/QueryChart.tsx`

**Registration** (module-level, required by Chart.js v3+):
```typescript
ChartJS.register(
  CategoryScale, LinearScale, BarElement, LineElement, PointElement,
  ArcElement, Title, Tooltip, Legend
)
```

**Chart Type Detection** (`analyzeData` function):
- Scans columns for the first string column → used as the label axis
- Scans columns for numeric columns (or string-coercible to `parseFloat`) → used as datasets
- If no numeric columns found, returns `null` (no chart rendered at all)
- Pie chart only shown when there is exactly 1 dataset

**Color Palette** (defined as `CHART_COLORS` array):
- 8 colors from Ipswich Town branding: primary blue `rgba(26, 54, 93, 0.8)`, accent blue `rgba(49, 130, 206, 0.8)`, green, yellow, red, purple, orange, light blue
- For Pie: each slice gets a distinct color from the array (`CHART_COLORS.slice(0, data.length)`)
- For Bar/Line: color cycles via `i % CHART_COLORS.length`

**UI Interaction**:
- Chart hidden by default; revealed via "Show Chart" toggle button
- Chart type switcher: Bar / Line / Pie (Pie only available for single-dataset results)
- `responsive: true`, `maintainAspectRatio: false` — fits within chat bubble container

**Integration Point**: `QueryChart` receives an `ExecutedQuery` prop (from `useChat.ts` → passed via `ChatMessage.tsx`). Only renders if `query.columns` and `query.data` are present and chartable.

---

## Related

**Used in projects**: [[db-chat-nl-master]]
**Features**: [[data-visualization]], [[data-visualization-ui]]
**Technologies often used with**: [[react]], [[react-hooks]], [[typescript]]
