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
  if (!dateStr) return "";
  const parts = dateStr.split("-");
  return parts[parts.length - 1];
}

interface SlotTabsProps {
  slots: SlotInfo[];
  statuses: Record<SlotKey, SourceStatus>;
  selectedSlot: SlotKey;
  onSelect: (key: SlotKey) => void;
}

export function SlotTabs({ slots, statuses, selectedSlot, onSelect }: SlotTabsProps) {
  return (
    <>
      <div className="slot-tabs">
        {slots.map((slot) => {
          const status = statuses[slot.key];
          const isSelected = selectedSlot === slot.key;
          const year = extractYear(status.event_date);

          return (
            <button
              key={slot.key}
              className={`slot-tab ${isSelected ? "selected" : ""} ${status.has_source ? "has-source" : ""}`}
              onClick={() => onSelect(slot.key)}
            >
              <span className="slot-tab-label">{slot.label}</span>
              <span className="slot-tab-status">
                {status.has_source ? (
                  <>
                    <span className="status-check">✓</span>
                    {year && <span className="status-year">{year}</span>}
                  </>
                ) : (
                  <span className="status-empty">○</span>
                )}
              </span>
            </button>
          );
        })}
      </div>
      <style>{`
        .slot-tabs {
          display: flex;
          gap: 0;
          border: 1px solid #ddd;
          border-radius: 4px;
          overflow: hidden;
          background: #f5f5f5;
        }
        .slot-tab {
          flex: 1;
          padding: 10px 8px;
          border: none;
          border-right: 1px solid #ddd;
          background: #fafafa;
          cursor: pointer;
          display: flex;
          flex-direction: column;
          align-items: center;
          gap: 4px;
          transition: background 0.15s;
        }
        .slot-tab:last-child {
          border-right: none;
        }
        .slot-tab:hover {
          background: #f0f0f0;
        }
        .slot-tab.selected {
          background: #ebf5fb;
          border-bottom: 2px solid #3498db;
        }
        .slot-tab.has-source .status-check {
          color: #27ae60;
          font-weight: bold;
        }
        .slot-tab-label {
          font-size: 0.8em;
          font-weight: 500;
          color: #555;
        }
        .slot-tab.selected .slot-tab-label {
          color: #2980b9;
        }
        .slot-tab-status {
          display: flex;
          align-items: center;
          gap: 4px;
          font-size: 0.85em;
        }
        .status-check {
          font-size: 1.1em;
        }
        .status-year {
          color: #666;
          font-size: 0.85em;
        }
        .status-empty {
          color: #bdc3c7;
          font-size: 1.1em;
        }
      `}</style>
    </>
  );
}

// Keep the old SlotPanel for backward compatibility during migration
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
