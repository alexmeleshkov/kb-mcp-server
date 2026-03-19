/**
 * Component for displaying database schema and file upload.
 */

import { useState, useEffect, useRef, useCallback } from 'react';
import { getDatabaseSchema, getHealth, uploadFile, deleteTable, getS3Files } from '../services/api';
import type { DatabaseSchema, HealthStatus } from '../types/chat';
import type { S3File } from '../services/api';

interface DatabaseInfoProps {
  onViewTable?: (tableName: string) => void;
}

export function DatabaseInfo({ onViewTable }: DatabaseInfoProps) {
  const [schema, setSchema] = useState<DatabaseSchema | null>(null);
  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [expandedTables, setExpandedTables] = useState<Set<string>>(new Set());
  const [isUploading, setIsUploading] = useState(false);
  const [uploadError, setUploadError] = useState<string | null>(null);
  const [s3Files, setS3Files] = useState<S3File[]>([]);
  const fileInputRef = useRef<HTMLInputElement>(null);

  const fetchData = useCallback(async () => {
    try {
      setError(null);
      const [healthData, schemaData] = await Promise.all([
        getHealth(),
        getDatabaseSchema(),
      ]);
      setHealth(healthData);
      setSchema(schemaData);
      // Auto-expand all tables
      if (schemaData.tables.length > 0) {
        setExpandedTables(new Set(schemaData.tables.map(t => t.name)));
      }

      // Fetch S3 files (don't fail if S3 not configured)
      try {
        const s3Data = await getS3Files();
        setS3Files(s3Data.files);
      } catch {
        // S3 not configured - ignore
        setS3Files([]);
      }
    } catch (err) {
      console.error('Failed to load database info:', err);
      setError(err instanceof Error ? err.message : 'Failed to load database info');
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchData();
  }, [fetchData]);

  const toggleTable = (tableName: string) => {
    setExpandedTables(prev => {
      const next = new Set(prev);
      if (next.has(tableName)) {
        next.delete(tableName);
      } else {
        next.add(tableName);
      }
      return next;
    });
  };

  const handleFileSelect = async (event: React.ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    if (!file) return;

    setIsUploading(true);
    setUploadError(null);

    try {
      await uploadFile(file);
      await fetchData(); // Refresh schema
    } catch (err) {
      console.error('Upload failed:', err);
      setUploadError(err instanceof Error ? err.message : 'Upload failed');
    } finally {
      setIsUploading(false);
      // Reset file input
      if (fileInputRef.current) {
        fileInputRef.current.value = '';
      }
    }
  };

  const handleDeleteTable = async (tableName: string) => {
    if (!confirm(`Delete table "${tableName}"?`)) return;

    try {
      await deleteTable(tableName);
      await fetchData(); // Refresh schema
    } catch (err) {
      console.error('Delete failed:', err);
      setUploadError(err instanceof Error ? err.message : 'Delete failed');
    }
  };

  const handleUploadClick = () => {
    fileInputRef.current?.click();
  };

  if (isLoading) {
    return (
      <div className="database-info loading">
        <span className="loading-spinner" />
        Loading...
      </div>
    );
  }

  if (error) {
    return (
      <div className="database-info error">
        <span className="status-indicator disconnected" />
        <span>{error}</span>
      </div>
    );
  }

  const isConnected = health?.database_connected ?? false;

  return (
    <div className="database-info">
      <div className="database-info-header">
        <span className={`status-indicator ${isConnected ? 'connected' : 'disconnected'}`} />
        <span className="database-name">Databases</span>
      </div>

      {/* Upload Section */}
      <div className="upload-section">
        <input
          type="file"
          ref={fileInputRef}
          onChange={handleFileSelect}
          accept=".json"
          style={{ display: 'none' }}
        />
        <button
          className="upload-button"
          onClick={handleUploadClick}
          disabled={isUploading}
        >
          {isUploading ? 'Uploading...' : '+ Upload JSON File'}
        </button>
        {uploadError && (
          <div className="upload-error">{uploadError}</div>
        )}
      </div>

      {/* S3 Storage Section */}
      {s3Files.length > 0 && (
        <div className="s3-storage-section">
          <div className="s3-header">S3 Storage</div>
          <div className="s3-files">
            {s3Files.map((file) => {
              const tableName = file.name.replace('.json', '');
              const isLoaded = schema?.tables.some(t => t.name === tableName);
              const sizeGB = (file.size / (1024 * 1024 * 1024)).toFixed(1);
              const sizeMB = (file.size / (1024 * 1024)).toFixed(1);
              const displaySize = file.size > 1024 * 1024 * 1024 ? `${sizeGB} GB` : `${sizeMB} MB`;

              return (
                <div key={file.name} className="s3-file-item">
                  <span className="s3-file-name">{file.name.replace('.json', '')}</span>
                  <span className="s3-file-size">{displaySize}</span>
                  <span className={`s3-file-status ${isLoaded ? 'loaded' : ''}`}>
                    {isLoaded ? '✓' : '○'}
                  </span>
                </div>
              );
            })}
          </div>
        </div>
      )}

      {/* Tables List */}
      {schema && schema.tables.length > 0 ? (
        <div className="database-tables">
          {schema.tables.map((table) => (
            <div key={table.name} className="table-section">
              <div className="table-header">
                <span
                  className="table-header-main"
                  onClick={() => toggleTable(table.name)}
                >
                  <span className="expand-icon">
                    {expandedTables.has(table.name) ? '▼' : '▶'}
                  </span>
                  <span className="table-name">{table.name}</span>
                  <span className="table-row-count">
                    {table.row_count?.toLocaleString()} rows
                  </span>
                </span>
                <button
                  className="view-table-btn"
                  onClick={() => onViewTable?.(table.name)}
                  title="View data"
                >
                  👁
                </button>
                <button
                  className="delete-table-btn"
                  onClick={() => handleDeleteTable(table.name)}
                  title="Delete table"
                >
                  ×
                </button>
              </div>

              {expandedTables.has(table.name) && (
                <div className="table-columns">
                  {table.columns.map((col) => (
                    <div key={col.name} className="column-item">
                      <span className="column-name">
                        {col.is_primary_key && <span className="key-icon">🔑</span>}
                        {col.name}
                      </span>
                      <span className="column-type">{col.data_type}</span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          ))}
        </div>
      ) : (
        <div className="no-tables">
          <p>No databases loaded</p>
          <p className="hint">Upload a JSON file to get started</p>
        </div>
      )}
    </div>
  );
}
