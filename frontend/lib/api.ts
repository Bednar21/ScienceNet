// Typowany klient API FastAPI. Typy odpowiadają schematom z backend/app/schemas.py.
// Frontend NIE implementuje logiki biznesowej — tylko wywołuje opisane endpointy.

export type Source = "nasa" | "database";

export interface ImageOut {
  id: number;
  nasa_id: string;
  title: string;
  description: string | null;
  date_created: string | null;
  center: string | null;
  keywords: string[];
  photographer: string | null;
  secondary_creator: string | null;
  location: string | null;
  nasa_url: string;
  thumb_url: string;
  preview_url: string;
  thumb_variant: string | null;
  preview_variant: string | null;
}

export interface SearchResponse {
  query: string;
  year_start: number | null;
  year_end: number | null;
  media_type: "image";
  items: ImageOut[];
  total_hits: number;
  page: number;
  page_size: number;
  total_pages: number;
  source: Source;
  cached_at: string;
}

export type TranslationLang = "pl";

export interface TranslationOut {
  image_id: number;
  source_lang: string;
  target_lang: TranslationLang;
  text: string;
  provider: string;
  source: "translator" | "database";
  translated_at: string;
}

export interface ImageList {
  items: ImageOut[];
  total: number;
}

export interface Entry {
  id: number;
  title: string;
  description: string | null;
  note: string | null;
  tags: string[];
  image: ImageOut;
  created_at: string;
  updated_at: string;
}

export interface EntryList {
  items: Entry[];
  total: number;
}

export interface TagCount {
  name: string;
  count: number;
}

export interface EntryInput {
  title: string;
  description: string | null;
  note: string | null;
  tags: string[];
  image_id: number;
}

export interface FieldError {
  field: string | null;
  message: string;
}

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly errors: FieldError[];

  constructor(status: number, message: string, code = "error", errors: FieldError[] = []) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.errors = errors;
  }
}

export interface SearchParams {
  q: string;
  yearStart?: number | null;
  yearEnd?: number | null;
  page?: number;
  pageSize?: number;
}

export class ApiClient {
  readonly base: string;

  constructor(base: string) {
    this.base = base.replace(/\/+$/, "");
  }

  /** Pełny adres zasobu backendu (np. miniatury) z adresu względnego z API. */
  url(path: string): string {
    return `${this.base}${path}`;
  }

  private async request<T>(path: string, init: RequestInit = {}): Promise<T> {
    let resp: Response;
    try {
      resp = await fetch(this.url(path), {
        ...init,
        // Wyłączamy pamięć HTTP przeglądarki i Next.js: każde żądanie trafia do FastAPI.
        cache: "no-store",
        headers: init.body ? { "Content-Type": "application/json", ...init.headers } : init.headers,
      });
    } catch (err) {
      if (err instanceof DOMException && err.name === "AbortError") throw err;
      throw new ApiError(
        0,
        "Brak połączenia z lokalnym API ScienceNet. Sprawdź, czy backend działa (START.cmd).",
        "network",
      );
    }
    if (resp.status === 204) return undefined as T;
    let body: unknown = null;
    try {
      body = await resp.json();
    } catch {
      body = null;
    }
    if (!resp.ok) {
      const b = (body ?? {}) as { detail?: unknown; code?: unknown; errors?: unknown };
      const detail = typeof b.detail === "string" ? b.detail : `Błąd HTTP ${resp.status}`;
      const errors = Array.isArray(b.errors) ? (b.errors as FieldError[]) : [];
      throw new ApiError(resp.status, detail, typeof b.code === "string" ? b.code : "error", errors);
    }
    return body as T;
  }

  search(p: SearchParams, signal?: AbortSignal): Promise<SearchResponse> {
    const qs = new URLSearchParams({ q: p.q, page: String(p.page ?? 1), page_size: String(p.pageSize ?? 24) });
    if (p.yearStart) qs.set("year_start", String(p.yearStart));
    if (p.yearEnd) qs.set("year_end", String(p.yearEnd));
    return this.request<SearchResponse>(`/api/search?${qs.toString()}`, { signal });
  }

  image(id: number, signal?: AbortSignal): Promise<ImageOut> {
    return this.request<ImageOut>(`/api/images/${id}`, { signal });
  }

  /** Maszynowe tłumaczenie opisu źródłowego NASA (backend pamięta je w SQLite). */
  translation(id: number, lang: TranslationLang, signal?: AbortSignal): Promise<TranslationOut> {
    return this.request<TranslationOut>(`/api/images/${id}/translation?lang=${lang}`, { signal });
  }

  images(q: string, limit = 24, offset = 0, signal?: AbortSignal): Promise<ImageList> {
    const qs = new URLSearchParams({ limit: String(limit), offset: String(offset) });
    if (q.trim()) qs.set("q", q.trim());
    return this.request<ImageList>(`/api/images?${qs.toString()}`, { signal });
  }

  entries(q: string, tag: string, signal?: AbortSignal): Promise<EntryList> {
    const qs = new URLSearchParams({ limit: "100" });
    if (q.trim()) qs.set("q", q.trim());
    if (tag) qs.set("tag", tag);
    return this.request<EntryList>(`/api/entries?${qs.toString()}`, { signal });
  }

  tags(signal?: AbortSignal): Promise<TagCount[]> {
    return this.request<TagCount[]>("/api/tags", { signal });
  }

  entry(id: number, signal?: AbortSignal): Promise<Entry> {
    return this.request<Entry>(`/api/entries/${id}`, { signal });
  }

  createEntry(data: EntryInput): Promise<Entry> {
    return this.request<Entry>("/api/entries", { method: "POST", body: JSON.stringify(data) });
  }

  updateEntry(id: number, data: Partial<EntryInput>): Promise<Entry> {
    return this.request<Entry>(`/api/entries/${id}`, { method: "PATCH", body: JSON.stringify(data) });
  }

  deleteEntry(id: number): Promise<void> {
    return this.request<void>(`/api/entries/${id}`, { method: "DELETE" });
  }
}

export function isAbort(err: unknown): boolean {
  return err instanceof DOMException && err.name === "AbortError";
}

export function errorMessage(err: unknown): string {
  if (err instanceof ApiError) return err.message;
  if (err instanceof Error) return err.message;
  return "Nieznany błąd";
}

const dateFmt = new Intl.DateTimeFormat("pl-PL", { dateStyle: "medium", timeStyle: "medium" });
const dayFmt = new Intl.DateTimeFormat("pl-PL", { dateStyle: "long", timeZone: "UTC" });

export function formatDateTime(iso: string): string {
  const d = new Date(iso);
  return Number.isNaN(d.getTime()) ? iso : dateFmt.format(d);
}

export function formatNasaDate(iso: string | null): string | null {
  if (!iso) return null;
  const d = new Date(iso);
  return Number.isNaN(d.getTime()) ? iso : dayFmt.format(d);
}
