/**
 * Chart component for visualizing query results.
 */

import { useState, useMemo } from 'react';
import {
  Chart as ChartJS,
  CategoryScale,
  LinearScale,
  BarElement,
  LineElement,
  PointElement,
  ArcElement,
  Title,
  Tooltip,
  Legend,
} from 'chart.js';
import { Bar, Line, Pie } from 'react-chartjs-2';
import type { ExecutedQuery } from '../types/chat';

// Register Chart.js components
ChartJS.register(
  CategoryScale,
  LinearScale,
  BarElement,
  LineElement,
  PointElement,
  ArcElement,
  Title,
  Tooltip,
  Legend
);

type ChartType = 'bar' | 'line' | 'pie';

interface QueryChartProps {
  query: ExecutedQuery;
}

// Color palette for charts
const CHART_COLORS = [
  'rgba(26, 54, 93, 0.8)',    // Primary blue
  'rgba(49, 130, 206, 0.8)',  // Accent blue
  'rgba(56, 161, 105, 0.8)',  // Green
  'rgba(214, 158, 46, 0.8)',  // Yellow
  'rgba(229, 62, 62, 0.8)',   // Red
  'rgba(128, 90, 213, 0.8)',  // Purple
  'rgba(237, 137, 54, 0.8)',  // Orange
  'rgba(66, 153, 225, 0.8)',  // Light blue
];

const CHART_BORDERS = CHART_COLORS.map(c => c.replace('0.8', '1'));

/**
 * Analyze data to determine if it's chartable and what columns to use.
 */
function analyzeData(columns: string[], data: unknown[][]) {
  if (!columns || !data || data.length === 0) {
    return null;
  }

  // Find label column (first string/text column)
  // Find value columns (numeric columns)
  const labelColIndex = columns.findIndex((_, idx) =>
    data.some(row => typeof row[idx] === 'string' && row[idx] !== null)
  );

  const numericColIndices: number[] = [];
  columns.forEach((_, idx) => {
    const hasNumeric = data.some(row => {
      const val = row[idx];
      return typeof val === 'number' ||
        (typeof val === 'string' && !isNaN(parseFloat(val)) && val.trim() !== '');
    });
    if (hasNumeric && idx !== labelColIndex) {
      numericColIndices.push(idx);
    }
  });

  if (numericColIndices.length === 0) {
    return null;
  }

  return {
    labelColIndex: labelColIndex >= 0 ? labelColIndex : null,
    numericColIndices,
    labelColumn: labelColIndex >= 0 ? columns[labelColIndex] : null,
    numericColumns: numericColIndices.map(i => columns[i]),
  };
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
      backgroundColor: chartType === 'pie'
        ? CHART_COLORS.slice(0, query.data!.length)
        : CHART_COLORS[i % CHART_COLORS.length],
      borderColor: chartType === 'pie'
        ? CHART_BORDERS.slice(0, query.data!.length)
        : CHART_BORDERS[i % CHART_BORDERS.length],
      borderWidth: 1,
    }));

    return { labels, datasets };
  }, [analysis, query.data, query.columns, chartType]);

  // Don't show anything if data isn't chartable
  if (!analysis || !chartData) {
    return null;
  }

  const chartOptions = {
    responsive: true,
    maintainAspectRatio: false,
    plugins: {
      legend: {
        position: 'top' as const,
      },
    },
  };

  return (
    <div className="query-chart-container">
      <button
        className="chart-toggle-btn"
        onClick={() => setShowChart(!showChart)}
      >
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
          <rect x="3" y="3" width="18" height="18" rx="2" />
          <path d="M3 9h18M9 21V9" />
        </svg>
        {showChart ? 'Hide Chart' : 'Show Chart'}
      </button>

      {showChart && (
        <div className="query-chart">
          <div className="chart-type-selector">
            <button
              className={chartType === 'bar' ? 'active' : ''}
              onClick={() => setChartType('bar')}
            >
              Bar
            </button>
            <button
              className={chartType === 'line' ? 'active' : ''}
              onClick={() => setChartType('line')}
            >
              Line
            </button>
            {chartData.datasets.length === 1 && (
              <button
                className={chartType === 'pie' ? 'active' : ''}
                onClick={() => setChartType('pie')}
              >
                Pie
              </button>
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
