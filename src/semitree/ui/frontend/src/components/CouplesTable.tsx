import type { CoupleListItem, SourceStatus } from "../types";

interface CouplesTableProps {
  couples: CoupleListItem[];
  onSelectCouple: (coupleId: string) => void;
}

function StatusIcon({ status }: { status: SourceStatus }) {
  if (status.has_source) {
    return <span className="status-yes">✓</span>;
  }
  return <span className="status-no">○</span>;
}

function isInitSource(sourceId: string | null): boolean {
  return sourceId !== null && sourceId.startsWith("init:");
}

function isGenerationAllInit(couples: CoupleListItem[]): boolean {
  // Check if all sources in this generation are init sources
  // Requires at least one source to exist, and all must be init
  let hasAnySource = false;

  for (const couple of couples) {
    const sources = [
      couple.birth_father.source_id,
      couple.birth_mother.source_id,
      couple.marriage.source_id,
      couple.death_father.source_id,
      couple.death_mother.source_id,
    ].filter((id): id is string => id !== null);

    for (const sourceId of sources) {
      hasAnySource = true;
      if (!isInitSource(sourceId)) {
        return false;
      }
    }
  }
  return hasAnySource;
}

interface GenerationTableProps {
  generation: number;
  couples: CoupleListItem[];
  isGrayed: boolean;
  onSelectCouple: (coupleId: string) => void;
}

function GenerationTable({
  generation,
  couples,
  isGrayed,
  onSelectCouple,
}: GenerationTableProps) {
  const genLabels = ["Parents", "Grandparents", "Great-grandparents"];
  const label = genLabels[generation] || `Generation ${generation}`;

  return (
    <div className={`generation-section ${isGrayed ? "grayed" : ""}`}>
      <h3 className="generation-header">
        {label}
        {isGrayed && <span className="init-badge">init data</span>}
      </h3>
      <table className="couples-table">
        <colgroup>
          <col style={{ width: "28%" }} />
          <col style={{ width: "6%" }} />
          <col style={{ width: "28%" }} />
          <col style={{ width: "6%" }} />
          <col style={{ width: "5%" }} />
          <col style={{ width: "5%" }} />
          <col style={{ width: "5%" }} />
          <col style={{ width: "5%" }} />
          <col style={{ width: "5%" }} />
          <col style={{ width: "80px" }} />
        </colgroup>
        <thead>
          <tr>
            <th>Father ♂</th>
            <th>Born</th>
            <th>Mother ♀</th>
            <th>Born</th>
            <th>B♂</th>
            <th>B♀</th>
            <th>Mar</th>
            <th>D♂</th>
            <th>D♀</th>
            <th></th>
          </tr>
        </thead>
        <tbody>
          {couples.map((couple) => (
            <tr key={couple.couple_id}>
              <td>{couple.father_name}</td>
              <td>{couple.birth_year_father ?? ""}</td>
              <td>{couple.mother_name}</td>
              <td>{couple.birth_year_mother ?? ""}</td>
              <td>
                <StatusIcon status={couple.birth_father} />
              </td>
              <td>
                <StatusIcon status={couple.birth_mother} />
              </td>
              <td>
                <StatusIcon status={couple.marriage} />
              </td>
              <td>
                <StatusIcon status={couple.death_father} />
              </td>
              <td>
                <StatusIcon status={couple.death_mother} />
              </td>
              <td>
                <button onClick={() => onSelectCouple(couple.couple_id)}>
                  Refine
                </button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function CouplesTable({ couples, onSelectCouple }: CouplesTableProps) {
  // Group couples by generation
  const byGeneration = new Map<number, CoupleListItem[]>();
  for (const couple of couples) {
    const gen = couple.generation;
    if (!byGeneration.has(gen)) {
      byGeneration.set(gen, []);
    }
    byGeneration.get(gen)!.push(couple);
  }

  // Sort generations and couples within each generation
  const generations = Array.from(byGeneration.keys()).sort((a, b) => a - b);

  return (
    <div className="couples-table-container">
      {generations.map((gen) => {
        const genCouples = byGeneration.get(gen)!;
        genCouples.sort((a, b) => a.position - b.position);
        const isGrayed = isGenerationAllInit(genCouples);

        return (
          <GenerationTable
            key={gen}
            generation={gen}
            couples={genCouples}
            isGrayed={isGrayed}
            onSelectCouple={onSelectCouple}
          />
        );
      })}

      {couples.length === 0 && (
        <p className="no-couples">No couples found in the tree.</p>
      )}

      <style>{`
        .couples-table-container {
          overflow-x: auto;
        }
        .generation-section {
          margin-bottom: 32px;
        }
        .generation-section.grayed {
          opacity: 0.5;
        }
        .generation-header {
          margin: 0 0 12px 0;
          font-size: 1.1em;
          color: #2c3e50;
          display: flex;
          align-items: center;
          gap: 12px;
        }
        .init-badge {
          font-size: 0.7em;
          font-weight: normal;
          background: #bdc3c7;
          color: white;
          padding: 2px 8px;
          border-radius: 4px;
        }
        .couples-table {
          width: 100%;
          border-collapse: collapse;
          table-layout: fixed;
        }
        .couples-table th,
        .couples-table td {
          padding: 8px 12px;
          text-align: left;
          border-bottom: 1px solid #ddd;
        }
        .couples-table th:nth-child(2),
        .couples-table td:nth-child(2),
        .couples-table th:nth-child(4),
        .couples-table td:nth-child(4) {
          text-align: center;
        }
        .couples-table th:nth-child(n+5):nth-child(-n+9),
        .couples-table td:nth-child(n+5):nth-child(-n+9) {
          text-align: center;
          padding: 8px 4px;
        }
        .couples-table th:last-child,
        .couples-table td:last-child {
          width: 1%;
          white-space: nowrap;
        }
        .couples-table th {
          background: #f5f5f5;
          font-weight: bold;
          font-size: 0.9em;
        }
        .couples-table tr:hover {
          background: #f9f9f9;
        }
        .status-yes {
          color: var(--color-success);
          font-weight: bold;
        }
        .status-no {
          color: var(--color-text-light);
        }
        .couples-table button {
          padding: 4px 12px;
          cursor: pointer;
          background: var(--color-primary);
          color: white;
          border: none;
          border-radius: var(--radius);
          font-size: 0.85em;
        }
        .couples-table button:hover {
          background: var(--color-primary-hover);
        }
        .no-couples {
          text-align: center;
          color: #7f8c8d;
          padding: 40px;
        }
      `}</style>
    </div>
  );
}
