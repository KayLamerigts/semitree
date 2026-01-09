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
  status: "match" | "partial" | "mismatch" | "unknown";
  detail: string;
}

interface ImplicationItem {
  text: string;
  isPlausible: boolean;
}

function analyzeMatches(
  candidate: Candidate,
  couple: CoupleDetailData,
  slotKey: SlotKey
): { matches: MatchItem[]; considerations: string[]; implications: ImplicationItem[]; mismatches: string[] } {
  const matches: MatchItem[] = [];
  const considerations: string[] = [];
  const implications: ImplicationItem[] = [];
  const mismatches: string[] = [];

  const context = couple.search_context;
  const eventYear = extractYearNumber(candidate.event_date);

  // Name matching
  if (candidate.event_type === "marriage") {
    const husbandName = candidate.role_facts.find(f => f.role === "husband" && f.fact_type === "name")?.value;
    const wifeName = candidate.role_facts.find(f => f.role === "wife" && f.fact_type === "name")?.value;

    if (husbandName && context?.husband?.names?.[0]) {
      const known = context.husband.names[0].toLowerCase();
      const found = husbandName.toLowerCase();
      const isExact = found.includes(known) || known.includes(found.split(" ")[0]);
      matches.push({
        label: "Groom name",
        status: isExact ? "match" : "partial",
        detail: `${husbandName} ${isExact ? "✓ matches" : "~ similar to"} ${context.husband.names[0]}`,
      });
    }

    if (wifeName && context?.wife?.names?.[0]) {
      const known = context.wife.names[0].toLowerCase();
      const found = wifeName.toLowerCase();
      const isExact = found.includes(known) || known.includes(found.split(" ")[0]);
      matches.push({
        label: "Bride name",
        status: isExact ? "match" : "partial",
        detail: `${wifeName} ${isExact ? "✓ matches" : "~ similar to"} ${context.wife.names[0]}`,
      });
    }
  } else {
    // Birth or death
    const targetRole = candidate.event_type === "birth" ? "child" : "deceased";
    const subjectName = candidate.role_facts.find(f => f.role === targetRole && f.fact_type === "name")?.value;
    const knownPerson = slotKey.includes("father") ? context?.husband : context?.wife;

    if (subjectName && knownPerson?.names?.[0]) {
      const known = knownPerson.names[0].toLowerCase();
      const found = subjectName.toLowerCase();
      const isExact = found.includes(known) || known.includes(found.split(" ")[0]);
      matches.push({
        label: "Name",
        status: isExact ? "match" : "partial",
        detail: `${subjectName} ${isExact ? "✓ matches" : "~ similar to"} ${knownPerson.names[0]}`,
      });
    }

    // Check parent names
    const fatherName = candidate.role_facts.find(f => f.role === "father" && f.fact_type === "name")?.value;
    const motherName = candidate.role_facts.find(f => f.role === "mother" && f.fact_type === "name")?.value;

    const knownFather = slotKey.includes("father") ? context?.husband_father : context?.wife_father;
    const knownMother = slotKey.includes("father") ? context?.husband_mother : context?.wife_mother;

    if (fatherName && knownFather?.names?.[0]) {
      considerations.push(`Father: ${fatherName} (known: ${knownFather.names[0]})`);
    }
    if (motherName && knownMother?.names?.[0]) {
      considerations.push(`Mother: ${motherName} (known: ${knownMother.names[0]})`);
    }
  }

  // Date matching
  if (eventYear) {
    const knownYears = buildKnownYears(couple);

    if (candidate.event_type === "marriage" && context?.husband?.marriage_years?.[0]) {
      const knownYear = context.husband.marriage_years[0];
      if (eventYear === knownYear) {
        matches.push({ label: "Year", status: "match", detail: `${eventYear} ✓ matches known marriage year` });
      } else {
        matches.push({ label: "Year", status: "mismatch", detail: `${eventYear} ≠ known year ${knownYear}` });
        mismatches.push(`Year ${eventYear} doesn't match known marriage year ${knownYear}`);
      }
    }

    // Calculate implications
    if (candidate.event_type === "marriage") {
      const husbandAge = parseAge(
        candidate.role_facts.find(f => f.role === "husband" && f.fact_type === "age")?.value || ""
      );
      const wifeAge = parseAge(
        candidate.role_facts.find(f => f.role === "wife" && f.fact_type === "age")?.value || ""
      );

      if (husbandAge) {
        const isPlausible = husbandAge >= 18 && husbandAge <= 50;
        implications.push({ text: `He married at age ${husbandAge}`, isPlausible });
      }
      if (wifeAge) {
        const isPlausible = wifeAge >= 16 && wifeAge <= 45;
        implications.push({ text: `She married at age ${wifeAge}`, isPlausible });
      }

      if (knownYears.childBirth && eventYear) {
        const yearsBeforeChild = knownYears.childBirth - eventYear;
        const isPlausible = yearsBeforeChild >= 0 && yearsBeforeChild <= 20;
        implications.push({ text: `Child born ${yearsBeforeChild} year(s) after marriage`, isPlausible });
      }
    } else if (candidate.event_type === "birth") {
      const birthYear = eventYear;

      if (knownYears.marriage) {
        const ageAtMarriage = knownYears.marriage - birthYear;
        const isPlausible = ageAtMarriage >= 16 && ageAtMarriage <= 50;
        implications.push({ text: `Married at age ${ageAtMarriage}`, isPlausible });
      }
      if (knownYears.childBirth) {
        const ageAtChildBirth = knownYears.childBirth - birthYear;
        const isPlausible = ageAtChildBirth >= 18 && ageAtChildBirth <= 55;
        implications.push({ text: `${ageAtChildBirth} years old at child's birth`, isPlausible });
      }
    } else if (candidate.event_type === "death") {
      const deathAge = parseAge(
        candidate.role_facts.find(f => f.role === "deceased" && f.fact_type === "age")?.value || ""
      );
      if (deathAge) {
        const birthYear = eventYear - deathAge;
        const isPlausible = deathAge >= 20 && deathAge <= 100;
        implications.push({ text: `Died at age ${deathAge} (born ~${birthYear})`, isPlausible });

        if (knownYears.marriage) {
          const ageAtMarriage = knownYears.marriage - birthYear;
          implications.push({ text: `Married at age ${ageAtMarriage}`, isPlausible: ageAtMarriage >= 16 && ageAtMarriage <= 50 });
        }
      }
    }
  }

  // Place matching
  if (candidate.event_place && context) {
    const knownPlaces = new Set<string>();
    [context.husband, context.wife, context.child].forEach(p => {
      p?.places?.forEach(place => knownPlaces.add(place.toLowerCase()));
      p?.birth_places?.forEach(place => knownPlaces.add(place.toLowerCase()));
      p?.death_places?.forEach(place => knownPlaces.add(place.toLowerCase()));
      p?.marriage_places?.forEach(place => knownPlaces.add(place.toLowerCase()));
    });

    const eventPlaceLower = candidate.event_place.toLowerCase();
    const placeMatches = [...knownPlaces].some(p => eventPlaceLower.includes(p) || p.includes(eventPlaceLower));

    if (placeMatches) {
      matches.push({ label: "Place", status: "match", detail: `${candidate.event_place} ✓ matches known location` });
    } else {
      considerations.push(`Place: ${candidate.event_place} (not in known places)`);
    }
  }

  return { matches, considerations, implications, mismatches };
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
        <div className="empty-text">Select a candidate to see details</div>
      </div>
    );
  }

  const { matches, considerations, implications, mismatches } = analyzeMatches(candidate, couple, slotKey);

  return (
    <>
      <div className="candidate-detail">
        <div className="detail-header">
          <div className="detail-place">{candidate.event_place || "Unknown place"}</div>
          <div className="detail-date">{candidate.event_date || "Unknown date"}</div>
        </div>

        {matches.length > 0 && (
          <div className="detail-section">
            <div className="section-title matches-title">✓ Matches</div>
            <ul className="match-list">
              {matches.map((m, i) => (
                <li key={i} className={`match-item status-${m.status}`}>
                  <span className="match-label">{m.label}:</span>
                  <span className="match-detail">{m.detail}</span>
                </li>
              ))}
            </ul>
          </div>
        )}

        {considerations.length > 0 && (
          <div className="detail-section">
            <div className="section-title considerations-title">⚠ Considerations</div>
            <ul className="consideration-list">
              {considerations.map((c, i) => (
                <li key={i}>{c}</li>
              ))}
            </ul>
          </div>
        )}

        {implications.length > 0 && (
          <div className="detail-section">
            <div className="section-title implications-title">📊 Implications</div>
            <div className="implications-intro">If this is correct:</div>
            <ul className="implication-list">
              {implications.map((imp, i) => (
                <li key={i} className={imp.isPlausible ? "plausible" : "implausible"}>
                  {imp.text} {imp.isPlausible ? "✓" : "⚠"}
                </li>
              ))}
            </ul>
          </div>
        )}

        {mismatches.length > 0 && (
          <div className="detail-section">
            <div className="section-title mismatches-title">✗ Mismatches</div>
            <ul className="mismatch-list">
              {mismatches.map((m, i) => (
                <li key={i}>{m}</li>
              ))}
            </ul>
          </div>
        )}

        <div className="detail-actions">
          <a href={candidate.url} target="_blank" rel="noopener noreferrer" className="detail-link">
            View on OpenArchieven
          </a>
          <button className="btn-accept-large" onClick={onAccept} disabled={disabled}>
            {disabled ? "Adding..." : "✓ Accept"}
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
          background: #f8f9fa;
          border-radius: 4px;
        }
        .candidate-detail {
          padding: 16px;
          background: white;
          border: 1px solid #e0e0e0;
          border-radius: 4px;
        }
        .detail-header {
          padding-bottom: 12px;
          border-bottom: 2px solid #3498db;
          margin-bottom: 16px;
        }
        .detail-place {
          font-size: 1.2em;
          font-weight: 600;
          color: #2c3e50;
        }
        .detail-date {
          font-size: 0.9em;
          color: #666;
          margin-top: 4px;
        }
        .detail-section {
          margin-bottom: 16px;
        }
        .section-title {
          font-size: 0.85em;
          font-weight: 600;
          margin-bottom: 8px;
          padding-bottom: 4px;
          border-bottom: 1px solid #eee;
        }
        .matches-title { color: #27ae60; }
        .considerations-title { color: #f39c12; }
        .implications-title { color: #3498db; }
        .mismatches-title { color: #e74c3c; }
        .match-list, .consideration-list, .implication-list, .mismatch-list {
          margin: 0;
          padding-left: 0;
          list-style: none;
        }
        .match-list li, .consideration-list li, .implication-list li, .mismatch-list li {
          padding: 4px 0;
          font-size: 0.9em;
        }
        .match-item.status-match { color: #27ae60; }
        .match-item.status-partial { color: #f39c12; }
        .match-item.status-mismatch { color: #e74c3c; }
        .match-label {
          font-weight: 500;
          margin-right: 4px;
        }
        .implications-intro {
          font-size: 0.85em;
          color: #666;
          font-style: italic;
          margin-bottom: 6px;
        }
        .implication-list li.plausible { color: #27ae60; }
        .implication-list li.implausible { color: #e74c3c; }
        .mismatch-list li { color: #e74c3c; }
        .detail-actions {
          display: flex;
          justify-content: space-between;
          align-items: center;
          margin-top: 20px;
          padding-top: 16px;
          border-top: 1px solid #e0e0e0;
        }
        .detail-link {
          color: #3498db;
          text-decoration: none;
          font-size: 0.9em;
        }
        .detail-link:hover {
          text-decoration: underline;
        }
        .btn-accept-large {
          padding: 10px 24px;
          background: #27ae60;
          color: white;
          border: none;
          border-radius: 4px;
          cursor: pointer;
          font-size: 1em;
          font-weight: 500;
        }
        .btn-accept-large:hover {
          background: #219a52;
        }
        .btn-accept-large:disabled {
          background: #bdc3c7;
          cursor: not-allowed;
        }
      `}</style>
    </>
  );
}
