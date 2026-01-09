import type { Candidate, CoupleDetailData } from "../types";
import type { SlotKey } from "./SlotPanel";

function extractYear(dateStr: string | null): number | null {
  if (!dateStr) return null;
  const parts = dateStr.split("-");
  const year = parseInt(parts[parts.length - 1], 10);
  return isNaN(year) ? null : year;
}

function parseAge(roleFacts: { role: string; fact_type: string; value: string }[], role: string): number | null {
  const ageFact = roleFacts.find(f => f.role === role && (f.fact_type === "age" || f.fact_type === "age_years"));
  if (!ageFact) return null;
  const match = ageFact.value.match(/(\d+)/);
  return match ? parseInt(match[1], 10) : null;
}

export function buildKnownYears(couple: CoupleDetailData) {
  return {
    childBirth: couple.search_context?.child?.birth_years?.[0] ?? null,
    marriage: couple.marriage.has_source ? extractYear(couple.marriage.event_date) : null,
    husbandBirth: couple.birth_father.has_source ? extractYear(couple.birth_father.event_date) : null,
    wifeBirth: couple.birth_mother.has_source ? extractYear(couple.birth_mother.event_date) : null,
    husbandDeath: couple.death_father.has_source ? extractYear(couple.death_father.event_date) : null,
    wifeDeath: couple.death_mother.has_source ? extractYear(couple.death_mother.event_date) : null,
  };
}

interface RowItem {
  label: string;
  value: string;
  status: "match" | "partial" | "mismatch" | "unknown" | "new";
}

interface Implication {
  text: string;
  plausible: boolean;
}

function calculateImplications(
  candidate: Candidate,
  couple: CoupleDetailData,
  slotKey: SlotKey
): Implication[] {
  const implications: Implication[] = [];
  const eventYear = extractYear(candidate.event_date);
  if (!eventYear) return implications;

  const known = buildKnownYears(couple);

  if (candidate.event_type === "birth") {
    // Birth record - the event year IS the birth year
    const birthYear = eventYear;

    if (known.marriage) {
      const age = known.marriage - birthYear;
      implications.push({ text: `Married at ${age}`, plausible: age >= 16 && age <= 50 });
    }
    if (known.childBirth) {
      const age = known.childBirth - birthYear;
      implications.push({ text: `${age} at child's birth`, plausible: age >= 18 && age <= 55 });
    }
    // Death age if we have sourced death
    const deathYear = slotKey === "birth_father" ? known.husbandDeath : known.wifeDeath;
    if (deathYear) {
      const age = deathYear - birthYear;
      implications.push({ text: `Died at ${age}`, plausible: age >= 20 && age <= 100 });
    }
  } else if (candidate.event_type === "marriage") {
    // Marriage record - get ages from role_facts and derive birth years
    const husbandAge = parseAge(candidate.role_facts, "husband");
    const wifeAge = parseAge(candidate.role_facts, "wife");

    if (husbandAge) {
      const derivedBirthYear = eventYear - husbandAge;
      implications.push({ text: `He married at ${husbandAge}`, plausible: husbandAge >= 16 && husbandAge <= 50 });
      // Check for conflict with known birth year
      if (known.husbandBirth && derivedBirthYear !== known.husbandBirth) {
        const diff = Math.abs(derivedBirthYear - known.husbandBirth);
        implications.push({ text: `His birth ${derivedBirthYear} vs known ${known.husbandBirth}`, plausible: diff <= 1 });
      }
      // Derive husband's birth year and calculate age at child's birth
      if (known.childBirth) {
        const ageAtChildBirth = known.childBirth - derivedBirthYear;
        implications.push({ text: `He was ${ageAtChildBirth} at child's birth`, plausible: ageAtChildBirth >= 18 && ageAtChildBirth <= 60 });
      }
    }
    if (wifeAge) {
      const derivedBirthYear = eventYear - wifeAge;
      implications.push({ text: `She married at ${wifeAge}`, plausible: wifeAge >= 16 && wifeAge <= 50 });
      // Check for conflict with known birth year
      if (known.wifeBirth && derivedBirthYear !== known.wifeBirth) {
        const diff = Math.abs(derivedBirthYear - known.wifeBirth);
        implications.push({ text: `Her birth ${derivedBirthYear} vs known ${known.wifeBirth}`, plausible: diff <= 1 });
      }
      // Derive wife's birth year and calculate age at child's birth
      if (known.childBirth) {
        const ageAtChildBirth = known.childBirth - derivedBirthYear;
        implications.push({ text: `She was ${ageAtChildBirth} at child's birth`, plausible: ageAtChildBirth >= 18 && ageAtChildBirth <= 50 });
      }
    }
    if (known.childBirth) {
      const yearsAfter = known.childBirth - eventYear;
      implications.push({ text: `Child born ${yearsAfter}y after`, plausible: yearsAfter >= 0 && yearsAfter <= 25 });
    }
  } else if (candidate.event_type === "death") {
    // Death record - derive birth year from age
    const deathAge = parseAge(candidate.role_facts, "deceased");
    if (deathAge) {
      const derivedBirthYear = eventYear - deathAge;
      implications.push({ text: `Died at ${deathAge}`, plausible: deathAge >= 20 && deathAge <= 100 });

      // Check for conflict with known birth year
      const knownBirth = slotKey === "death_father" ? known.husbandBirth : known.wifeBirth;
      if (knownBirth && derivedBirthYear !== knownBirth) {
        const diff = Math.abs(derivedBirthYear - knownBirth);
        implications.push({ text: `Birth ${derivedBirthYear} vs known ${knownBirth}`, plausible: diff <= 1 });
      }

      if (known.marriage) {
        const age = known.marriage - derivedBirthYear;
        implications.push({ text: `Married at ${age}`, plausible: age >= 16 && age <= 50 });
      }
      if (known.childBirth) {
        const age = known.childBirth - derivedBirthYear;
        implications.push({ text: `${age} at child's birth`, plausible: age >= 18 && age <= 55 });
      }
    }
  }

  return implications;
}

function analyzeCandidate(
  candidate: Candidate,
  couple: CoupleDetailData,
  slotKey: SlotKey
): { rows: RowItem[]; mismatches: string[]; implications: Implication[] } {
  const rows: RowItem[] = [];
  const mismatches: string[] = [];
  const context = couple.search_context;

  // Place
  const place = candidate.event_place;
  rows.push({
    label: "Place",
    value: place || "Unknown",
    status: place ? "match" : "unknown",
  });

  // Date
  const date = candidate.event_date;
  rows.push({
    label: "Date",
    value: date || "Unknown",
    status: date ? "match" : "unknown",
  });

  // Name matching
  if (candidate.event_type === "marriage") {
    const husbandName = candidate.role_facts.find(f => f.role === "husband" && f.fact_type === "name")?.value;
    const wifeName = candidate.role_facts.find(f => f.role === "wife" && f.fact_type === "name")?.value;

    if (husbandName && context?.husband?.names?.[0]) {
      const known = context.husband.names[0].toLowerCase();
      const found = husbandName.toLowerCase();
      const isExact = found.includes(known) || known.includes(found.split(" ")[0]);
      rows.push({ label: "Groom", value: husbandName, status: isExact ? "match" : "partial" });
    }

    if (wifeName && context?.wife?.names?.[0]) {
      const known = context.wife.names[0].toLowerCase();
      const found = wifeName.toLowerCase();
      const isExact = found.includes(known) || known.includes(found.split(" ")[0]);
      rows.push({ label: "Bride", value: wifeName, status: isExact ? "match" : "partial" });
    }

    // New parent info
    const husbandFather = candidate.role_facts.find(f => f.role === "husband_father" && f.fact_type === "name")?.value;
    const husbandMother = candidate.role_facts.find(f => f.role === "husband_mother" && f.fact_type === "name")?.value;
    const wifeFather = candidate.role_facts.find(f => f.role === "wife_father" && f.fact_type === "name")?.value;
    const wifeMother = candidate.role_facts.find(f => f.role === "wife_mother" && f.fact_type === "name")?.value;

    if (husbandFather) {
      const isNew = !context?.husband_father?.names?.[0];
      rows.push({ label: "H. father", value: husbandFather, status: isNew ? "new" : "match" });
    }
    if (husbandMother) {
      const isNew = !context?.husband_mother?.names?.[0];
      rows.push({ label: "H. mother", value: husbandMother, status: isNew ? "new" : "match" });
    }
    if (wifeFather) {
      const isNew = !context?.wife_father?.names?.[0];
      rows.push({ label: "W. father", value: wifeFather, status: isNew ? "new" : "match" });
    }
    if (wifeMother) {
      const isNew = !context?.wife_mother?.names?.[0];
      rows.push({ label: "W. mother", value: wifeMother, status: isNew ? "new" : "match" });
    }

    // Year mismatch
    if (date && context?.husband?.marriage_years?.[0]) {
      const eventYear = parseInt(date.split("-").pop() || "", 10);
      const knownYear = context.husband.marriage_years[0];
      if (!isNaN(eventYear) && eventYear !== knownYear) {
        mismatches.push(`Year ${eventYear} vs known ${knownYear}`);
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
      rows.push({ label: "Name", value: subjectName, status: isExact ? "match" : "partial" });
    }

    const fatherName = candidate.role_facts.find(f => f.role === "father" && f.fact_type === "name")?.value;
    const motherName = candidate.role_facts.find(f => f.role === "mother" && f.fact_type === "name")?.value;
    const knownFather = slotKey.includes("father") ? context?.husband_father : context?.wife_father;
    const knownMother = slotKey.includes("father") ? context?.husband_mother : context?.wife_mother;

    if (fatherName) {
      const isNew = !knownFather?.names?.[0];
      if (isNew) {
        rows.push({ label: "Father", value: fatherName, status: "new" });
      } else {
        const isMatch = fatherName.toLowerCase().includes(knownFather.names[0].toLowerCase());
        rows.push({ label: "Father", value: fatherName, status: isMatch ? "match" : "partial" });
      }
    }
    if (motherName) {
      const isNew = !knownMother?.names?.[0];
      if (isNew) {
        rows.push({ label: "Mother", value: motherName, status: "new" });
      } else {
        const isMatch = motherName.toLowerCase().includes(knownMother.names[0].toLowerCase());
        rows.push({ label: "Mother", value: motherName, status: isMatch ? "match" : "partial" });
      }
    }
  }

  const implications = calculateImplications(candidate, couple, slotKey);

  return { rows, mismatches, implications };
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
      <div style={{ padding: "40px", textAlign: "center", color: "#999" }}>
        Select a candidate
      </div>
    );
  }

  const { rows, mismatches, implications } = analyzeCandidate(candidate, couple, slotKey);

  return (
    <>
      <div className="candidate-detail">
        <div className="detail-table">
          {rows.map((row, i) => (
            <div key={i} className={`detail-row status-${row.status}`}>
              <span className="row-label">{row.label}</span>
              <span className="row-value">{row.value}</span>
            </div>
          ))}
        </div>

        {implications.length > 0 && (
          <div className="implications">
            <div className="impl-header">Implies</div>
            {implications.map((imp, i) => (
              <div key={i} className={`impl-row ${imp.plausible ? "" : "suspicious"}`}>
                {imp.text}
              </div>
            ))}
          </div>
        )}

        {mismatches.length > 0 && (
          <div className="mismatches">
            {mismatches.map((m, i) => (
              <div key={i} className="mismatch-row">{m}</div>
            ))}
          </div>
        )}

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
        .candidate-detail {
          padding: 12px;
        }
        .detail-table {
          margin-bottom: 12px;
        }
        .detail-row {
          padding: 4px 0;
          display: flex;
          gap: 12px;
          border-bottom: 1px solid #f0f0f0;
        }
        .detail-row:last-child {
          border-bottom: none;
        }
        .row-label {
          color: #666;
          min-width: 80px;
          font-size: 0.9em;
        }
        .row-value {
          color: #333;
          font-size: 0.9em;
        }
        .detail-row.status-match .row-value { color: #27ae60; }
        .detail-row.status-partial .row-value { color: #f39c12; }
        .detail-row.status-mismatch .row-value { color: #e74c3c; }
        .detail-row.status-unknown .row-value { color: #f39c12; }
        .detail-row.status-new .row-value { color: #8e44ad; }
        .implications {
          margin-bottom: 12px;
          padding: 8px;
          background: #f8f9fa;
          border-radius: 4px;
          font-size: 0.85em;
        }
        .impl-header {
          color: #666;
          font-size: 0.8em;
          text-transform: uppercase;
          margin-bottom: 4px;
        }
        .impl-row {
          color: #555;
          padding: 2px 0;
        }
        .impl-row.suspicious {
          color: #e67e22;
        }
        .mismatches {
          margin-bottom: 12px;
          padding: 8px;
          background: #fdf2f2;
          border-radius: 4px;
        }
        .mismatch-row {
          color: #e74c3c;
          font-size: 0.85em;
        }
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
