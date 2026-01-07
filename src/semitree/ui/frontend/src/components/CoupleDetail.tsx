import { useState } from "react";
import type { CoupleDetailData, SourceStatus } from "../types";
import { SlotPanel, SLOTS, type SlotKey } from "./SlotPanel";
import { DetailPanel } from "./DetailPanel";

interface CoupleDetailProps {
  couple: CoupleDetailData;
  onBack: () => void;
  onAddUrl: (coupleId: string, slot: string, url: string) => Promise<void>;
}

export function CoupleDetail({ couple, onBack, onAddUrl }: CoupleDetailProps) {
  const [selectedSlot, setSelectedSlot] = useState<SlotKey>("birth_father");

  const getStatus = (key: SlotKey): SourceStatus => {
    return couple[key];
  };

  const handleAddUrl = async (url: string) => {
    await onAddUrl(couple.couple_id, selectedSlot, url);
  };

  return (
    <div className="couple-detail">
      <div className="top-bar">
        <button className="back-btn" onClick={onBack}>← Back</button>
        <div className="couple-names">{couple.father_name} & {couple.mother_name}</div>
      </div>

      <div className="main-layout">
        <div className="slots-sidebar">
          {SLOTS.map((slot) => (
            <SlotPanel
              key={slot.key}
              slot={slot}
              status={getStatus(slot.key)}
              isSelected={selectedSlot === slot.key}
              onClick={() => setSelectedSlot(slot.key)}
            />
          ))}
        </div>

        <div className="detail-area">
          <DetailPanel
            couple={couple}
            slotKey={selectedSlot}
            status={getStatus(selectedSlot)}
            onAddUrl={handleAddUrl}
          />
        </div>
      </div>

      <style>{`
        .couple-detail {
          height: 100%;
        }
        .top-bar {
          display: flex;
          align-items: center;
          gap: 16px;
          padding: 8px 0;
          border-bottom: 1px solid #e0e0e0;
          margin-bottom: 16px;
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
        .main-layout {
          display: flex;
          gap: 24px;
        }
        .slots-sidebar {
          display: flex;
          flex-direction: column;
          gap: 4px;
          min-width: 120px;
        }
        .detail-area {
          flex: 1;
        }
      `}</style>
    </div>
  );
}
