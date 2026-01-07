// API client for backend communication

import type {
  CoupleListItem,
  CoupleDetail,
  AddSourceRequest,
  AddSourceResponse,
  JobStatus,
  Candidate,
} from "../types";

const API_BASE = "/api";

async function fetchJson<T>(url: string, options?: RequestInit): Promise<T> {
  const response = await fetch(url, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...options?.headers,
    },
  });

  if (!response.ok) {
    const error = await response.text();
    throw new Error(`API error: ${response.status} - ${error}`);
  }

  return response.json();
}

export async function getCouples(): Promise<CoupleListItem[]> {
  return fetchJson<CoupleListItem[]>(`${API_BASE}/couples`);
}

export async function getCouple(coupleId: string): Promise<CoupleDetail> {
  return fetchJson<CoupleDetail>(`${API_BASE}/couples/${coupleId}`);
}

export async function addSourceByUrl(
  request: AddSourceRequest
): Promise<AddSourceResponse> {
  return fetchJson<AddSourceResponse>(`${API_BASE}/sources/add-url`, {
    method: "POST",
    body: JSON.stringify(request),
  });
}

export async function startSearchJob(
  coupleId: string,
  slot: string
): Promise<JobStatus> {
  return fetchJson<JobStatus>(`${API_BASE}/jobs/search`, {
    method: "POST",
    body: JSON.stringify({ couple_id: coupleId, slot }),
  });
}

export async function getJobStatus(jobId: string): Promise<JobStatus> {
  return fetchJson<JobStatus>(`${API_BASE}/jobs/${jobId}`);
}

export async function getCandidates(
  coupleId: string,
  slot: string
): Promise<Candidate[]> {
  return fetchJson<Candidate[]>(
    `${API_BASE}/sources/candidates/${coupleId}/${slot}`
  );
}
