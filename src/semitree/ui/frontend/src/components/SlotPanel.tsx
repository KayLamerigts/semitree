import type { SourceStatus } from "../types";

export interface SlotInfo {
  key: SlotKey;
  label: string;
  icon: string;
}

export type SlotKey = "birth_father" | "birth_mother" | "marriage" | "death_father" | "death_mother";

export const SLOTS: SlotInfo[] = [
  { key: "birth_father", label: "Birth ♂", icon: "🟢" },
  { key: "birth_mother", label: "Birth ♀", icon: "🟢" },
  { key: "marriage", label: "Marriage", icon: "💒" },
  { key: "death_father", label: "Death ♂", icon: "⚫" },
  { key: "death_mother", label: "Death ♀", icon: "⚫" },
];

function extractYear(dateStr: string | null): string {
  if (!dateStr) return "?";
  const parts = dateStr.split("-");
  return parts[parts.length - 1];
}

interface SlotPanelProps {
  slot: SlotInfo;
  status: SourceStatus;
  isSelected: boolean;
  onClick: () => void;
}

export function SlotPanel({ slot, status, isSelected, onClick }: SlotPanelProps) {
  return (
    <>
      <div
        className={`slot-panel ${isSelected ? "selected" : ""} ${status.has_source ? "has-source" : "no-source"}`}
        onClick={onClick}
      >
        <div className="slot-label">{slot.label}</div>
        <div className="slot-status">
          {status.has_source ? (
            <>
              <span className="status-check">✓</span>
              <span className="slot-year">{extractYear(status.event_date)}</span>
            </>
          ) : (
            <span className="status-empty">○</span>
          )}
        </div>
      </div>
      <style>{`
        .slot-panel {
          padding: 8px 12px;
          border: 1px solid #ddd;
          border-radius: 4px;
          cursor: pointer;
          display: flex;
          justify-content: space-between;
          align-items: center;
          background: #fafafa;
        }
        .slot-panel:hover {
          background: #f0f0f0;
        }
        .slot-panel.selected {
          border-color: #3498db;
          background: #ebf5fb;
        }
        .slot-panel.has-source .status-check {
          color: #27ae60;
          font-weight: bold;
        }
        .slot-panel.no-source .status-empty {
          color: #bdc3c7;
        }
        .slot-label {
          font-size: 0.85em;
        }
        .slot-status {
          display: flex;
          align-items: center;
          gap: 6px;
        }
        .slot-year {
          font-size: 0.8em;
          color: #666;
        }
      `}</style>
    </>
  );
}
