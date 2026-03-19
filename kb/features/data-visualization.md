# Data Visualization

**uses**: [[chartjs]], [[react-hooks]], [[typescript]]

---

## Overview

Automatic chart generation embedded in SQL query result displays. After each successful query, `QueryChart` analyzes result column types to determine if the data is chartable, and offers Bar/Line/Pie chart rendering via Chart.js. Charts are hidden by default with a "Show Chart" toggle.

**Key characteristics**:
- Column type inspection: finds first string column as label axis, all numeric columns as datasets
- Chartability gate: if no numeric columns found, renders nothing
- Pie chart only available for single-dataset results
- Chart type toggle (Bar/Line/Pie) with persistent state per query result
- Color palette: 8 colors starting with Ipswich Town navy `rgba(26, 54, 93, 0.8)`

---

## File Structure

```
frontend/src/
  components/
    QueryChart.tsx         # QueryChart component — Chart.js Bar/Line/Pie
    ChatMessage.tsx        # QueryResultDisplay — embeds QueryChart below result table
```

---

## Implementation Patterns

### 1. Column Analysis (QueryChart.tsx — analyzeData)

```typescript
function analyzeData(columns: string[], data: unknown[][]) {
  // Label column: first column where any row has typeof string
  const labelColIndex = columns.findIndex((_, idx) =>
    data.some(row => typeof row[idx] === 'string' && row[idx] !== null)
  );

  // Numeric columns: all where any row is number or parseable string
  const numericColIndices = columns.filter((_, idx) =>
    data.some(row => typeof row[idx] === 'number' ||
      (typeof row[idx] === 'string' && !isNaN(parseFloat(row[idx]))))
    && idx !== labelColIndex
  );

  if (numericColIndices.length === 0) return null;
  return { labelColIndex, numericColIndices, ... };
}
```

If `analyzeData` returns `null`, the `QueryChart` component renders nothing.

### 2. Chart Colors

```typescript
const CHART_COLORS = [
  'rgba(26, 54, 93, 0.8)',    // Ipswich Town navy (primary)
  'rgba(49, 130, 206, 0.8)',  // Accent blue
  'rgba(56, 161, 105, 0.8)',  // Green
  'rgba(214, 158, 46, 0.8)',  // Yellow
  'rgba(229, 62, 62, 0.8)',   // Red
  'rgba(128, 90, 213, 0.8)',  // Purple
  'rgba(237, 137, 54, 0.8)',  // Orange
  'rgba(66, 153, 225, 0.8)',  // Light blue
];
```

Pie charts get per-slice colors (all 8 colors used for data points). Bar/Line get per-dataset color (one color per dataset, cycling through array).

### 3. Chart Registration

```typescript
ChartJS.register(
  CategoryScale, LinearScale, BarElement, LineElement,
  PointElement, ArcElement, Title, Tooltip, Legend
);
```
All Chart.js components registered at module level (required for tree-shaking).

### 4. QueryResultDisplay (ChatMessage.tsx)

- Renders SQL code block + row count stats
- Shows paginated result table (all rows, no client-side pagination in this component)
- CSV download button: `Blob + URL.createObjectURL` download with timestamp filename `query_result_YYYYMMDDTHHMMSS.csv`
- Embeds `<QueryChart query={query} />` below the table

---

## Dependencies

**Frontend NPM packages**:
- `chart.js` — chart rendering
- `react-chartjs-2` — React wrapper for Chart.js (Bar, Line, Pie components)

---

## ### db-chat-nl-master Implementation

- Chart hidden by default — user clicks "Show Chart" to reveal (avoids visual clutter in chat)
- Pie chart restricted to single-dataset results (prevents confusing multi-series pies)
- `responsive: true, maintainAspectRatio: false` — charts fill `.chart-wrapper` container
- CSV export generates filename like `query_result_20240315T143022.csv`
- `memo` wrapping on `ChatMessage` prevents re-render during streaming
