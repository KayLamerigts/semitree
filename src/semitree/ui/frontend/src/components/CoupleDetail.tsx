import { useState, useEffect } from "react";
import type { CoupleDetail as CoupleDetailType, SourceStatus, SourceInfo, PersonContext, YearRange, Candidate } from "../types";
import { getCandidates } from "../api/client";

interface CoupleDetailProps {
  couple: CoupleDetailType;
  onBack: () => void;
  onAddUrl: (coupleId: string, slot: string, url: string) => Promise<void>;
}

type SlotKey = "birth_father" | "birth_mother" | "marriage" | "death_father" | "death_mother";

interface SlotInfo {
  key: SlotKey;
  label: string;
  icon: string;
}

const SLOTS: SlotInfo[] = [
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

function formatList(items: (string | number)[]): string {
  if (items.length === 0) return "—";
  return items.join(", ");
}

function linkifyJson(json: string): React.ReactNode[] {
  // Split JSON by URLs and make them clickable
  const urlRegex = /(https?:\/\/[^\s"]+)/g;
  const parts = json.split(urlRegex);
  return parts.map((part, i) => {
    if (urlRegex.test(part)) {
      // Reset regex lastIndex since we're reusing it
      urlRegex.lastIndex = 0;
      return (
        <a key={i} href={part} target="_blank" rel="noopener noreferrer" className="json-link">
          {part}
        </a>
      );
    }
    return part;
  });
}

type HighlightRole = "husband" | "wife";

// Known years from existing sources and context
interface KnownYears {
  childBirth: number | null;
  marriage: number | null;
  husbandBirth: number | null;
  wifeBirth: number | null;
  husbandDeath: number | null;
  wifeDeath: number | null;
}

// Extract numeric year from date string like "12-05-1864" or "1864"
function extractYearNumber(dateStr: string | null): number | null {
  if (!dateStr) return null;
  const parts = dateStr.split("-");
  const yearStr = parts[parts.length - 1];
  const year = parseInt(yearStr, 10);
  return isNaN(year) ? null : year;
}

// Parse age from string like "25 years" or "25"
function parseAge(ageStr: string): number | null {
  const match = ageStr.match(/(\d+)/);
  if (!match) return null;
  return parseInt(match[1], 10);
}

// Build KnownYears from couple data
function buildKnownYears(couple: CoupleDetailType): KnownYears {
  return {
    childBirth: couple.search_context?.child?.birth_years?.[0] ?? null,
    marriage: couple.marriage.has_source ? extractYearNumber(couple.marriage.event_date) : null,
    husbandBirth: couple.birth_father.has_source ? extractYearNumber(couple.birth_father.event_date) : null,
    wifeBirth: couple.birth_mother.has_source ? extractYearNumber(couple.birth_mother.event_date) : null,
    husbandDeath: couple.death_father.has_source ? extractYearNumber(couple.death_father.event_date) : null,
    wifeDeath: couple.death_mother.has_source ? extractYearNumber(couple.death_mother.event_date) : null,
  };
}

// Get age from role facts for a specific role
function getAgeFromFacts(roleFacts: { role: string; fact_type: string; value: string }[], role: string): number | null {
  const ageFact = roleFacts.find(f => f.role === role && f.fact_type === "age");
  if (!ageFact) return null;
  return parseAge(ageFact.value);
}

// Calculate implications for a candidate based on known years
function calculateImplications(
  candidate: Candidate,
  slotKey: SlotKey,
  known: KnownYears
): string[] {
  const eventYear = extractYearNumber(candidate.event_date);
  if (!eventYear) return [];

  const implications: string[] = [];

  // Determine which person we're looking at based on slot
  const isFather = slotKey.includes("father") || slotKey === "marriage";
  const isMother = slotKey.includes("mother") || slotKey === "marriage";

  if (candidate.event_type === "birth") {
    // Birth record: event year IS the birth year
    const birthYear = eventYear;

    if (isFather && !isMother) {
      // Birth of father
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
      // Birth of mother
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
    // Marriage record: need ages to calculate birth years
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

    // Also show age at death if known
    if (husbandAge !== null && known.husbandDeath !== null) {
      const husbandBirth = eventYear - husbandAge;
      implications.push(`♂died ${known.husbandDeath - husbandBirth}`);
    }
    if (wifeAge !== null && known.wifeDeath !== null) {
      const wifeBirth = eventYear - wifeAge;
      implications.push(`♀died ${known.wifeDeath - wifeBirth}`);
    }
  } else if (candidate.event_type === "death") {
    // Death record: need age to calculate birth year
    const deceasedRole = slotKey === "death_father" ? "deceased" : "deceased";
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

// Helper to group role facts by subject for candidate display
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
      // child, deceased, father, mother
      subject.push(item);
    }
  }

  return { groom, bride, subject };
}

interface CandidateCardProps {
  candidate: Candidate;
  onAccept: () => void;
  disabled: boolean;
  slotKey: SlotKey;
  knownYears: KnownYears;
}

function CandidateCard({ candidate, onAccept, disabled, slotKey, knownYears }: CandidateCardProps) {
  const isMarriage = candidate.event_type === "marriage";
  const grouped = groupRoleFactsBySubject(candidate);
  const implications = calculateImplications(candidate, slotKey, knownYears);

  // Get color class based on role
  const getRoleColorClass = (role: string): string => {
    // Male roles - blue shades
    if (role === "husband" || role === "child" || role === "deceased") {
      return "role-male";
    }
    if (role === "husband_father" || role === "father") {
      return "role-male-parent";
    }
    if (role === "husband_mother") {
      return "role-male-parent";
    }
    // Female roles - red/pink shades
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
  };

  // Filter out sex facts and render with role-based coloring for names only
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
  );
}

function getHighlightRoles(slotKey: SlotKey): HighlightRole[] {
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

function getInferredYearRange(couple: CoupleDetailType, slotKey: SlotKey): YearRange | null {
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

function formatYearRange(range: YearRange | null): string {
  if (!range) return "Unknown";
  if (range.start === null && range.end === null) return "Unknown";
  if (range.start === null) return `before ${range.end}`;
  if (range.end === null) return `after ${range.start}`;
  if (range.start === range.end) return `${range.start}`;
  return `${range.start} – ${range.end}`;
}

interface ContextRowProps {
  role: string;
  person: PersonContext | null;
  isTarget?: boolean;
}

function getContextRoleClass(role: string): string {
  if (role === "Husband") return "context-role-male";
  if (role === "Wife") return "context-role-female";
  if (role === "Husband's Father" || role === "Husband's Mother") return "context-role-male-parent";
  if (role === "Wife's Father" || role === "Wife's Mother") return "context-role-female-parent";
  return "";
}

function ContextRow({ role, person, isTarget }: ContextRowProps) {
  if (!person) return null;

  const roleClass = getContextRoleClass(role);
  const targetClass = isTarget ? "target-row" : "";

  return (
    <tr className={`${roleClass} ${targetClass}`.trim()}>
      <td className="role-cell">{role}</td>
      <td className="name-cell">{formatList(person.names)}</td>
      <td>{formatList(person.birth_years)}</td>
      <td>{formatList(person.birth_places)}</td>
      <td>{formatList(person.death_years)}</td>
      <td>{formatList(person.death_places)}</td>
      <td>{formatList(person.marriage_years)}</td>
      <td>{formatList(person.marriage_places)}</td>
    </tr>
  );
}

interface SlotPanelProps {
  slot: SlotInfo;
  status: SourceStatus;
  isSelected: boolean;
  onClick: () => void;
}

function SlotPanel({ slot, status, isSelected, onClick }: SlotPanelProps) {
  return (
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
  );
}

interface SourceCardProps {
  source: SourceInfo;
  index: number;
}

function SourceCard({ source, index }: SourceCardProps) {
  return (
    <div className="source-card">
      <div className="source-card-header">
        <div className="source-card-title">
          Source #{index + 1} <span className="source-id-inline">{source.source_id}</span>
        </div>
        {source.url && (
          <a href={source.url} target="_blank" rel="noopener noreferrer" className="source-link">
            View on OpenArchieven →
          </a>
        )}
      </div>

      <table className="facts-table event-table">
        <tbody>
          <tr>
            <td>type</td>
            <td>{source.event_type || <span className="unknown">unknown</span>}</td>
          </tr>
          <tr>
            <td>date</td>
            <td>{source.event_date || <span className="unknown">unknown</span>}</td>
          </tr>
          <tr>
            <td>place</td>
            <td>{source.event_place || <span className="unknown">unknown</span>}</td>
          </tr>
        </tbody>
      </table>

      {source.role_facts.length > 0 && (
        <table className="facts-table">
          <thead>
            <tr>
              <th>Role</th>
              <th>Fact</th>
              <th>Value</th>
            </tr>
          </thead>
          <tbody>
            {source.role_facts.map((fact, i) => (
              <tr key={i}>
                <td>{fact.role}</td>
                <td>{fact.fact_type}</td>
                <td>{fact.value}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}

      {source.metadata_json && (
        <div className="source-metadata">
          <div className="metadata-title">Metadata</div>
          <pre className="metadata-json">{linkifyJson(source.metadata_json)}</pre>
        </div>
      )}
    </div>
  );
}

interface DetailPanelProps {
  couple: CoupleDetailType;
  slotKey: SlotKey;
  status: SourceStatus;
  onAddUrl: (url: string) => Promise<void>;
}

function DetailPanel({ couple, slotKey, status, onAddUrl }: DetailPanelProps) {
  const [showUrlForm, setShowUrlForm] = useState(false);
  const [url, setUrl] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [candidates, setCandidates] = useState<Candidate[]>([]);
  const [loadingCandidates, setLoadingCandidates] = useState(false);
  const [candidatesError, setCandidatesError] = useState<string | null>(null);

  const context = couple.search_context;
  const highlightRoles = getHighlightRoles(slotKey);
  const knownYears = buildKnownYears(couple);

  // Get existing URLs from sources to filter candidates
  const existingUrls = new Set(
    (status.sources || []).map(s => s.url).filter((u): u is string => u !== null)
  );

  // Fetch candidates when slot changes
  useEffect(() => {
    setLoadingCandidates(true);
    setCandidatesError(null);
    getCandidates(couple.couple_id, slotKey)
      .then(setCandidates)
      .catch(err => setCandidatesError(err instanceof Error ? err.message : "Failed to search"))
      .finally(() => setLoadingCandidates(false));
  }, [couple.couple_id, slotKey]);

  // Filter candidates to exclude URLs already in sources
  const filteredCandidates = candidates.filter(c => !existingUrls.has(c.url));

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!url.trim()) return;
    setSubmitting(true);
    try {
      await onAddUrl(url);
      setUrl("");
      setShowUrlForm(false);
    } finally {
      setSubmitting(false);
    }
  };

  const handleAccept = async (candidateUrl: string) => {
    setSubmitting(true);
    try {
      await onAddUrl(candidateUrl);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="detail-panel">
      <div className="context-section">
        <div className="context-title">Search Context</div>
        {context ? (
          <table className="context-table">
            <thead>
              <tr className="header-group">
                <th rowSpan={2}>Role</th>
                <th rowSpan={2}>Names</th>
                <th colSpan={2}>Birth</th>
                <th colSpan={2}>Death</th>
                <th colSpan={2}>Marriage</th>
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
              {context.child && <tr className="context-spacer"><td colSpan={8}></td></tr>}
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
        ) : (
          <div className="no-context">No context available</div>
        )}

        <div className="search-extras">
          <div className="search-extra-item">
            <span className="extra-label">Inferred years:</span>
            <span className="extra-value">{formatYearRange(getInferredYearRange(couple, slotKey))}</span>
          </div>
          {couple.additional_search_info && couple.additional_search_info.husband_alternative_lastnames.length > 0 && (
            <div className="search-extra-item">
              <span className="extra-label">Husband alt. names:</span>
              <span className="extra-value">{couple.additional_search_info.husband_alternative_lastnames.join(", ")}</span>
            </div>
          )}
          {couple.additional_search_info && couple.additional_search_info.wife_alternative_lastnames.length > 0 && (
            <div className="search-extra-item">
              <span className="extra-label">Wife alt. names:</span>
              <span className="extra-value">{couple.additional_search_info.wife_alternative_lastnames.join(", ")}</span>
            </div>
          )}
        </div>
      </div>

      {/* Sources Section */}
      {status.sources && status.sources.length > 0 && (
        <div className="sources-section">
          <div className="sources-header">
            <div className="sources-title">
              Sources <span className="sources-count">({status.sources.length})</span>
            </div>
          </div>
          {status.sources.map((source, idx) => (
            <SourceCard key={source.source_id} source={source} index={idx} />
          ))}
        </div>
      )}

      {/* Add Source Section - Always shown */}
      <div className="add-source-section">
        <div className="add-source-header">
          <button
            className="btn-secondary"
            onClick={() => setShowUrlForm(!showUrlForm)}
            disabled={submitting}
          >
            {showUrlForm ? "Cancel" : "Enter URL manually"}
          </button>
        </div>

        {showUrlForm && (
          <form className="url-form" onSubmit={handleSubmit}>
            <input
              type="url"
              value={url}
              onChange={(e) => setUrl(e.target.value)}
              placeholder="https://www.openarchieven.nl/..."
              disabled={submitting}
              autoFocus
            />
            <button type="submit" className="btn-primary" disabled={submitting || !url.trim()}>
              {submitting ? "Adding..." : "Add"}
            </button>
          </form>
        )}

        <div className="candidates-section">
          <div className="candidates-title">Possible Matches</div>
          {loadingCandidates && (
            <div className="candidates-loading">Loading candidates...</div>
          )}
          {candidatesError && (
            <div className="candidates-error">{candidatesError}</div>
          )}
          {!loadingCandidates && !candidatesError && filteredCandidates.length === 0 && (
            <div className="candidates-empty">No candidates found</div>
          )}
          {filteredCandidates.map((c) => (
            <CandidateCard
              key={c.source_id}
              candidate={c}
              onAccept={() => handleAccept(c.url)}
              disabled={submitting}
              slotKey={slotKey}
              knownYears={knownYears}
            />
          ))}
        </div>
      </div>
    </div>
  );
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

        .detail-area {
          flex: 1;
        }
        .detail-panel {
          padding: 16px;
          border: 1px solid #ddd;
          border-radius: 4px;
          background: #fafafa;
        }

        .context-section {
          margin-bottom: 16px;
          padding-bottom: 12px;
          border-bottom: 1px solid #e0e0e0;
          overflow-x: auto;
        }
        .context-title {
          font-size: 0.75em;
          text-transform: uppercase;
          color: #888;
          margin-bottom: 8px;
        }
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
        .no-context {
          color: #888;
          font-style: italic;
        }
        .context-spacer td {
          height: 8px;
          border-bottom: none;
        }
        /* Role-based coloring for context table */
        .context-table .context-role-male {
          background: #e3f2fd;
        }
        .context-table .context-role-male .name-cell {
          color: #1565c0;
        }
        .context-table .context-role-female {
          background: #fce4ec;
        }
        .context-table .context-role-female .name-cell {
          color: #c62828;
        }
        .context-table .context-role-male-parent {
          background: #f3f8fc;
        }
        .context-table .context-role-male-parent .name-cell {
          color: #5c7a99;
        }
        .context-table .context-role-female-parent {
          background: #fdf2f4;
        }
        .context-table .context-role-female-parent .name-cell {
          color: #996b73;
        }

        .search-extras {
          display: flex;
          flex-wrap: wrap;
          gap: 8px 24px;
          margin-top: 12px;
          padding-top: 10px;
          border-top: 1px solid #e8e8e8;
          font-size: 0.85em;
        }
        .search-extra-item {
          display: flex;
          gap: 6px;
        }
        .extra-label {
          color: #888;
        }
        .extra-value {
          color: #333;
          font-weight: 500;
        }

        .sources-section {
          margin-bottom: 16px;
        }
        .sources-header {
          margin-bottom: 8px;
        }
        .sources-title {
          font-size: 0.75em;
          text-transform: uppercase;
          color: #27ae60;
        }
        .sources-count {
          font-weight: normal;
          color: #666;
        }
        .source-card {
          padding: 12px;
          background: #e8f6e8;
          border-radius: 4px;
          margin-bottom: 8px;
        }
        .source-card-header {
          display: flex;
          justify-content: space-between;
          align-items: center;
          margin-bottom: 8px;
        }
        .source-card-title {
          font-size: 0.85em;
          font-weight: 500;
          color: #27ae60;
        }
        .source-id-inline {
          font-family: monospace;
          font-size: 0.9em;
          color: #666;
          margin-left: 8px;
        }
        .source-link {
          color: #3498db;
          font-size: 0.85em;
        }
        .add-source-section {
          padding-top: 12px;
          border-top: 1px solid #e0e0e0;
        }
        .add-source-header {
          margin-bottom: 12px;
        }
        .facts-table {
          width: 100%;
          border-collapse: collapse;
          font-size: 0.85em;
          margin-bottom: 12px;
        }
        .facts-table th {
          text-align: left;
          padding: 4px 8px;
          background: #d4edda;
          font-weight: 500;
        }
        .facts-table td {
          padding: 4px 8px;
          border-bottom: 1px solid #c8e6c8;
        }
        .facts-table .unknown {
          color: #999;
          font-style: italic;
        }
        .source-metadata {
          margin-bottom: 8px;
          padding-top: 8px;
          border-top: 1px solid #c8e6c8;
        }
        .metadata-title {
          font-size: 0.7em;
          text-transform: uppercase;
          color: #666;
          margin-bottom: 4px;
        }
        .metadata-json {
          background: #f8f8f8;
          border: 1px solid #e0e0e0;
          border-radius: 4px;
          padding: 8px 12px;
          font-size: 0.8em;
          font-family: 'Monaco', 'Menlo', 'Consolas', monospace;
          overflow-x: auto;
          white-space: pre-wrap;
          word-break: break-word;
          margin: 0;
        }
        .json-link {
          color: #3498db;
          text-decoration: underline;
        }
        .json-link:hover {
          color: #2980b9;
        }
        .source-id {
          font-size: 0.75em;
          color: #888;
          font-family: monospace;
          margin-top: 8px;
        }

        .action-buttons {
          display: flex;
          gap: 8px;
          margin-bottom: 16px;
        }
        .btn-primary {
          padding: 8px 16px;
          background: #3498db;
          color: white;
          border: none;
          border-radius: 4px;
          cursor: pointer;
          font-size: 0.9em;
        }
        .btn-primary:hover {
          background: #2980b9;
        }
        .btn-primary:disabled {
          background: #bdc3c7;
          cursor: not-allowed;
        }
        .btn-secondary {
          padding: 8px 16px;
          background: white;
          color: #333;
          border: 1px solid #ddd;
          border-radius: 4px;
          cursor: pointer;
          font-size: 0.9em;
        }
        .btn-secondary:hover {
          background: #f5f5f5;
        }

        .candidates-section {
          margin-top: 12px;
        }
        .candidates-title {
          font-size: 0.8em;
          color: #666;
          margin-bottom: 8px;
        }
        .candidates-loading {
          color: #888;
          padding: 12px 0;
        }
        .candidates-error {
          color: #c0392b;
          padding: 12px 0;
        }
        .candidates-empty {
          color: #888;
          font-style: italic;
          padding: 12px 0;
        }

        /* New CandidateCard styles */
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
        /* Role-based coloring */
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

        .url-form {
          margin-top: 12px;
        }
        .url-form input {
          width: 100%;
          padding: 8px;
          border: 1px solid #ddd;
          border-radius: 4px;
          margin-bottom: 8px;
          font-size: 0.9em;
        }
        .form-buttons {
          display: flex;
          gap: 8px;
        }
      `}</style>
    </div>
  );
}
