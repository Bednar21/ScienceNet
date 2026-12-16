"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useState, useSyncExternalStore, type FormEvent } from "react";

import { errorMessage, formatDateTime, isAbort, type SearchResponse } from "@/lib/api";
import { DEFAULT_LIMIT, LIMIT_OPTIONS, thumbQueue } from "@/lib/imageQueue";
import { clearScroll, restoreScroll, useScrollMemory } from "@/lib/scrollMemory";

import { useApi } from "./ApiProvider";
import { ImageCard } from "./ImageCard";

const EXAMPLES = ["Mars", "Apollo 11", "Hubble", "Jupiter"];
const PAGE_SIZE = 24;
const MIN_YEAR = 1920;
const MAX_YEAR = new Date().getFullYear() + 1;

interface UrlState {
  q: string;
  ys: number | null;
  ye: number | null;
  page: number;
}

function readUrl(sp: URLSearchParams): UrlState {
  const num = (v: string | null) => {
    if (!v || !/^\d{1,4}$/.test(v)) return null;
    return Number(v);
  };
  const page = num(sp.get("page"));
  return { q: (sp.get("q") ?? "").trim(), ys: num(sp.get("ys")), ye: num(sp.get("ye")), page: page && page >= 1 ? page : 1 };
}

export function buildSearchHref(s: UrlState): string {
  const qs = new URLSearchParams();
  qs.set("q", s.q);
  if (s.ys) qs.set("ys", String(s.ys));
  if (s.ye) qs.set("ye", String(s.ye));
  if (s.page > 1) qs.set("page", String(s.page));
  return `/?${qs.toString()}`;
}

type Result =
  | { key: string; data: SearchResponse; ms: number; error?: undefined }
  | { key: string; error: string; data?: undefined };

function validateYears(ys: string, ye: string): string | null {
  const parse = (v: string) => (v.trim() === "" ? null : Number(v));
  const a = parse(ys);
  const b = parse(ye);
  for (const y of [a, b]) {
    if (y !== null && (!Number.isInteger(y) || y < MIN_YEAR || y > MAX_YEAR)) {
      return `Rok musi być liczbą z zakresu ${MIN_YEAR}–${MAX_YEAR}.`;
    }
  }
  if (a !== null && b !== null && a > b) return "Rok „od” nie może być późniejszy niż rok „do”.";
  return null;
}

function useQueueLimit(): number {
  return useSyncExternalStore(
    (cb) => thumbQueue.subscribe(cb),
    () => thumbQueue.getLimit(),
    () => DEFAULT_LIMIT,
  );
}

export function SearchView() {
  const api = useApi();
  const router = useRouter();
  const searchParams = useSearchParams();
  const url = readUrl(new URLSearchParams(searchParams.toString()));
  const urlKey = url.q ? buildSearchHref(url) : "";

  // Pola formularza odzwierciedlają URL przy nawigacji zewnętrznej (Wstecz/Dalej, link).
  // Adresy wysłane przez sam formularz (pending) nie nadpisują tego, co użytkownik już wpisał dalej.
  const [syncedKey, setSyncedKey] = useState(urlKey);
  const [pending, setPending] = useState<string[]>([]);
  const [qInput, setQInput] = useState(url.q);
  const [ysInput, setYsInput] = useState(url.ys ? String(url.ys) : "");
  const [yeInput, setYeInput] = useState(url.ye ? String(url.ye) : "");
  if (syncedKey !== urlKey) {
    setSyncedKey(urlKey);
    const idx = pending.indexOf(urlKey);
    if (idx >= 0) {
      setPending(pending.slice(idx + 1));
    } else {
      setPending([]);
      setQInput(url.q);
      setYsInput(url.ys ? String(url.ys) : "");
      setYeInput(url.ye ? String(url.ye) : "");
    }
  }
  const [formError, setFormError] = useState<string | null>(null);
  const [nonce, setNonce] = useState(0);
  const [result, setResult] = useState<Result | null>(null);
  const limit = useQueueLimit();

  const requestKey = urlKey ? `${urlKey}#${nonce}` : "";

  // Każde zatwierdzenie (także tej samej frazy) = nowe żądanie do FastAPI.
  useEffect(() => {
    if (!urlKey) return;
    const controller = new AbortController();
    const started = performance.now();
    api
      .search({ q: url.q, yearStart: url.ys, yearEnd: url.ye, page: url.page, pageSize: PAGE_SIZE }, controller.signal)
      .then((data) => setResult({ key: requestKey, data, ms: Math.round(performance.now() - started) }))
      .catch((err: unknown) => {
        if (!isAbort(err)) setResult({ key: requestKey, error: errorMessage(err) });
      });
    // Zmiana frazy/strony przerywa poprzednie żądanie — stare wyniki nie nadpiszą nowych.
    return () => controller.abort();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [requestKey]);

  const current = result && result.key === requestKey ? result : null;
  const loading = Boolean(urlKey) && current === null;
  useScrollMemory(current?.data ? urlKey : "");
  useEffect(() => {
    if (current?.data) restoreScroll(urlKey);
  }, [current, urlKey]);

  const go = (next: UrlState) => {
    const href = buildSearchHref(next);
    clearScroll(href);
    if (href === urlKey) {
      setNonce((n) => n + 1);
    } else {
      setPending((p) => [...p, href]);
      router.push(href, { scroll: false });
    }
    window.scrollTo({ top: 0 });
  };

  const onSubmit = (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const q = qInput.trim();
    if (!q) {
      setFormError("Wpisz frazę wyszukiwania, np. „Mars”.");
      return;
    }
    const yearError = validateYears(ysInput, yeInput);
    if (yearError) {
      setFormError(yearError);
      return;
    }
    setFormError(null);
    go({ q, ys: ysInput ? Number(ysInput) : null, ye: yeInput ? Number(yeInput) : null, page: 1 });
  };

  const onExample = (q: string) => {
    setQInput(q);
    setFormError(null);
    go({ q, ys: url.ys, ye: url.ye, page: 1 });
  };

  const data = current?.data;
  const pageHref = (page: number) => buildSearchHref({ ...url, page });

  return (
    <>
      <section className={urlKey ? "hero hero-compact" : "hero"} aria-labelledby="naglowek">
        <h1 id="naglowek">Przeszukuj archiwum zdjęć NASA</h1>
        {!urlKey && (
          <p className="lead">
            Wyszukaj zdjęcia z NASA Image and Video Library, obejrzyj szczegóły i zapisuj własne notatki badawcze
            w lokalnej bibliotece. Raz pobrane strony wyników są odtwarzane z lokalnej bazy SQLite.
          </p>
        )}
      </section>

      <form className="search-panel" role="search" onSubmit={onSubmit} noValidate aria-describedby="wskazowka">
        <div className="search-row">
          <div className="field">
            <label htmlFor="q">Fraza wyszukiwania</label>
            <input
              id="q"
              name="q"
              className="search-input"
              type="search"
              value={qInput}
              onChange={(e) => setQInput(e.target.value)}
              placeholder="np. Mars, Apollo 11, nebula"
              maxLength={200}
              autoComplete="off"
              aria-invalid={formError ? true : undefined}
              aria-describedby={formError ? "blad-formularza" : undefined}
            />
          </div>
          <button type="submit" className="btn btn-primary">
            Szukaj
          </button>
        </div>
        <div className="filters">
          <div className="field">
            <label htmlFor="ys">Rok od</label>
            <input id="ys" inputMode="numeric" type="number" min={MIN_YEAR} max={MAX_YEAR} value={ysInput}
              onChange={(e) => setYsInput(e.target.value)} placeholder="np. 1969" />
          </div>
          <div className="field">
            <label htmlFor="ye">Rok do</label>
            <input id="ye" inputMode="numeric" type="number" min={MIN_YEAR} max={MAX_YEAR} value={yeInput}
              onChange={(e) => setYeInput(e.target.value)} placeholder="np. 2024" />
          </div>
          {(ysInput || yeInput) && (
            <button type="button" className="btn btn-ghost btn-small" onClick={() => { setYsInput(""); setYeInput(""); }}>
              Wyczyść lata
            </button>
          )}
        </div>
        {formError && (
          <p id="blad-formularza" className="field-error" role="alert">
            {formError}
          </p>
        )}
        <div className="examples">
          <span className="examples-label" id="przyklady">Przykłady:</span>
          {EXAMPLES.map((ex) => (
            <button key={ex} type="button" className="btn btn-chip" onClick={() => onExample(ex)} aria-describedby="przyklady">
              {ex}
            </button>
          ))}
        </div>
        <p className="hint" id="wskazowka">
          Wskazówka: opisy w archiwum NASA są po angielsku, więc angielskie frazy dają najlepsze wyniki
          (np. „moon landing” zamiast „lądowanie na Księżycu”).
        </p>
      </form>

      <div aria-live="polite" className="visually-hidden">
        {loading ? "Wyszukiwanie…" : data ? `Znaleziono ${data.total_hits} wyników. ${data.source === "nasa" ? "Źródło: NASA API" : "Źródło: lokalna baza"}.` : ""}
      </div>

      {urlKey && (
        <section aria-labelledby="wyniki-naglowek" aria-busy={loading}>
          <h2 id="wyniki-naglowek" className="visually-hidden">
            Wyniki wyszukiwania
          </h2>
          {data && (
            <div className="result-bar" data-testid="result-bar">
              <div>
                <span className={`source-badge source-${data.source}`} data-testid="source" data-source={data.source}>
                  {data.source === "nasa" ? "Źródło wyników — NASA API" : "Źródło wyników — lokalna baza"}
                </span>
              </div>
              <div className="result-meta">
                Pobrano z NASA: <time dateTime={data.cached_at}>{formatDateTime(data.cached_at)}</time>
                {" · "}trafień: {data.total_hits.toLocaleString("pl-PL")}
                {" · "}odpowiedź API: {current?.data ? current.ms : 0} ms
              </div>
              <div className="queue-setting">
                <label htmlFor="limit">Równoległe miniatury:</label>
                <select id="limit" value={limit} onChange={(e) => thumbQueue.setLimit(Number(e.target.value))}>
                  {LIMIT_OPTIONS.map((n) => (
                    <option key={n} value={n}>
                      {n}
                      {n === 4 ? " (domyślnie)" : n === 1 ? " (pokaz: po jednym)" : ""}
                    </option>
                  ))}
                </select>
              </div>
            </div>
          )}

          {loading && (
            <ul className="gallery" aria-hidden="true" style={{ marginTop: 22 }}>
              {Array.from({ length: 8 }, (_, i) => (
                <li key={i} className="card">
                  <div className="lazy-image" style={{ aspectRatio: "4 / 3" }}>
                    <div className="skeleton" />
                  </div>
                  <div className="card-body">
                    <p className="card-title">&nbsp;</p>
                  </div>
                </li>
              ))}
            </ul>
          )}

          {current?.error && (
            <div className="notice notice-error" role="alert">
              <h2>Nie udało się wyszukać</h2>
              <p>{current.error}</p>
              <button type="button" className="btn" onClick={() => setNonce((n) => n + 1)}>
                Spróbuj ponownie
              </button>
            </div>
          )}

          {data && data.items.length === 0 && (
            <div className="notice notice-empty" role="status">
              <h2>Brak wyników dla „{data.query}”</h2>
              <p>Spróbuj innej, najlepiej angielskiej frazy albo poszerz zakres lat.</p>
            </div>
          )}

          {data && data.items.length > 0 && (
            <>
              <ul className="gallery" data-testid="gallery">
                {data.items.map((img) => (
                  <li key={img.id}>
                    <ImageCard image={img} />
                  </li>
                ))}
              </ul>
              {data.total_pages > 1 && (
                <nav className="pagination" aria-label="Strony wyników">
                  <Link
                    className="btn"
                    href={pageHref(url.page - 1)}
                    scroll={false}
                    aria-disabled={url.page <= 1}
                    tabIndex={url.page <= 1 ? -1 : undefined}
                    onClick={() => { clearScroll(pageHref(url.page - 1)); window.scrollTo({ top: 0 }); }}
                  >
                    ← Poprzednia
                  </Link>
                  <span className="page-info" aria-current="page">
                    Strona {data.page} z {data.total_pages.toLocaleString("pl-PL")}
                  </span>
                  <Link
                    className="btn"
                    href={pageHref(url.page + 1)}
                    scroll={false}
                    aria-disabled={url.page >= data.total_pages}
                    tabIndex={url.page >= data.total_pages ? -1 : undefined}
                    onClick={() => { clearScroll(pageHref(url.page + 1)); window.scrollTo({ top: 0 }); }}
                    data-testid="next-page"
                  >
                    Następna →
                  </Link>
                </nav>
              )}
            </>
          )}
        </section>
      )}
    </>
  );
}
