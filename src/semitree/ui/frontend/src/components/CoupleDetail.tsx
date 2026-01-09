import { useState, useEffect, useCallback } from "react";
import type { CoupleDetailData, SourceStatus, Candidate } from "../types";
import { SlotTabs, SLOTS, type SlotKey } from "./SlotPanel";
import { ContextTable, getInferredYearRange, formatYearRange } from "./ContextTable";
import { CandidateCard, buildKnownYears } from "./CandidateCard";
import { CandidateDetail } from "./CandidateDetail";
import { SourceCard } from "./SourceCard";
import { getCandidates } from "../api/client";

interface CoupleDetailProps {
  couple: CoupleDetailData;
  onBack: () => void;
  onAddUrl: (coupleId: string, slot: string, url: string) => Promise<void>;
}

export function CoupleDetail({ couple, onBack, onAddUrl }: CoupleDetailProps) {
  const [selectedSlot, setSelectedSlot] = useState<SlotKey>("birth_father");
  const [candidates, setCandidates] = useState<Candidate[]>([]);
  const [loadingCandidates, setLoadingCandidates] = useState(false);
  const [candidatesError, setCandidatesError] = useState<string | null>(null);
  const [selectedCandidateIdx, setSelectedCandidateIdx] = useState<number>(0);
  const [rightTab, setRightTab] = useState<"candidate" | "accepted">("candidate");
  const [manualUrl, setManualUrl] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const getStatus = useCallback((key: SlotKey): SourceStatus => {
    return couple[key];
  }, [couple]);

  const statuses: Record<SlotKey, SourceStatus> = {
    birth_father: getStatus("birth_father"),
    birth_mother: getStatus("birth_mother"),
    marriage: getStatus("marriage"),
    death_father: getStatus("death_father"),
    death_mother: getStatus("death_mother"),
  };

  const status = getStatus(selectedSlot);
  const context = couple.search_context;

  // Filter out already-accepted sources from candidates
  const existingUrls = new Set(
    (status.sources || []).map(s => s.url).filter((u): u is string => u !== null)
  );
  const filteredCandidates = candidates.filter(c => !existingUrls.has(c.url));

  // Fetch candidates when slot changes
  useEffect(() => {
    setCandidates([]);
    setSelectedCandidateIdx(0);
    setLoadingCandidates(true);
    setCandidatesError(null);
    getCandidates(couple.couple_id, selectedSlot)
      .then((data) => {
        setCandidates(data);
        setSelectedCandidateIdx(0); // Auto-select first candidate
      })
      .catch(err => setCandidatesError(err instanceof Error ? err.message : "Failed to search"))
      .finally(() => setLoadingCandidates(false));
  }, [couple.couple_id, selectedSlot]);

  // Switch to candidate tab when slot changes
  useEffect(() => {
    setRightTab("candidate");
  }, [selectedSlot]);

  const handleAddUrl = async (url: string) => {
    setSubmitting(true);
    try {
      await onAddUrl(couple.couple_id, selectedSlot, url);
      setManualUrl("");
    } finally {
      setSubmitting(false);
    }
  };

  const handleManualSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!manualUrl.trim()) return;
    await handleAddUrl(manualUrl);
  };

  const selectedCandidate = filteredCandidates[selectedCandidateIdx] || null;

  return (
    <div className="couple-detail-v2">
      {/* Top bar */}
      <div className="top-bar">
        <button className="back-btn" onClick={onBack}>← Back</button>
        <div className="couple-names">{couple.father_name} & {couple.mother_name}</div>
      </div>

      {/* Context section */}
      <div className="context-section">
        <div className="context-title">Search Context</div>
        <ContextTable context={context} slotKey={selectedSlot} />
        <div className="search-extras">
          <div className="search-extra-item">
            <span className="extra-label">Inferred years:</span>
            <span className="extra-value">{formatYearRange(getInferredYearRange(couple, selectedSlot))}</span>
          </div>
          {(couple.additional_search_info?.husband_alternative_lastnames?.length ?? 0) > 0 && (
            <div className="search-extra-item">
              <span className="extra-label">Husband alt. names:</span>
              <span className="extra-value">{couple.additional_search_info?.husband_alternative_lastnames?.join(", ")}</span>
            </div>
          )}
          {(couple.additional_search_info?.wife_alternative_lastnames?.length ?? 0) > 0 && (
            <div className="search-extra-item">
              <span className="extra-label">Wife alt. names:</span>
              <span className="extra-value">{couple.additional_search_info?.wife_alternative_lastnames?.join(", ")}</span>
            </div>
          )}
        </div>
      </div>

      {/* Slot tabs */}
      <div className="slot-tabs-section">
        <SlotTabs
          slots={SLOTS}
          statuses={statuses}
          selectedSlot={selectedSlot}
          onSelect={setSelectedSlot}
        />
      </div>

      {/* Split pane */}
      <div className="split-pane">
        {/* Left: Candidates list */}
        <div className="left-pane">
          <div className="pane-header">Candidates</div>

          {/* Add URL at top */}
          <form className="add-url-form" onSubmit={handleManualSubmit}>
            <input
              type="url"
              value={manualUrl}
              onChange={(e) => setManualUrl(e.target.value)}
              placeholder="+ Add URL..."
              disabled={submitting}
            />
            {manualUrl.trim() && (
              <button type="submit" disabled={submitting || !manualUrl.trim()}>
                {submitting ? "..." : "Add"}
              </button>
            )}
          </form>

          {/* Candidates list */}
          <div className="candidates-list">
            {loadingCandidates && (
              <div className="loading-state">Searching OpenArchieven...</div>
            )}
            {candidatesError && (
              <div className="error-state">Error: {candidatesError}</div>
            )}
            {!loadingCandidates && !candidatesError && filteredCandidates.length === 0 && (
              <div className="empty-state">No matching records found</div>
            )}
            {!loadingCandidates && filteredCandidates.map((c, idx) => (
              <div
                key={c.source_id}
                className={`candidate-wrapper ${idx === selectedCandidateIdx ? "selected" : ""}`}
                onClick={() => {
                  setSelectedCandidateIdx(idx);
                  setRightTab("candidate");
                }}
              >
                <CandidateCard
                  candidate={c}
                  onAccept={() => handleAddUrl(c.url)}
                  disabled={submitting}
                  slotKey={selectedSlot}
                  knownYears={buildKnownYears(couple)}
                />
              </div>
            ))}
          </div>
        </div>

        {/* Right: Detail pane with tabs */}
        <div className="right-pane">
          <div className="right-tabs">
            <button
              className={`right-tab ${rightTab === "candidate" ? "active" : ""}`}
              onClick={() => setRightTab("candidate")}
            >
              Candidate
            </button>
            <button
              className={`right-tab ${rightTab === "accepted" ? "active" : ""}`}
              onClick={() => setRightTab("accepted")}
            >
              Accepted {status.sources?.length ? `(${status.sources.length})` : ""}
            </button>
          </div>

          <div className="right-content">
            {rightTab === "candidate" && (
              <CandidateDetail
                candidate={selectedCandidate}
                couple={couple}
                slotKey={selectedSlot}
                onAccept={() => selectedCandidate && handleAddUrl(selectedCandidate.url)}
                disabled={submitting}
              />
            )}
            {rightTab === "accepted" && (
              <div className="accepted-sources">
                {status.sources && status.sources.length > 0 ? (
                  status.sources.map((source, idx) => (
                    <SourceCard key={source.source_id} source={source} index={idx} />
                  ))
                ) : (
                  <div className="no-accepted">No sources accepted yet for this slot</div>
                )}
              </div>
            )}
          </div>
        </div>
      </div>

      <style>{`
        .couple-detail-v2 {
          height: 100%;
          display: flex;
          flex-direction: column;
        }
        .top-bar {
          display: flex;
          align-items: center;
          gap: 16px;
          padding: 8px 0;
          border-bottom: 1px solid #e0e0e0;
        }
        .back-btn {
          padding: 4px 12px;
          cursor: pointer;
          background: #f5f5f5;
          border: 1px solid #ddd;
          border-radius: 4px;
          font-size: 0.9em;
        }
        .back-btn:hover {
          background: #e8e8e8;
        }
        .couple-names {
          font-weight: 600;
          font-size: 1.1em;
          color: #2c3e50;
        }
        .context-section {
          padding: 12px 0;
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
        .extra-label { color: #888; }
        .extra-value { color: #333; font-weight: 500; }
        .slot-tabs-section {
          padding: 12px 0;
        }
        .split-pane {
          flex: 1;
          display: flex;
          gap: 16px;
          min-height: 0;
          padding-top: 8px;
        }
        .left-pane {
          width: 420px;
          flex-shrink: 0;
          display: flex;
          flex-direction: column;
          border: 1px solid #e0e0e0;
          border-radius: 4px;
          background: #fafafa;
        }
        .pane-header {
          padding: 10px 12px;
          font-weight: 600;
          font-size: 0.9em;
          color: #555;
          border-bottom: 1px solid #e0e0e0;
          background: #f0f0f0;
        }
        .candidate-wrapper {
          cursor: pointer;
          border-radius: 4px;
          transition: box-shadow 0.15s;
        }
        .candidate-wrapper:hover {
          box-shadow: 0 0 0 2px #bbb;
        }
        .candidate-wrapper.selected {
          box-shadow: 0 0 0 3px #3498db;
        }
        .add-url-form {
          display: flex;
          gap: 8px;
          padding: 10px 12px;
          border-bottom: 1px solid #e8e8e8;
        }
        .add-url-form input {
          flex: 1;
          padding: 6px 10px;
          border: 1px solid #ddd;
          border-radius: 4px;
          font-size: 0.85em;
        }
        .add-url-form button {
          padding: 6px 12px;
          background: #3498db;
          color: white;
          border: none;
          border-radius: 4px;
          cursor: pointer;
          font-size: 0.85em;
        }
        .add-url-form button:disabled {
          background: #bdc3c7;
        }
        .candidates-list {
          flex: 1;
          overflow-y: auto;
          padding: 10px 12px;
        }
        .loading-state, .error-state, .empty-state {
          padding: 20px;
          text-align: center;
          font-size: 0.9em;
        }
        .loading-state { color: #3498db; }
        .error-state { color: #e74c3c; }
        .empty-state { color: #999; }
        .right-pane {
          flex: 1;
          display: flex;
          flex-direction: column;
          min-width: 0;
        }
        .right-tabs {
          display: flex;
          border-bottom: 1px solid #e0e0e0;
        }
        .right-tab {
          padding: 10px 20px;
          border: none;
          background: #f5f5f5;
          cursor: pointer;
          font-size: 0.9em;
          border-bottom: 2px solid transparent;
        }
        .right-tab.active {
          background: white;
          border-bottom-color: #3498db;
          color: #3498db;
        }
        .right-tab:hover {
          background: #e8e8e8;
        }
        .right-content {
          flex: 1;
          overflow-y: auto;
          padding: 12px 0;
        }
        .accepted-sources {
          padding: 0;
        }
        .no-accepted {
          padding: 40px;
          text-align: center;
          color: #999;
        }
      `}</style>
    </div>
  );
}
