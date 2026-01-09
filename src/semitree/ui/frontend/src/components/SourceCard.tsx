import type { SourceInfo } from "../types";

function linkifyJson(json: string): React.ReactNode[] {
  const urlRegex = /(https?:\/\/[^\s"]+)/g;
  const parts = json.split(urlRegex);
  return parts.map((part, i) => {
    if (urlRegex.test(part)) {
      urlRegex.lastIndex = 0;
      return (
        <a key={i} href={part} target="_blank" rel="noopener noreferrer" className="json-link">
          {part}
        </a>
      );
    }
    return part;
  });
}

interface SourceCardProps {
  source: SourceInfo;
  index: number;
}

export function SourceCard({ source, index }: SourceCardProps) {
  return (
    <>
      <div className="source-card">
        <div className="source-card-header">
          <div className="source-card-title">
            Source #{index + 1} <span className="source-id-inline">{source.source_id}</span>
          </div>
          {source.url && (
            <a href={source.url} target="_blank" rel="noopener noreferrer" className="source-link">
              View on OpenArchieven →
            </a>
          )}
        </div>

        <table className="facts-table event-table">
          <tbody>
            <tr>
              <td>type</td>
              <td>{source.event_type || <span className="unknown">unknown</span>}</td>
            </tr>
            <tr>
              <td>date</td>
              <td>{source.event_date || <span className="unknown">unknown</span>}</td>
            </tr>
            <tr>
              <td>place</td>
              <td>{source.event_place || <span className="unknown">unknown</span>}</td>
            </tr>
          </tbody>
        </table>

        {source.role_facts.length > 0 && (
          <table className="facts-table">
            <thead>
              <tr>
                <th>Role</th>
                <th>Fact</th>
                <th>Value</th>
              </tr>
            </thead>
            <tbody>
              {source.role_facts.map((fact, i) => (
                <tr key={i}>
                  <td>{fact.role}</td>
                  <td>{fact.fact_type}</td>
                  <td>{fact.value}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}

        {source.metadata_json && (
          <details className="source-metadata">
            <summary className="metadata-title">Metadata</summary>
            <pre className="metadata-json">{linkifyJson(source.metadata_json)}</pre>
          </details>
        )}
      </div>
      <style>{`
        .source-card {
          padding: 12px;
          background: #e8f6e8;
          border-radius: 4px;
          margin-bottom: 8px;
        }
        .source-card-header {
          display: flex;
          justify-content: space-between;
          align-items: center;
          margin-bottom: 8px;
        }
        .source-card-title {
          font-size: 0.85em;
          font-weight: 500;
          color: #27ae60;
        }
        .source-id-inline {
          font-family: monospace;
          font-size: 0.9em;
          color: #666;
          margin-left: 8px;
        }
        .source-link {
          color: #3498db;
          font-size: 0.85em;
        }
        .facts-table {
          width: 100%;
          border-collapse: collapse;
          font-size: 0.85em;
          margin-bottom: 12px;
        }
        .facts-table th {
          text-align: left;
          padding: 4px 8px;
          background: #d4edda;
          font-weight: 500;
        }
        .facts-table td {
          padding: 4px 8px;
          border-bottom: 1px solid #c8e6c8;
        }
        .facts-table .unknown {
          color: #999;
          font-style: italic;
        }
        .source-metadata {
          margin-bottom: 8px;
          padding-top: 8px;
          border-top: 1px solid #c8e6c8;
        }
        .metadata-title {
          font-size: 0.7em;
          text-transform: uppercase;
          color: #666;
          margin-bottom: 4px;
          cursor: pointer;
          user-select: none;
        }
        .metadata-title:hover {
          color: #333;
        }
        .source-metadata[open] .metadata-title {
          margin-bottom: 8px;
        }
        .metadata-json {
          background: #f8f8f8;
          border: 1px solid #e0e0e0;
          border-radius: 4px;
          padding: 8px 12px;
          font-size: 0.8em;
          font-family: 'Monaco', 'Menlo', 'Consolas', monospace;
          overflow-x: auto;
          white-space: pre-wrap;
          word-break: break-word;
          margin: 0;
        }
        .json-link {
          color: #3498db;
          text-decoration: underline;
        }
        .json-link:hover {
          color: #2980b9;
        }
      `}</style>
    </>
  );
}
