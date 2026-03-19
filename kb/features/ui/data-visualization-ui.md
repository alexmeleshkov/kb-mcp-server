# Data Visualization UI

**Category**: Visualization
**Related Projects**: [[db-chat-nl-master]]
**uses**: [[react]], [[react-hooks]], [[typescript]], [[chartjs]]
**Backend Features**: [[data-visualization]], [[natural-language-sql]]

---

## Overview

Automatic chart visualization for SQL query results embedded directly in chat message responses, plus a paginated `DataViewer` component for tabular browsing of large result sets. Charts are hidden by default behind a "Show Chart" toggle. Column type detection automatically determines label and numeric axes — no manual chart configuration.

**Key characteristics**:
- `QueryChart`: Bar/Line/Pie with column auto-detection, toggle-revealed, user-selectable type
- Pie chart restricted to single-dataset results
- `DataViewer`: paginated table for standalone data browsing (not in-chat)
- CSV export from `QueryResultDisplay` with timestamp filename
- Color palette anchored to Ipswich Town navy (`rgba(26, 54, 93, 0.8)`)

---

## Layout Structure

### Visual Arrangement (In-Chat Query Result)

```
┌─────────────────────────────────────────┐
│ SQL Query #1                    [CSV]   │
│ SELECT COUNT(*) ...                     │
│ ─────────────────────────────────────   │
│ 4521 rows returned                      │
│ ┌───────────────────────────────────┐   │
│ │ col1     │ col2    │ col3        │   │
│ │──────────┼─────────┼─────────────│   │
│ │ value    │ 100     │ text        │   │
│ └───────────────────────────────────┘   │
│ Showing N of M rows                     │
│                                         │
│ [📊 Show Chart]                         │
│ ┌─────────────────────────────────┐     │
│ │ [Bar] [Line] [Pie]              │     │
│ │                                 │     │
│ │     Chart.js canvas             │     │
│ └─────────────────────────────────┘     │
└─────────────────────────────────────────┘
```

**Components**:
- **`QueryResultDisplay`**: SQL code block + stats + table + CSV button + QueryChart
- **`QueryChart`**: Show/Hide toggle + chart type selector + Chart.js canvas
- **`DataViewer`**: standalone paginated table for separate data browsing context

**Placement**: Inside `ChatMessage` assistant bubbles, below the markdown response text.

---

## Visual Elements

### Main Components

**SQL Code Block** (`.sql-code pre code`):
- Syntax-highlighted via CSS, fixed-font
- Shows generated SQL query

**Result Table** (`.query-table-wrapper .query-table`):
- `thead` with column names from `query.columns`
- `tbody` with all data rows (no client-side pagination in `QueryResultDisplay`)
- `NULL` values rendered as `<span class="null-value">NULL</span>`
- `.table-truncated` message when `query.rows > query.data.length` (server truncated)

**CSV Download Button** (`.csv-download-btn`):
- Visible only when `query.success && query.columns && query.data`
- SVG download icon + "CSV" label
- Generates file: `query_result_20240315T143022.csv` (timestamp via `new Date().toISOString().slice(0,19)`)
- `toCSV()`: properly escapes cells containing commas, quotes, or newlines

**QueryChart Toggle**:
- `.chart-toggle-btn`: "📊 Show Chart" / "Hide Chart" button
- Chart area hidden until toggled
- `analyzeData()` runs on mount via `useMemo` — if returns null, renders nothing

**Chart Type Selector** (`.chart-type-selector`):
- Buttons: Bar | Line | Pie (Pie only if `datasets.length === 1`)
- Active button gets `active` class

### Interactive Elements

**User Actions**:
- "Show Chart" toggle → `setShowChart(!showChart)` → chart canvas mounts/unmounts
- Chart type buttons → `setChartType('bar' | 'line' | 'pie')` → different Chart.js component renders
- CSV download → blob download triggered via DOM manipulation

**Visual States**:
- Chart hidden: "📊 Show Chart" button visible
- Chart visible: "Hide Chart" button + type selector + chart canvas
- No chartable data: `QueryChart` renders nothing (no button shown)
- Query error: `.query-error` div shows `"Error: {message}"`

---

## Responsive Behavior

**Desktop (>1024px)**:
- Tables scroll horizontally if wider than container (`.query-table-wrapper` with `overflow-x: auto`)
- Chart fills `.chart-wrapper` with `maintainAspectRatio: false`

**Mobile (<768px)**:
- Tables and charts scroll horizontally

---

## User Flows

### Viewing Query Results

1. Assistant message completes streaming → `executedQueries[]` array populated
2. `ChatMessage` renders `QueryResultDisplay` for each query
3. Table renders immediately (all rows visible)
4. If chartable (numeric columns present): "📊 Show Chart" button appears

### Generating a Chart

1. User clicks "Show Chart" → chart area expands
2. Default type: `'bar'`
3. User clicks "Line" → `setChartType('line')` → `Line` component renders with same data
4. If single dataset: "Pie" button also visible

### Exporting CSV

1. User clicks "CSV" button in query header
2. `toCSV(query.columns, query.data)` generates CSV string
3. `Blob` created, `URL.createObjectURL` generates temporary URL
4. DOM `<a>` element clicked programmatically, then removed
5. Browser downloads file with timestamp name

---

## Integration Points

**Backend Features Used**:
- [[data-visualization]] — backend sends `columns` and `data` arrays in `tool_result` SSE events
- [[natural-language-sql]] — query results arrive via SSE streaming

**Technologies**:
- [[react-hooks]] — `useState`, `useMemo`, `useCallback` in QueryChart and QueryResultDisplay
- [[typescript]] — `ExecutedQuery` type: `{query, success, rows, columns, data, error}`
- [[chartjs]] — `Bar`, `Line`, `Pie` from `react-chartjs-2`

**Data Flow**:
- Input: `ExecutedQuery[]` from `ChatMessage.message.executedQueries`
- Processing: `analyzeData(columns, data)` → `chartData` (labels + datasets)
- Display: Chart.js canvas or tabular HTML

---

## Component Hierarchy

```
ChatMessage
└── div.executed-queries
    └── QueryResultDisplay (for each executedQuery)
        ├── div.query-header (label + CSV button)
        ├── pre.sql-code (SQL text)
        ├── div.query-stats (N rows returned)
        ├── div.query-table-wrapper (scrollable table)
        │   ├── table.query-table
        │   └── div.table-truncated (if truncated)
        └── QueryChart
            ├── button.chart-toggle-btn
            └── div.query-chart (when visible)
                ├── div.chart-type-selector
                └── div.chart-wrapper
                    └── Bar | Line | Pie
```

---

## Visual Design Patterns

**Color Usage**:
- Primary chart color: `rgba(26, 54, 93, 0.8)` — Ipswich Town navy
- 8-color palette cycles for multi-dataset charts
- Pie: all 8 colors used for per-slice coloring

**Chart configuration**:
```typescript
const chartOptions = {
  responsive: true,
  maintainAspectRatio: false,
  plugins: { legend: { position: 'top' } }
};
```

---

## Notes

- `QueryChart` uses `useMemo` for both `analysis` and `chartData` — recomputes only when query data changes
- CSV `toCSV()` handles RFC 4180 escaping: cells with commas/quotes/newlines wrapped in double quotes, internal quotes doubled
- `DataViewer` component (`DataViewer.tsx`) provides a separate paginated table view for non-chat data exploration
