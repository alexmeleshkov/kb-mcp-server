/**
 * Component for viewing table data.
 */

import { useState, useEffect } from 'react';

interface DataViewerProps {
  tableName: string;
  onClose: () => void;
}

interface QueryResult {
  columns: string[];
  rows: (string | number | boolean | null)[][];
  row_count: number;
  error?: string;
}

export function DataViewer({ tableName, onClose }: DataViewerProps) {
  const [data, setData] = useState<QueryResult | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [page, setPage] = useState(0);
  const pageSize = 50;

  useEffect(() => {
    fetchData();
  }, [tableName, page]);

  const fetchData = async () => {
    setIsLoading(true);
    setError(null);

    try {
      const offset = page * pageSize;
      const response = await fetch('/api/v1/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          message: `SELECT * FROM ${tableName} LIMIT ${pageSize} OFFSET ${offset}`,
          conversation_id: null,
        }),
      });

      if (!response.ok) {
        throw new Error('Failed to fetch data');
      }

      const result = await response.json();

      if (result.message?.query_result) {
        setData(result.message.query_result);
      } else if (result.message?.content) {
        setError(result.message.content);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load data');
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="data-viewer">
      <div className="data-viewer-header">
        <div className="data-viewer-title">
          <h2>{tableName}</h2>
          <span className="data-viewer-subtitle">Table Data</span>
        </div>
        <button className="data-viewer-close" onClick={onClose}>
          <svg
            xmlns="http://www.w3.org/2000/svg"
            width="24"
            height="24"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="2"
          >
            <line x1="18" y1="6" x2="6" y2="18" />
            <line x1="6" y1="6" x2="18" y2="18" />
          </svg>
        </button>
      </div>

      <div className="data-viewer-content">
        {isLoading ? (
          <div className="data-viewer-loading">
            <span className="loading-spinner" />
            <span>Loading data...</span>
          </div>
        ) : error ? (
          <div className="data-viewer-error">{error}</div>
        ) : data && data.columns.length > 0 ? (
          <>
            <div className="data-viewer-table-wrapper">
              <table className="data-viewer-table">
                <thead>
                  <tr>
                    {data.columns.map((col, i) => (
                      <th key={i}>{col}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {data.rows.map((row, rowIndex) => (
                    <tr key={rowIndex}>
                      {row.map((cell, cellIndex) => (
                        <td key={cellIndex}>
                          {cell === null ? (
                            <span className="null-value">NULL</span>
                          ) : typeof cell === 'object' ? (
                            JSON.stringify(cell)
                          ) : (
                            String(cell)
                          )}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <div className="data-viewer-pagination">
              <button
                onClick={() => setPage(p => Math.max(0, p - 1))}
                disabled={page === 0}
              >
                Previous
              </button>
              <span>Page {page + 1} ({data.row_count} rows)</span>
              <button
                onClick={() => setPage(p => p + 1)}
                disabled={data.row_count < pageSize}
              >
                Next
              </button>
            </div>
          </>
        ) : (
          <div className="data-viewer-empty">No data found</div>
        )}
      </div>
    </div>
  );
}
