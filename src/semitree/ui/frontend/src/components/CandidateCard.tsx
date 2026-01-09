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

function getRoleColorClass(role: string, slotKey: SlotKey): string {
  const isHusbandSlot = slotKey === "birth_father" || slotKey === "death_father" || slotKey === "marriage";

  if (role === "husband") return "role-male";
  if (role === "wife") return "role-female";
  if (role === "child" || role === "deceased") {
    return isHusbandSlot ? "role-male" : "role-female";
  }
  if (role === "husband_father") return "role-husband-father";
  if (role === "husband_mother") return "role-husband-mother";
  if (role === "wife_father") return "role-wife-father";
  if (role === "wife_mother") return "role-wife-mother";
  if (role === "father") return isHusbandSlot ? "role-husband-father" : "role-wife-father";
  if (role === "mother") return isHusbandSlot ? "role-husband-mother" : "role-wife-mother";
  return "";
}

interface CandidateCardProps {
  candidate: Candidate;
  slotKey: SlotKey;
}

export function CandidateCard({ candidate, slotKey }: CandidateCardProps) {
  const isMarriage = candidate.event_type === "marriage";

  const groom: { role: string; factType: string; value: string }[] = [];
  const bride: { role: string; factType: string; value: string }[] = [];
  const subject: { role: string; factType: string; value: string }[] = [];

  for (const fact of candidate.role_facts) {
    if (fact.fact_type === "sex") continue;
    const item = { role: fact.role, factType: fact.fact_type, value: fact.value };
    if (fact.role.startsWith("husband") || fact.role === "husband") {
      groom.push(item);
    } else if (fact.role.startsWith("wife") || fact.role === "wife") {
      bride.push(item);
    } else {
      subject.push(item);
    }
  }

  const place = candidate.event_place;
  const date = candidate.event_date;

  return (
    <>
      <div className="candidate-card">
        <table className="candidate-table">
          <tbody>
            <tr className={place ? "" : "unknown"}>
              <td className="td-label">Place</td>
              <td className="td-value">{place || "Unknown"}</td>
            </tr>
            <tr className={date ? "" : "unknown"}>
              <td className="td-label">Date</td>
              <td className="td-value">{date || "Unknown"}</td>
            </tr>
            {isMarriage && groom.length > 0 && (
              <>
                <tr className="section-row"><td colSpan={2}>Groom</td></tr>
                {groom.map((fact, i) => (
                  <tr key={`g${i}`} className={fact.factType === "name" ? getRoleColorClass(fact.role, slotKey) : ""}>
                    <td className="td-label">{fact.factType}</td>
                    <td className="td-value">{fact.value}</td>
                  </tr>
                ))}
              </>
            )}
            {isMarriage && bride.length > 0 && (
              <>
                <tr className="section-row"><td colSpan={2}>Bride</td></tr>
                {bride.map((fact, i) => (
                  <tr key={`b${i}`} className={fact.factType === "name" ? getRoleColorClass(fact.role, slotKey) : ""}>
                    <td className="td-label">{fact.factType}</td>
                    <td className="td-value">{fact.value}</td>
                  </tr>
                ))}
              </>
            )}
            {!isMarriage && subject.map((fact, i) => (
              <tr key={i} className={fact.factType === "name" ? getRoleColorClass(fact.role, slotKey) : ""}>
                <td className="td-label">{fact.role} {fact.factType}</td>
                <td className="td-value">{fact.value}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <style>{`
        .candidate-card {
          background: white;
          border: 1px solid #e0e0e0;
          border-radius: 4px;
          margin-bottom: 8px;
          font-size: 0.85em;
        }
        .candidate-table {
          width: 100%;
          border-collapse: collapse;
        }
        .candidate-table td {
          padding: 3px 8px;
          border-bottom: 1px solid #f0f0f0;
        }
        .candidate-table tr:last-child td {
          border-bottom: none;
        }
        .td-label {
          color: #666;
          width: 80px;
          font-size: 0.9em;
        }
        .td-value {
          color: #333;
        }
        .candidate-table tr.unknown .td-value {
          color: #f39c12;
        }
        .section-row td {
          font-size: 0.75em;
          font-weight: 600;
          color: #888;
          text-transform: uppercase;
          padding-top: 6px;
          background: #f8f8f8;
        }
        .candidate-table .role-male { background: var(--color-male-bg, #e3f2fd); }
        .candidate-table .role-male .td-value { color: var(--color-male-text, #1976d2); font-weight: 600; }
        .candidate-table .role-female { background: var(--color-female-bg, #fce4ec); }
        .candidate-table .role-female .td-value { color: var(--color-female-text, #d81b60); font-weight: 600; }
        .candidate-table .role-husband-father { background: var(--color-husband-father-bg, #ede7f6); }
        .candidate-table .role-husband-father .td-value { color: var(--color-husband-father-text, #7e57c2); }
        .candidate-table .role-husband-mother { background: var(--color-husband-mother-bg, #e0f2f1); }
        .candidate-table .role-husband-mother .td-value { color: var(--color-husband-mother-text, #26a69a); }
        .candidate-table .role-wife-father { background: var(--color-wife-father-bg, #fff3e0); }
        .candidate-table .role-wife-father .td-value { color: var(--color-wife-father-text, #ef6c00); }
        .candidate-table .role-wife-mother { background: var(--color-wife-mother-bg, #ffcdd2); }
        .candidate-table .role-wife-mother .td-value { color: var(--color-wife-mother-text, #b71c1c); }
      `}</style>
    </>
  );
}
