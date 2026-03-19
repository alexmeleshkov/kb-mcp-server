# Auto-Detecting Chart Type from SQL Result Schema (Chart.js)

**Language**: typescript
**Technology**: chartjs
**Feature**: data-visualization
**Source project**: db-chat-nl-master
**Key files**: frontend/src/components/QueryChart.tsx

---

## Overview

A React component that receives raw SQL query results (columns + data rows) and
automatically decides whether to render a Bar, Line, or Pie chart — without any manual
chart configuration. Column type inspection (`analyzeData`) identifies the first
string-typed column as labels and all numeric columns as datasets. Pie charts are
restricted to single-dataset results to avoid visually meaningless multi-series pies.
The chart is hidden by default behind a toggle button so it does not clutter the chat UI
when the user wants to see only the raw table.

## Code

```typescript
// frontend/src/components/QueryChart.tsx

import { useState, useMemo } from 'react';
import {
  Chart as ChartJS,
  CategoryScale, LinearScale, BarElement, LineElement,
  PointElement, ArcElement, Title, Tooltip, Legend,
} from 'chart.js';
import { Bar, Line, Pie } from 'react-chartjs-2';
import type { ExecutedQuery } from '../types/chat';

ChartJS.register(
  CategoryScale, LinearScale, BarElement, LineElement,
  PointElement, ArcElement, Title, Tooltip, Legend
);

type ChartType = 'bar' | 'line' | 'pie';

// Ipswich Town navy palette — arbitrary but consistent
const CHART_COLORS = [
  'rgba(26, 54, 93, 0.8)',   // Primary navy
  'rgba(49, 130, 206, 0.8)', // Accent blue
  'rgba(56, 161, 105, 0.8)', // Green
  'rgba(214, 158, 46, 0.8)', // Yellow
  'rgba(229, 62, 62, 0.8)',  // Red
  'rgba(128, 90, 213, 0.8)', // Purple
  'rgba(237, 137, 54, 0.8)', // Orange
  'rgba(66, 153, 225, 0.8)', // Light blue
];
const CHART_BORDERS = CHART_COLORS.map(c => c.replace('0.8', '1'));

/**
 * Analyze raw SQL result columns/rows to determine chart feasibility.
 * Returns null if the data cannot be meaningfully charted.
 */
function analyzeData(columns: string[], data: unknown[][]) {
  if (!columns || !data || data.length === 0) return null;

  // First string-valued column becomes the X-axis label source
  const labelColIndex = columns.findIndex((_, idx) =>
    data.some(row => typeof row[idx] === 'string' && row[idx] !== null)
  );

  // All numeric columns (or string columns containing parseable numbers) become datasets
  const numericColIndices: number[] = [];
  columns.forEach((_, idx) => {
    if (idx === labelColIndex) return;
    const hasNumeric = data.some(row => {
      const val = row[idx];
      return (
        typeof val === 'number' ||
        (typeof val === 'string' && !isNaN(parseFloat(val)) && val.trim() !== '')
      );
    });
    if (hasNumeric) numericColIndices.push(idx);
  });

  if (numericColIndices.length === 0) return null;

  return {
    labelColIndex: labelColIndex >= 0 ? labelColIndex : null,
    numericColIndices,
    labelColumn: labelColIndex >= 0 ? columns[labelColIndex] : null,
    numericColumns: numericColIndices.map(i => columns[i]),
  };
}

interface QueryChartProps {
  query: ExecutedQuery;
}

export function QueryChart({ query }: QueryChartProps) {
  const [chartType, setChartType] = useState<ChartType>('bar');
  const [showChart, setShowChart] = useState(false);

  const analysis = useMemo(() => {
    if (!query.columns || !query.data) return null;
    return analyzeData(query.columns, query.data);
  }, [query.columns, query.data]);

  const chartData = useMemo(() => {
    if (!analysis || !query.data) return null;

    // Fall back to row index labels when no string column exists
    const labels = analysis.labelColIndex !== null
      ? query.data.map(row => String(row[analysis.labelColIndex!] ?? ''))
      : query.data.map((_, i) => `Row ${i + 1}`);

    const datasets = analysis.numericColIndices.map((colIdx, i) => ({
      label: query.columns![colIdx],
      data: query.data!.map(row => {
        const val = row[colIdx];
        if (typeof val === 'number') return val;
        if (typeof val === 'string') return parseFloat(val) || 0;
        return 0;
      }),
      // Pie charts need per-slice colors; bar/line use per-series colors
      backgroundColor: chartType === 'pie'
        ? CHART_COLORS.slice(0, query.data!.length)
        : CHART_COLORS[i % CHART_COLORS.length],
      borderColor: chartType === 'pie'
        ? CHART_BORDERS.slice(0, query.data!.length)
        : CHART_BORDERS[i % CHART_COLORS.length],
      borderWidth: 1,
    }));

    return { labels, datasets };
  }, [analysis, query.data, query.columns, chartType]);

  // Don't render anything if the data cannot be charted
  if (!analysis || !chartData) return null;

  const chartOptions = {
    responsive: true,
    maintainAspectRatio: false,
    plugins: { legend: { position: 'top' as const } },
  };

  return (
    <div className="query-chart-container">
      <button
        className="chart-toggle-btn"
        onClick={() => setShowChart(!showChart)}
      >
        {showChart ? 'Hide Chart' : 'Show Chart'}
      </button>

      {showChart && (
        <div className="query-chart">
          <div className="chart-type-selector">
            <button className={chartType === 'bar' ? 'active' : ''} onClick={() => setChartType('bar')}>Bar</button>
            <button className={chartType === 'line' ? 'active' : ''} onClick={() => setChartType('line')}>Line</button>
            {/* Pie only shown when there is exactly one numeric series */}
            {chartData.datasets.length === 1 && (
              <button className={chartType === 'pie' ? 'active' : ''} onClick={() => setChartType('pie')}>Pie</button>
            )}
          </div>
          <div className="chart-wrapper">
            {chartType === 'bar' && <Bar data={chartData} options={chartOptions} />}
            {chartType === 'line' && <Line data={chartData} options={chartOptions} />}
            {chartType === 'pie' && chartData.datasets.length === 1 && (
              <Pie data={chartData} options={chartOptions} />
            )}
          </div>
        </div>
      )}
    </div>
  );
}
```

## How It Works

1. **Column type inspection**: `analyzeData` scans each column to classify it. A column
   is "label-like" if any of its values is a non-null string. It is "numeric" if any
   value is a `number` or a string that `parseFloat` can parse. This handles the common
   case where SQL returns numeric values as strings.

2. **`useMemo` for column analysis**: Both `analysis` and `chartData` are memoized
   separately. `analysis` depends only on `query.columns` and `query.data` (expensive
   scan). `chartData` depends on `analysis`, the data, and `chartType` (cheaper
   transformation). Re-selecting chart type only re-runs `chartData`, not the full
   column scan.

3. **Pie chart guard**: The Pie button only appears when `chartData.datasets.length === 1`.
   A pie chart with multiple numeric series is not meaningful (you cannot show two pies
   in one `<Pie>` component in the same way as `<Bar>` or `<Line>`). The guard is
   applied both to the button and to the render to prevent accidental display.

4. **Fallback row-index labels**: When no string column is found (e.g., a result with
   only numeric columns), `labels` falls back to `["Row 1", "Row 2", ...]`. This allows
   the chart to still render rather than returning `null`.

5. **Color cycling**: Datasets cycle through `CHART_COLORS` by index modulo the palette
   length. For pie charts, the entire palette is sliced to assign one color per slice
   (row) rather than per series.

6. **`null` early return**: If `analyzeData` returns `null` (no numeric columns, empty
   data), the component returns `null` entirely — no empty chart container is rendered
   in the message thread.

## Usage

```tsx
// frontend/src/components/ChatMessage.tsx

import { QueryChart } from './QueryChart';
import type { ExecutedQuery } from '../types/chat';

function ChatMessage({ message }) {
  return (
    <div className="message">
      <p>{message.content}</p>
      {message.executedQueries?.map((q: ExecutedQuery, i: number) => (
        <div key={i}>
          {/* QueryChart renders nothing if data is not chartable */}
          <QueryChart query={q} />
        </div>
      ))}
    </div>
  );
}
```

## Related

- Technology: [[chartjs]]
- Technology: [[react-hooks]]
- Feature: [[data-visualization]]
- Project: [[db-chat-nl-master]]
