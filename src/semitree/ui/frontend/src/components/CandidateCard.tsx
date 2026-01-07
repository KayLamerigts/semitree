import type { Candidate, CoupleDetailData } from "../types";
import type { SlotKey } from "./SlotPanel";

export interface KnownYears {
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

function getAgeFromFacts(roleFacts: { role: string; fact_type: string; value: string }[], role: string): number | null {
  const ageFact = roleFacts.find(f => f.role === role && f.fact_type === "age");
  if (!ageFact) return null;
  return parseAge(ageFact.value);
}

function calculateImplications(
  candidate: Candidate,
  slotKey: SlotKey,
  known: KnownYears
): string[] {
  const eventYear = extractYearNumber(candidate.event_date);
  if (!eventYear) return [];

  const implications: string[] = [];
  const isFather = slotKey.includes("father") || slotKey === "marriage";
  const isMother = slotKey.includes("mother") || slotKey === "marriage";

  if (candidate.event_type === "birth") {
    const birthYear = eventYear;

    if (isFather && !isMother) {
      if (known.marriage !== null) {
        implications.push(`married ${known.marriage - birthYear}`);
      }
      if (known.childBirth !== null) {
        implications.push(`${known.childBirth - birthYear} at child's birth`);
      }
      if (known.husbandDeath !== null) {
        implications.push(`died ${known.husbandDeath - birthYear}`);
      }
    } else if (isMother && !isFather) {
      if (known.marriage !== null) {
        implications.push(`married ${known.marriage - birthYear}`);
      }
      if (known.childBirth !== null) {
        implications.push(`${known.childBirth - birthYear} at child's birth`);
      }
      if (known.wifeDeath !== null) {
        implications.push(`died ${known.wifeDeath - birthYear}`);
      }
    }
  } else if (candidate.event_type === "marriage") {
    const husbandAge = getAgeFromFacts(candidate.role_facts, "husband");
    const wifeAge = getAgeFromFacts(candidate.role_facts, "wife");

    if (known.childBirth !== null) {
      const parts: string[] = [];
      if (husbandAge !== null) {
        const husbandBirth = eventYear - husbandAge;
        parts.push(`♂${known.childBirth - husbandBirth}`);
      }
      if (wifeAge !== null) {
        const wifeBirth = eventYear - wifeAge;
        parts.push(`♀${known.childBirth - wifeBirth}`);
      }
      if (parts.length > 0) {
        implications.push(`${parts.join(" ")} at child's birth`);
      }
    }

    if (husbandAge !== null && known.husbandDeath !== null) {
      const husbandBirth = eventYear - husbandAge;
      implications.push(`♂died ${known.husbandDeath - husbandBirth}`);
    }
    if (wifeAge !== null && known.wifeDeath !== null) {
      const wifeBirth = eventYear - wifeAge;
      implications.push(`♀died ${known.wifeDeath - wifeBirth}`);
    }
  } else if (candidate.event_type === "death") {
    const deceasedRole = "deceased";
    const age = getAgeFromFacts(candidate.role_facts, deceasedRole);
    if (age !== null) {
      const birthYear = eventYear - age;

      if (slotKey === "death_father") {
        if (known.marriage !== null) {
          implications.push(`married ${known.marriage - birthYear}`);
        }
        if (known.childBirth !== null) {
          implications.push(`${known.childBirth - birthYear} at child's birth`);
        }
      } else if (slotKey === "death_mother") {
        if (known.marriage !== null) {
          implications.push(`married ${known.marriage - birthYear}`);
        }
        if (known.childBirth !== null) {
          implications.push(`${known.childBirth - birthYear} at child's birth`);
        }
      }
    }
  }

  return implications;
}

function groupRoleFactsBySubject(candidate: Candidate): {
  groom: { role: string; factType: string; value: string }[];
  bride: { role: string; factType: string; value: string }[];
  subject: { role: string; factType: string; value: string }[];
} {
  const groom: { role: string; factType: string; value: string }[] = [];
  const bride: { role: string; factType: string; value: string }[] = [];
  const subject: { role: string; factType: string; value: string }[] = [];

  for (const fact of candidate.role_facts) {
    const item = { role: fact.role, factType: fact.fact_type, value: fact.value };
    if (fact.role.startsWith("husband") || fact.role === "husband") {
      groom.push(item);
    } else if (fact.role.startsWith("wife") || fact.role === "wife") {
      bride.push(item);
    } else {
      subject.push(item);
    }
  }

  return { groom, bride, subject };
}

function getRoleColorClass(role: string): string {
  if (role === "husband" || role === "child" || role === "deceased") {
    return "role-male";
  }
  if (role === "husband_father" || role === "father") {
    return "role-male-parent";
  }
  if (role === "husband_mother") {
    return "role-male-parent";
  }
  if (role === "wife") {
    return "role-female";
  }
  if (role === "wife_father" || role === "mother") {
    return "role-female-parent";
  }
  if (role === "wife_mother") {
    return "role-female-parent";
  }
  return "";
}

interface CandidateCardProps {
  candidate: Candidate;
  onAccept: () => void;
  disabled: boolean;
  slotKey: SlotKey;
  knownYears: KnownYears;
}

export function CandidateCard({ candidate, onAccept, disabled, slotKey, knownYears }: CandidateCardProps) {
  const isMarriage = candidate.event_type === "marriage";
  const grouped = groupRoleFactsBySubject(candidate);
  const implications = calculateImplications(candidate, slotKey, knownYears);

  const renderFactsTable = (facts: { role: string; factType: string; value: string }[]) => {
    const filtered = facts.filter(f => f.factType !== "sex");
    return (
      <table className="candidate-facts-table">
        <tbody>
          {filtered.map((fact, i) => (
            <tr key={i} className={fact.factType === "name" ? getRoleColorClass(fact.role) : ""}>
              <td className="fact-role">{fact.role}</td>
              <td className="fact-type">{fact.factType}</td>
              <td className="fact-value">{fact.value}</td>
            </tr>
          ))}
        </tbody>
      </table>
    );
  };

  return (
    <>
      <div className="candidate-card">
        <div className="candidate-card-header">
          <div className="candidate-place-prominent">{candidate.event_place || "Unknown place"}</div>
          <div className="candidate-date">{candidate.event_date || "?"}</div>
          {implications.length > 0 && (
            <div className="candidate-implications">→ {implications.join(", ")}</div>
          )}
        </div>

        <div className="candidate-card-body">
          {isMarriage ? (
            <>
              <div className="candidate-section">
                <div className="section-label">GROOM</div>
                {renderFactsTable(grouped.groom)}
              </div>
              <div className="candidate-section">
                <div className="section-label">BRIDE</div>
                {renderFactsTable(grouped.bride)}
              </div>
            </>
          ) : (
            renderFactsTable(grouped.subject)
          )}
        </div>

        <div className="candidate-card-footer">
          <a href={candidate.url} target="_blank" rel="noopener noreferrer" className="candidate-link">
            View on OpenArchieven →
          </a>
          <button className="btn-accept" onClick={onAccept} disabled={disabled}>
            Accept
          </button>
        </div>
      </div>
      <style>{`
        .candidate-card {
          background: white;
          border: 1px solid #ddd;
          border-radius: 4px;
          margin-bottom: 8px;
          font-size: 0.85em;
        }
        .candidate-card-header {
          padding: 10px 12px;
          background: #f0f4f8;
          border-bottom: 1px solid #d0d8e0;
        }
        .candidate-place-prominent {
          font-weight: 600;
          color: #2c3e50;
          font-size: 1.1em;
          margin-bottom: 2px;
        }
        .candidate-date {
          font-size: 0.9em;
          color: #666;
        }
        .candidate-implications {
          font-size: 0.85em;
          color: #2980b9;
          font-style: italic;
          margin-top: 4px;
        }
        .candidate-card-body {
          padding: 8px 12px;
        }
        .candidate-section {
          margin-bottom: 8px;
        }
        .candidate-section:last-child {
          margin-bottom: 0;
        }
        .section-label {
          font-size: 0.75em;
          font-weight: 600;
          color: #888;
          text-transform: uppercase;
          margin-bottom: 4px;
          padding-bottom: 2px;
          border-bottom: 1px solid #eee;
        }
        .candidate-facts-table {
          width: 100%;
          border-collapse: collapse;
        }
        .candidate-facts-table td {
          padding: 2px 8px 2px 0;
          vertical-align: top;
        }
        .candidate-facts-table .fact-role {
          color: #888;
          white-space: nowrap;
          width: 100px;
        }
        .candidate-facts-table .fact-type {
          color: #666;
          white-space: nowrap;
          width: 60px;
        }
        .candidate-facts-table .fact-value {
          font-weight: 500;
        }
        .candidate-facts-table .role-male {
          background: #e3f2fd;
        }
        .candidate-facts-table .role-male .fact-value {
          color: #1565c0;
          font-weight: 600;
        }
        .candidate-facts-table .role-male-parent {
          background: #f3f8fc;
        }
        .candidate-facts-table .role-male-parent .fact-value {
          color: #5c7a99;
        }
        .candidate-facts-table .role-female {
          background: #fce4ec;
        }
        .candidate-facts-table .role-female .fact-value {
          color: #c62828;
          font-weight: 600;
        }
        .candidate-facts-table .role-female-parent {
          background: #fdf2f4;
        }
        .candidate-facts-table .role-female-parent .fact-value {
          color: #996b73;
        }
        .candidate-card-footer {
          padding: 8px 12px;
          background: #fafafa;
          border-top: 1px solid #e0e0e0;
          display: flex;
          justify-content: space-between;
          align-items: center;
        }
        .candidate-link {
          color: #3498db;
          font-size: 0.9em;
          text-decoration: none;
        }
        .candidate-link:hover {
          text-decoration: underline;
        }
        .btn-accept {
          padding: 4px 12px;
          background: #27ae60;
          color: white;
          border: none;
          border-radius: 4px;
          cursor: pointer;
          font-size: 0.85em;
        }
        .btn-accept:hover {
          background: #219a52;
        }
        .btn-accept:disabled {
          background: #bdc3c7;
          cursor: not-allowed;
        }
      `}</style>
    </>
  );
}
