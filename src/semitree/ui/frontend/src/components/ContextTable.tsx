import type { PersonContext, SearchContext, YearRange, CoupleDetailData } from "../types";
import type { SlotKey } from "./SlotPanel";

type HighlightRole = "husband" | "wife";

function formatList(items: (string | number)[]): string {
  if (items.length === 0) return "—";
  return items.join(", ");
}

function getContextRoleClass(role: string): string {
  if (role === "Husband") return "context-role-male";
  if (role === "Wife") return "context-role-female";
  if (role === "Husband's Father") return "context-role-husband-father";
  if (role === "Husband's Mother") return "context-role-husband-mother";
  if (role === "Wife's Father") return "context-role-wife-father";
  if (role === "Wife's Mother") return "context-role-wife-mother";
  return "";
}

interface ContextRowProps {
  role: string;
  person: PersonContext | null;
  isTarget?: boolean;
}

function ContextRow({ role, person, isTarget }: ContextRowProps) {
  const roleClass = getContextRoleClass(role);
  const targetClass = isTarget ? "target-row" : "";
  const emptyClass = !person ? "empty-row" : "";

  return (
    <tr className={`${roleClass} ${targetClass} ${emptyClass}`.trim()}>
      <td className="role-cell">{role}</td>
      <td className="name-cell">{person ? formatList(person.names) : "—"}</td>
      <td>{person ? formatList(person.birth_years) : "—"}</td>
      <td>{person ? formatList(person.birth_places) : "—"}</td>
      <td>{person ? formatList(person.marriage_years) : "—"}</td>
      <td>{person ? formatList(person.marriage_places) : "—"}</td>
      <td>{person ? formatList(person.death_years) : "—"}</td>
      <td>{person ? formatList(person.death_places) : "—"}</td>
    </tr>
  );
}

export function getHighlightRoles(slotKey: SlotKey): HighlightRole[] {
  switch (slotKey) {
    case "birth_father":
    case "death_father":
      return ["husband"];
    case "birth_mother":
    case "death_mother":
      return ["wife"];
    case "marriage":
      return ["husband", "wife"];
  }
}

export function getInferredYearRange(couple: CoupleDetailData, slotKey: SlotKey): YearRange | null {
  if (!couple.inferred_years) return null;
  switch (slotKey) {
    case "birth_father":
      return couple.inferred_years.birth_husband;
    case "birth_mother":
      return couple.inferred_years.birth_wife;
    case "death_father":
      return couple.inferred_years.death_husband;
    case "death_mother":
      return couple.inferred_years.death_wife;
    case "marriage":
      return couple.inferred_years.marriage;
  }
}

export function formatYearRange(range: YearRange | null): string {
  if (!range) return "Unknown";
  if (range.start === null && range.end === null) return "Unknown";
  if (range.start === null) return `before ${range.end}`;
  if (range.end === null) return `after ${range.start}`;
  if (range.start === range.end) return `${range.start}`;
  return `${range.start} – ${range.end}`;
}

interface ContextTableProps {
  context: SearchContext | null;
  slotKey: SlotKey;
}

export function ContextTable({ context, slotKey }: ContextTableProps) {
  if (!context) {
    return <div className="no-context">No context available</div>;
  }

  const highlightRoles = getHighlightRoles(slotKey);

  return (
    <>
      <table className="context-table">
        <thead>
          <tr className="header-group">
            <th rowSpan={2}>Role</th>
            <th rowSpan={2}>Names</th>
            <th colSpan={2}>Birth</th>
            <th colSpan={2}>Marriage</th>
            <th colSpan={2}>Death</th>
          </tr>
          <tr className="header-sub">
            <th>Year</th>
            <th>Place</th>
            <th>Year</th>
            <th>Place</th>
            <th>Year</th>
            <th>Place</th>
          </tr>
        </thead>
        <tbody>
          <ContextRow role="Child" person={context.child} />
          <tr className="context-spacer"><td colSpan={8}></td></tr>
          <ContextRow role="Husband" person={context.husband} isTarget={highlightRoles.includes("husband")} />
          <ContextRow role="Wife" person={context.wife} isTarget={highlightRoles.includes("wife")} />
          <tr className="context-spacer"><td colSpan={8}></td></tr>
          <ContextRow role="Husband's Father" person={context.husband_father} />
          <ContextRow role="Husband's Mother" person={context.husband_mother} />
          <tr className="context-spacer"><td colSpan={8}></td></tr>
          <ContextRow role="Wife's Father" person={context.wife_father} />
          <ContextRow role="Wife's Mother" person={context.wife_mother} />
        </tbody>
      </table>
      <style>{`
        .context-table {
          width: 100%;
          border-collapse: collapse;
          font-size: 0.85em;
          min-width: 800px;
        }
        .context-table th {
          text-align: left;
          padding: 4px 8px 4px 0;
          font-weight: 500;
          color: #666;
          border-bottom: 1px solid #e0e0e0;
          white-space: nowrap;
        }
        .context-table .header-group th {
          text-align: center;
          border-bottom: 1px solid #ccc;
        }
        .context-table .header-group th[rowSpan] {
          text-align: left;
        }
        .context-table .header-sub th {
          font-weight: 400;
          font-size: 0.9em;
          color: #888;
        }
        .context-table td {
          padding: 4px 8px 4px 0;
          border-bottom: 1px solid #f0f0f0;
        }
        .context-table .role-cell {
          font-weight: 500;
          color: #555;
          white-space: nowrap;
        }
        .context-table .name-cell {
          font-weight: 600;
        }
        .context-table .empty-row td {
          color: #ccc;
        }
        .no-context {
          color: #888;
          font-style: italic;
        }
        .context-spacer td {
          height: 8px;
          border-bottom: none;
        }
        .context-table .context-role-male {
          background: var(--color-male-bg);
        }
        .context-table .context-role-male .name-cell {
          color: var(--color-male-text);
        }
        .context-table .context-role-female {
          background: var(--color-female-bg);
        }
        .context-table .context-role-female .name-cell {
          color: var(--color-female-text);
        }
        .context-table .context-role-husband-father {
          background: var(--color-husband-father-bg);
        }
        .context-table .context-role-husband-father .name-cell {
          color: var(--color-husband-father-text);
        }
        .context-table .context-role-husband-mother {
          background: var(--color-husband-mother-bg);
        }
        .context-table .context-role-husband-mother .name-cell {
          color: var(--color-husband-mother-text);
        }
        .context-table .context-role-wife-father {
          background: var(--color-wife-father-bg);
        }
        .context-table .context-role-wife-father .name-cell {
          color: var(--color-wife-father-text);
        }
        .context-table .context-role-wife-mother {
          background: var(--color-wife-mother-bg);
        }
        .context-table .context-role-wife-mother .name-cell {
          color: var(--color-wife-mother-text);
        }
      `}</style>
    </>
  );
}
