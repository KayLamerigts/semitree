import { useState, useEffect } from "react";
import type { CoupleDetailData, SourceStatus, Candidate } from "../types";
import { getCandidates } from "../api/client";
import type { SlotKey } from "./SlotPanel";
import { SourceCard } from "./SourceCard";
import { CandidateCard, buildKnownYears } from "./CandidateCard";
import { ContextTable, getInferredYearRange, formatYearRange } from "./ContextTable";

interface DetailPanelProps {
  couple: CoupleDetailData;
  slotKey: SlotKey;
  status: SourceStatus;
  onAddUrl: (url: string) => Promise<void>;
}

export function DetailPanel({ couple, slotKey, status, onAddUrl }: DetailPanelProps) {
  const [showUrlForm, setShowUrlForm] = useState(false);
  const [url, setUrl] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [candidates, setCandidates] = useState<Candidate[]>([]);
  const [loadingCandidates, setLoadingCandidates] = useState(false);
  const [candidatesError, setCandidatesError] = useState<string | null>(null);

  const context = couple.search_context;
  const knownYears = buildKnownYears(couple);

  const existingUrls = new Set(
    (status.sources || []).map(s => s.url).filter((u): u is string => u !== null)
  );

  useEffect(() => {
    setCandidates([]);  // Clear old candidates immediately
    setLoadingCandidates(true);
    setCandidatesError(null);
    getCandidates(couple.couple_id, slotKey)
      .then(setCandidates)
      .catch(err => setCandidatesError(err instanceof Error ? err.message : "Failed to search"))
      .finally(() => setLoadingCandidates(false));
  }, [couple.couple_id, slotKey]);

  const filteredCandidates = candidates.filter(c => !existingUrls.has(c.url));

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!url.trim()) return;
    setSubmitting(true);
    try {
      await onAddUrl(url);
      setUrl("");
      setShowUrlForm(false);
    } finally {
      setSubmitting(false);
    }
  };

  const handleAccept = async (candidateUrl: string) => {
    setSubmitting(true);
    try {
      await onAddUrl(candidateUrl);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <>
      <div className="detail-panel">
        <div className="context-section">
          <div className="context-title">Search Context</div>
          <ContextTable context={context} slotKey={slotKey} />

          <div className="search-extras">
            <div className="search-extra-item">
              <span className="extra-label">Inferred years:</span>
              <span className="extra-value">{formatYearRange(getInferredYearRange(couple, slotKey))}</span>
            </div>
            {couple.additional_search_info && couple.additional_search_info.husband_alternative_lastnames.length > 0 && (
              <div className="search-extra-item">
                <span className="extra-label">Husband alt. names:</span>
                <span className="extra-value">{couple.additional_search_info.husband_alternative_lastnames.join(", ")}</span>
              </div>
            )}
            {couple.additional_search_info && couple.additional_search_info.wife_alternative_lastnames.length > 0 && (
              <div className="search-extra-item">
                <span className="extra-label">Wife alt. names:</span>
                <span className="extra-value">{couple.additional_search_info.wife_alternative_lastnames.join(", ")}</span>
              </div>
            )}
          </div>
        </div>

        {status.sources && status.sources.length > 0 && (
          <div className="sources-section">
            <div className="sources-header">
              <div className="sources-title">
                Sources <span className="sources-count">({status.sources.length})</span>
              </div>
            </div>
            {status.sources.map((source, idx) => (
              <SourceCard key={source.source_id} source={source} index={idx} />
            ))}
          </div>
        )}

        <div className="add-source-section">
          <div className="add-source-header">
            <button
              className="btn-secondary"
              onClick={() => setShowUrlForm(!showUrlForm)}
              disabled={submitting}
            >
              {showUrlForm ? "Cancel" : "Enter URL manually"}
            </button>
          </div>

          {showUrlForm && (
            <form className="url-form" onSubmit={handleSubmit}>
              <input
                type="url"
                value={url}
                onChange={(e) => setUrl(e.target.value)}
                placeholder="https://www.openarchieven.nl/..."
                disabled={submitting}
                autoFocus
              />
              <button type="submit" className="btn-primary" disabled={submitting || !url.trim()}>
                {submitting ? "Adding..." : "Add"}
              </button>
            </form>
          )}

          <div className="candidates-section">
            <div className="candidates-header">
              <span className="candidates-title">Possible Matches</span>
              {loadingCandidates && <span className="candidates-spinner">⟳</span>}
              {!loadingCandidates && !candidatesError && (
                <span className="candidates-count">({filteredCandidates.length})</span>
              )}
            </div>
            {loadingCandidates && (
              <div className="candidates-loading">Searching OpenArchieven...</div>
            )}
            {candidatesError && (
              <div className="candidates-error">Error: {candidatesError}</div>
            )}
            {!loadingCandidates && !candidatesError && filteredCandidates.length === 0 && (
              <div className="candidates-empty">No matching records found</div>
            )}
            {!loadingCandidates && filteredCandidates.map((c) => (
              <CandidateCard
                key={c.source_id}
                candidate={c}
                onAccept={() => handleAccept(c.url)}
                disabled={submitting}
                slotKey={slotKey}
                knownYears={knownYears}
              />
            ))}
          </div>
        </div>
      </div>
      <style>{`
        .detail-panel {
          padding: 16px;
          border: 1px solid #ddd;
          border-radius: 4px;
          background: #fafafa;
        }
        .context-section {
          margin-bottom: 16px;
          padding-bottom: 12px;
          border-bottom: 1px solid #e0e0e0;
          overflow-x: auto;
        }
        .context-title {
          font-size: 0.75em;
          text-transform: uppercase;
          color: #888;
          margin-bottom: 8px;
        }
        .search-extras {
          display: flex;
          flex-wrap: wrap;
          gap: 8px 24px;
          margin-top: 12px;
          padding-top: 10px;
          border-top: 1px solid #e8e8e8;
          font-size: 0.85em;
        }
        .search-extra-item {
          display: flex;
          gap: 6px;
        }
        .extra-label {
          color: #888;
        }
        .extra-value {
          color: #333;
          font-weight: 500;
        }
        .sources-section {
          margin-bottom: 16px;
        }
        .sources-header {
          margin-bottom: 8px;
        }
        .sources-title {
          font-size: 0.75em;
          text-transform: uppercase;
          color: #27ae60;
        }
        .sources-count {
          font-weight: normal;
          color: #666;
        }
        .add-source-section {
          padding-top: 12px;
          border-top: 1px solid #e0e0e0;
        }
        .add-source-header {
          margin-bottom: 12px;
        }
        /* btn-primary and btn-secondary now in styles.css */
        .candidates-section {
          margin-top: 16px;
          padding-top: 16px;
          border-top: 1px solid #e0e0e0;
        }
        .candidates-header {
          display: flex;
          align-items: center;
          gap: 8px;
          margin-bottom: 12px;
        }
        .candidates-title {
          font-weight: 600;
          color: #333;
        }
        .candidates-count {
          color: #888;
          font-size: 0.9em;
        }
        .candidates-spinner {
          display: inline-block;
          animation: spin 1s linear infinite;
          color: #3498db;
        }
        @keyframes spin {
          from { transform: rotate(0deg); }
          to { transform: rotate(360deg); }
        }
        .candidates-loading {
          color: #3498db;
          padding: 16px;
          background: #f8f9fa;
          border-radius: 4px;
          text-align: center;
        }
        .candidates-error {
          color: #c0392b;
          padding: 16px;
          background: #fdf2f2;
          border-radius: 4px;
        }
        .candidates-empty {
          color: #666;
          padding: 16px;
          background: #f8f9fa;
          border-radius: 4px;
          text-align: center;
        }
        .url-form {
          margin-top: 12px;
        }
        .url-form input {
          width: 100%;
          padding: 8px;
          border: 1px solid #ddd;
          border-radius: 4px;
          margin-bottom: 8px;
          font-size: 0.9em;
        }
      `}</style>
    </>
  );
}
