const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export interface SearchResult {
  id: string;
  doc_type: string;
  title: string;
  snippet: string;
  show_date: string | null;
  song_name: string | null;
  venue: string | null;
  year: number | null;
  era: string | null;
  is_jamchart: boolean;
  duration: number | null;
  tags: string[] | null;
  has_recording: boolean;
  rating: number | null;
}

export interface Citation {
  index: number;
  doc_type: string | null;
  show_date: string | null;
  song_name: string | null;
  venue: string | null;
  url: string | null;
}

/** Unified response — results + AI answer from a single call */
export interface UnifiedResponse {
  question: string;
  resolved_query: string;
  results: SearchResult[];
  answer: string | null; // null if LLM unavailable
  citations: Citation[];
  metadata: Record<string, unknown>;
}

/**
 * Single unified API call that returns both search results AND AI answer.
 * Citations are guaranteed to reference the returned results.
 * If the LLM is unavailable, results still come back with answer=null.
 *
 * Pass `model` to override the server default (must be one the server allows).
 */
export async function askAndSearch(
  question: string,
  model?: string,
): Promise<UnifiedResponse> {
  const body: Record<string, unknown> = { question };
  if (model) body.model = model;
  const res = await fetch(`${API_URL}/api/ask`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!res.ok) throw new Error(`Search failed: ${res.status}`);
  return res.json();
}

export interface SimilarResponse {
  query: string;
  resolved_query: string;
  results: SearchResult[];
  total: number;
}

export async function findSimilar(documentId: string): Promise<SimilarResponse> {
  const res = await fetch(`${API_URL}/api/search/similar`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ document_id: documentId }),
  });
  if (!res.ok) throw new Error(`Similar search failed: ${res.status}`);
  return res.json();
}

export async function getShow(date: string): Promise<Record<string, unknown>> {
  const res = await fetch(`${API_URL}/api/shows/${date}`);
  if (!res.ok) throw new Error(`Show fetch failed: ${res.status}`);
  return res.json();
}
