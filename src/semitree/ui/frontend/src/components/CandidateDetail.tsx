import type { Candidate, CoupleDetailData } from "../types";
import type { SlotKey } from "./SlotPanel";

interface KnownYears {
  childBirth: number | null;
  marriage: number | null;
  husbandBirth: number | null;
  wifeBirth: number | null;
  husbandDeath: number | null;
  wifeDeath: number | null;
}

function extractYearNumber(dateStr: string | null): number | null {
  if (!dateStr) return null;
  const parts = dateStr.split("-");
  const yearStr = parts[parts.length - 1];
  const year = parseInt(yearStr, 10);
  return isNaN(year) ? null : year;
}

function parseAge(ageStr: string): number | null {
  const match = ageStr.match(/(\d+)/);
  if (!match) return null;
  return parseInt(match[1], 10);
}

export function buildKnownYears(couple: CoupleDetailData): KnownYears {
  return {
    childBirth: couple.search_context?.child?.birth_years?.[0] ?? null,
    marriage: couple.marriage.has_source ? extractYearNumber(couple.marriage.event_date) : null,
    husbandBirth: couple.birth_father.has_source ? extractYearNumber(couple.birth_father.event_date) : null,
    wifeBirth: couple.birth_mother.has_source ? extractYearNumber(couple.birth_mother.event_date) : null,
    husbandDeath: couple.death_father.has_source ? extractYearNumber(couple.death_father.event_date) : null,
    wifeDeath: couple.death_mother.has_source ? extractYearNumber(couple.death_mother.event_date) : null,
  };
}

interface MatchItem {
  label: string;
  value: string;
  status: "match" | "partial" | "mismatch";
}

interface NewInfoItem {
  label: string;
  value: string;
}

function analyzeCandidate(
  candidate: Candidate,
  couple: CoupleDetailData,
  slotKey: SlotKey
): { matches: MatchItem[]; implications: string[]; mismatches: string[]; newInfo: NewInfoItem[] } {
  const matches: MatchItem[] = [];
  const implications: string[] = [];
  const mismatches: string[] = [];
  const newInfo: NewInfoItem[] = [];

  const context = couple.search_context;
  const eventYear = extractYearNumber(candidate.event_date);
  const knownYears = buildKnownYears(couple);

  // Name matching
  if (candidate.event_type === "marriage") {
    const husbandName = candidate.role_facts.find(f => f.role === "husband" && f.fact_type === "name")?.value;
    const wifeName = candidate.role_facts.find(f => f.role === "wife" && f.fact_type === "name")?.value;

    if (husbandName && context?.husband?.names?.[0]) {
      const known = context.husband.names[0].toLowerCase();
      const found = husbandName.toLowerCase();
      const isExact = found.includes(known) || known.includes(found.split(" ")[0]);
      matches.push({ label: "Groom", value: husbandName, status: isExact ? "match" : "partial" });
    }

    if (wifeName && context?.wife?.names?.[0]) {
      const known = context.wife.names[0].toLowerCase();
      const found = wifeName.toLowerCase();
      const isExact = found.includes(known) || known.includes(found.split(" ")[0]);
      matches.push({ label: "Bride", value: wifeName, status: isExact ? "match" : "partial" });
    }

    // New parent info
    const husbandFather = candidate.role_facts.find(f => f.role === "husband_father" && f.fact_type === "name")?.value;
    const husbandMother = candidate.role_facts.find(f => f.role === "husband_mother" && f.fact_type === "name")?.value;
    const wifeFather = candidate.role_facts.find(f => f.role === "wife_father" && f.fact_type === "name")?.value;
    const wifeMother = candidate.role_facts.find(f => f.role === "wife_mother" && f.fact_type === "name")?.value;

    if (husbandFather && !context?.husband_father?.names?.[0]) {
      newInfo.push({ label: "Husband's father", value: husbandFather });
    }
    if (husbandMother && !context?.husband_mother?.names?.[0]) {
      newInfo.push({ label: "Husband's mother", value: husbandMother });
    }
    if (wifeFather && !context?.wife_father?.names?.[0]) {
      newInfo.push({ label: "Wife's father", value: wifeFather });
    }
    if (wifeMother && !context?.wife_mother?.names?.[0]) {
      newInfo.push({ label: "Wife's mother", value: wifeMother });
    }

    // Implications
    if (eventYear) {
      const husbandAge = parseAge(candidate.role_facts.find(f => f.role === "husband" && f.fact_type === "age")?.value || "");
      const wifeAge = parseAge(candidate.role_facts.find(f => f.role === "wife" && f.fact_type === "age")?.value || "");

      if (husbandAge) implications.push(`Married at ${husbandAge} (him)`);
      if (wifeAge) implications.push(`Married at ${wifeAge} (her)`);

      if (knownYears.childBirth) {
        const yearsBeforeChild = knownYears.childBirth - eventYear;
        implications.push(`Child born ${yearsBeforeChild}y after`);
      }
    }
  } else {
    // Birth or death record
    const targetRole = candidate.event_type === "birth" ? "child" : "deceased";
    const subjectName = candidate.role_facts.find(f => f.role === targetRole && f.fact_type === "name")?.value;
    const knownPerson = slotKey.includes("father") ? context?.husband : context?.wife;

    if (subjectName && knownPerson?.names?.[0]) {
      const known = knownPerson.names[0].toLowerCase();
      const found = subjectName.toLowerCase();
      const isExact = found.includes(known) || known.includes(found.split(" ")[0]);
      matches.push({ label: "Name", value: subjectName, status: isExact ? "match" : "partial" });
    }

    const fatherName = candidate.role_facts.find(f => f.role === "father" && f.fact_type === "name")?.value;
    const motherName = candidate.role_facts.find(f => f.role === "mother" && f.fact_type === "name")?.value;
    const knownFather = slotKey.includes("father") ? context?.husband_father : context?.wife_father;
    const knownMother = slotKey.includes("father") ? context?.husband_mother : context?.wife_mother;

    if (fatherName) {
      if (!knownFather?.names?.[0]) {
        const label = slotKey.includes("father") ? "Father" : "Father";
        newInfo.push({ label, value: fatherName });
      } else {
        matches.push({ label: "Father", value: fatherName, status: fatherName.toLowerCase().includes(knownFather.names[0].toLowerCase()) ? "match" : "partial" });
      }
    }
    if (motherName) {
      if (!knownMother?.names?.[0]) {
        const label = slotKey.includes("father") ? "Mother" : "Mother";
        newInfo.push({ label, value: motherName });
      } else {
        matches.push({ label: "Mother", value: motherName, status: motherName.toLowerCase().includes(knownMother.names[0].toLowerCase()) ? "match" : "partial" });
      }
    }

    // New place info
    if (candidate.event_type === "birth" && candidate.event_place) {
      if (!knownPerson?.birth_places?.length) {
        newInfo.push({ label: "Birth place", value: candidate.event_place });
      }
    }
    if (candidate.event_type === "death" && candidate.event_place) {
      if (!knownPerson?.death_places?.length) {
        newInfo.push({ label: "Death place", value: candidate.event_place });
      }
    }

    // Implications
    if (eventYear) {
      if (candidate.event_type === "birth") {
        if (knownYears.marriage) implications.push(`Married at ${knownYears.marriage - eventYear}`);
        if (knownYears.childBirth) implications.push(`${knownYears.childBirth - eventYear} at child's birth`);
      } else if (candidate.event_type === "death") {
        const deathAge = parseAge(candidate.role_facts.find(f => f.role === "deceased" && f.fact_type === "age")?.value || "");
        if (deathAge) {
          const birthYear = eventYear - deathAge;
          implications.push(`Died at ${deathAge} (born ~${birthYear})`);
          if (knownYears.marriage) implications.push(`Married at ${knownYears.marriage - birthYear}`);
        }
      }
    }
  }

  // Year mismatch check
  if (eventYear && candidate.event_type === "marriage" && context?.husband?.marriage_years?.[0]) {
    const knownYear = context.husband.marriage_years[0];
    if (eventYear !== knownYear) {
      mismatches.push(`Year ${eventYear} vs known ${knownYear}`);
    }
  }

  return { matches, implications, mismatches, newInfo };
}

interface CandidateDetailProps {
  candidate: Candidate | null;
  couple: CoupleDetailData;
  slotKey: SlotKey;
  onAccept: () => void;
  disabled: boolean;
}

export function CandidateDetail({ candidate, couple, slotKey, onAccept, disabled }: CandidateDetailProps) {
  if (!candidate) {
    return (
      <div className="candidate-detail-empty">
        <div className="empty-text">Select a candidate</div>
      </div>
    );
  }

  const { matches, implications, mismatches, newInfo } = analyzeCandidate(candidate, couple, slotKey);

  return (
    <>
      <div className="candidate-detail">
        <div className="detail-header">
          <div className="detail-place">{candidate.event_place || "Unknown place"}</div>
          <div className="detail-date">{candidate.event_date || "Unknown date"}</div>
        </div>

        <div className="detail-body">
          {matches.length > 0 && (
            <div className="detail-section">
              <div className="section-title">Matches</div>
              <div className="detail-list">
                {matches.map((m, i) => (
                  <div key={i} className={`detail-row status-${m.status}`}>
                    <span className="row-label">{m.label}</span>
                    <span className="row-value">{m.value}</span>
                  </div>
                ))}
              </div>
            </div>
          )}

          {newInfo.length > 0 && (
            <div className="detail-section">
              <div className="section-title">New</div>
              <div className="detail-list">
                {newInfo.map((item, i) => (
                  <div key={i} className="detail-row new-info">
                    <span className="row-label">{item.label}</span>
                    <span className="row-value">{item.value}</span>
                  </div>
                ))}
              </div>
            </div>
          )}

          {implications.length > 0 && (
            <div className="detail-section">
              <div className="section-title">Implies</div>
              <div className="detail-list">
                {implications.map((imp, i) => (
                  <div key={i} className="detail-row implication">{imp}</div>
                ))}
              </div>
            </div>
          )}

          {mismatches.length > 0 && (
            <div className="detail-section">
              <div className="section-title">Mismatch</div>
              <div className="detail-list">
                {mismatches.map((m, i) => (
                  <div key={i} className="detail-row mismatch">{m}</div>
                ))}
              </div>
            </div>
          )}
        </div>

        <div className="detail-actions">
          <a href={candidate.url} target="_blank" rel="noopener noreferrer" className="detail-link">
            OpenArchieven
          </a>
          <button className="btn-accept" onClick={onAccept} disabled={disabled}>
            {disabled ? "..." : "Accept"}
          </button>
        </div>
      </div>
      <style>{`
        .candidate-detail-empty {
          display: flex;
          align-items: center;
          justify-content: center;
          height: 200px;
          color: #999;
        }
        .candidate-detail {
          padding: 12px;
        }
        .detail-header {
          padding-bottom: 10px;
          margin-bottom: 12px;
          border-bottom: 1px solid #e0e0e0;
        }
        .detail-place {
          font-weight: 600;
          color: #2c3e50;
        }
        .detail-date {
          font-size: 0.9em;
          color: #666;
        }
        .detail-body {
          margin-bottom: 12px;
        }
        .detail-section {
          margin-bottom: 10px;
        }
        .section-title {
          font-size: 0.75em;
          font-weight: 600;
          color: #888;
          text-transform: uppercase;
          margin-bottom: 4px;
        }
        .detail-list {
          font-size: 0.9em;
        }
        .detail-row {
          padding: 3px 0;
          display: flex;
          gap: 8px;
        }
        .row-label {
          color: #666;
          min-width: 80px;
        }
        .row-value {
          color: #333;
        }
        .detail-row.status-match .row-value { color: #27ae60; }
        .detail-row.status-partial .row-value { color: #f39c12; }
        .detail-row.status-mismatch .row-value { color: #e74c3c; }
        .detail-row.new-info .row-value { color: #8e44ad; }
        .detail-row.implication { color: #555; }
        .detail-row.mismatch { color: #e74c3c; }
        .detail-actions {
          display: flex;
          justify-content: space-between;
          align-items: center;
          padding-top: 10px;
          border-top: 1px solid #e0e0e0;
        }
        .detail-link {
          color: #3498db;
          text-decoration: none;
          font-size: 0.85em;
        }
        .detail-link:hover { text-decoration: underline; }
        .btn-accept {
          padding: 6px 16px;
          background: #27ae60;
          color: white;
          border: none;
          border-radius: 4px;
          cursor: pointer;
          font-size: 0.9em;
        }
        .btn-accept:hover { background: #219a52; }
        .btn-accept:disabled { background: #bdc3c7; cursor: not-allowed; }
      `}</style>
    </>
  );
}
