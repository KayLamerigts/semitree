// API types matching backend schemas

export interface RoleFactData {
  role: string;
  fact_type: string;
  value: string;
}

export interface SourceInfo {
  source_id: string;
  event_type: string | null;
  event_date: string | null;
  event_place: string | null;
  url: string | null;
  role_facts: RoleFactData[];
  metadata_json: string | null;
}

export interface SourceStatus {
  has_source: boolean;
  sources: SourceInfo[];  // All sources for this slot
  // Legacy fields (first source)
  source_id: string | null;
  event_type: string | null;
  event_date: string | null;
  event_place: string | null;
  url: string | null;
  role_facts: RoleFactData[];
  metadata_json: string | null;
}

export interface CoupleListItem {
  couple_id: string;
  father_name: string;
  mother_name: string;
  birth_father: SourceStatus;
  birth_mother: SourceStatus;
  marriage: SourceStatus;
  death_father: SourceStatus;
  death_mother: SourceStatus;
  completion: number;
  generation: number;
  position: number;
  birth_year_father: number | null;
  birth_year_mother: number | null;
}

export interface PersonContext {
  names: string[];
  birth_years: number[];
  birth_places: string[];
  death_years: number[];
  death_places: string[];
  marriage_years: number[];
  marriage_places: string[];
  places: string[];
}

export interface SearchContext {
  child: PersonContext | null;
  husband: PersonContext | null;
  wife: PersonContext | null;
  husband_father: PersonContext | null;
  husband_mother: PersonContext | null;
  wife_father: PersonContext | null;
  wife_mother: PersonContext | null;
}

export interface YearRange {
  start: number | null;
  end: number | null;
}

export interface InferredYears {
  birth_husband: YearRange;
  birth_wife: YearRange;
  death_husband: YearRange;
  death_wife: YearRange;
  marriage: YearRange;
}

export interface AdditionalSearchInfo {
  husband_alternative_lastnames: string[];
  wife_alternative_lastnames: string[];
}

export interface CoupleDetail {
  couple_id: string;
  father_id: string;
  mother_id: string;
  father_name: string;
  mother_name: string;
  birth_father: SourceStatus;
  birth_mother: SourceStatus;
  marriage: SourceStatus;
  death_father: SourceStatus;
  death_mother: SourceStatus;
  search_context: SearchContext | null;
  inferred_years: InferredYears | null;
  additional_search_info: AdditionalSearchInfo | null;
}

export interface AddSourceRequest {
  url: string;
  couple_id: string;
  slot: string;
}

export interface AddSourceResponse {
  success: boolean;
  message: string;
  source_id: string | null;
}

export interface JobStatus {
  job_id: string;
  status: "pending" | "running" | "done" | "error";
  result: Record<string, unknown> | null;
  error: string | null;
}

export interface CandidateRoleFact {
  role: string;
  fact_type: string;
  value: string;
}

export interface Candidate {
  source_id: string;
  url: string;
  event_type: string;
  event_date: string | null;
  event_place: string | null;
  role_facts: CandidateRoleFact[];
}
