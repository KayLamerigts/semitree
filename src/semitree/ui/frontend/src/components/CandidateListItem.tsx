import type { Candidate } from "../types";

interface CandidateListItemProps {
  candidate: Candidate;
  isSelected: boolean;
  onClick: () => void;
}

export function CandidateListItem({ candidate, isSelected, onClick }: CandidateListItemProps) {
  // Extract main names from role_facts
  const getMainNames = (): string => {
    const isMarriage = candidate.event_type === "marriage";
    if (isMarriage) {
      const husband = candidate.role_facts.find(f => f.role === "husband" && f.fact_type === "name");
      const wife = candidate.role_facts.find(f => f.role === "wife" && f.fact_type === "name");
      const hName = husband?.value.split(" ")[0] || "?";
      const wName = wife?.value.split(" ")[0] || "?";
      return `${hName} & ${wName}`;
    } else {
      // Birth or death - find child/deceased name
      const subject = candidate.role_facts.find(
        f => (f.role === "child" || f.role === "deceased") && f.fact_type === "name"
      );
      return subject?.value.split(" ").slice(0, 2).join(" ") || "Unknown";
    }
  };

  return (
    <>
      <div
        className={`candidate-list-item ${isSelected ? "selected" : ""}`}
        onClick={onClick}
      >
        <span className="item-radio">{isSelected ? "●" : "○"}</span>
        <div className="item-content">
          <div className="item-header">
            <span className="item-place">{candidate.event_place || "Unknown place"}</span>
            <span className="item-date">{candidate.event_date || "?"}</span>
          </div>
          <div className="item-names">{getMainNames()}</div>
        </div>
      </div>
      <style>{`
        .candidate-list-item {
          display: flex;
          align-items: flex-start;
          gap: 10px;
          padding: 10px 12px;
          border: 1px solid #e0e0e0;
          border-radius: 4px;
          margin-bottom: 6px;
          background: white;
          cursor: pointer;
          transition: background 0.1s, border-color 0.1s;
        }
        .candidate-list-item:hover {
          background: #f8f9fa;
          border-color: #ccc;
        }
        .candidate-list-item.selected {
          background: #ebf5fb;
          border-color: #3498db;
        }
        .item-radio {
          color: #999;
          font-size: 0.9em;
          flex-shrink: 0;
          margin-top: 2px;
        }
        .candidate-list-item.selected .item-radio {
          color: #3498db;
        }
        .item-content {
          flex: 1;
          min-width: 0;
        }
        .item-header {
          display: flex;
          justify-content: space-between;
          align-items: baseline;
          gap: 8px;
        }
        .item-place {
          font-weight: 500;
          color: #2c3e50;
          font-size: 0.9em;
          white-space: nowrap;
          overflow: hidden;
          text-overflow: ellipsis;
        }
        .item-date {
          color: #666;
          font-size: 0.8em;
          flex-shrink: 0;
        }
        .item-names {
          font-size: 0.8em;
          color: #666;
          margin-top: 2px;
        }
      `}</style>
    </>
  );
}
