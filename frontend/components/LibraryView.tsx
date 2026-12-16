"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useState, type FormEvent } from "react";

import { errorMessage, formatDateTime, isAbort, type EntryList, type TagCount } from "@/lib/api";
import { clearFlash, peekFlash } from "@/lib/flash";

import { useApi } from "./ApiProvider";
import { Icon } from "./Icons";
import { LazyImage } from "./LazyImage";

export function LibraryView() {
  const api = useApi();
  const router = useRouter();
  const sp = useSearchParams();
  const q = sp.get("q") ?? "";
  const tag = sp.get("tag") ?? "";
  const key = `${q}|${tag}`;

  const [qInput, setQInput] = useState(q);
  const [syncedKey, setSyncedKey] = useState(key);
  if (syncedKey !== key) {
    setSyncedKey(key);
    setQInput(q);
  }
  const [state, setState] = useState<{ key: string; list?: EntryList; tags?: TagCount[]; error?: string } | null>(null);
  const [flash] = useState(peekFlash);
  useEffect(() => clearFlash(), []);

  useEffect(() => {
    const ctrl = new AbortController();
    Promise.all([api.entries(q, tag, ctrl.signal), api.tags(ctrl.signal)])
      .then(([list, tags]) => setState({ key, list, tags }))
      .catch((e: unknown) => {
        if (!isAbort(e)) setState({ key, error: errorMessage(e) });
      });
    return () => ctrl.abort();
  }, [api, q, tag, key]);

  const href = (nq: string, ntag: string) => {
    const qs = new URLSearchParams();
    if (nq.trim()) qs.set("q", nq.trim());
    if (ntag) qs.set("tag", ntag);
    const s = qs.toString();
    return `/biblioteka${s ? `?${s}` : ""}`;
  };
  const onSearch = (e: FormEvent) => {
    e.preventDefault();
    router.push(href(qInput, tag));
  };

  const current = state?.key === key ? state : null;
  const filtered = Boolean(q || tag);

  return (
    <>
      <div className="page-head">
        <div>
          <p className="kicker">Biblioteka badawcza · SQLite</p>
          <h1>Moja biblioteka</h1>
          <p className="page-sub">
            Własne wpisy naukowe zapisane w lokalnej bazie SQLite. Usunięcie wpisu nie usuwa zdjęcia NASA.
          </p>
        </div>
        <Link href="/biblioteka/nowy" className="btn btn-primary">
          <Icon name="plus" size={17} />
          Nowy wpis
        </Link>
      </div>

      {flash && (
        <div className="notice notice-ok" role="status">
          {flash}
        </div>
      )}

      <form className="toolbar workspace-search" role="search" onSubmit={onSearch}>
        <div className="field">
          <label htmlFor="lib-q">Szukaj we wpisach</label>
          <div className="input-icon">
            <Icon name="search" size={17} />
            <input id="lib-q" type="search" value={qInput} onChange={(e) => setQInput(e.target.value)} placeholder="tytuł, opis lub notatka" />
          </div>
        </div>
        <button type="submit" className="btn btn-glass">Szukaj</button>
        {filtered && (
          <Link href="/biblioteka" className="btn btn-ghost">
            <Icon name="x" size={15} />
            Wyczyść filtry
          </Link>
        )}
      </form>

      {current?.tags && current.tags.length > 0 && (
        <div className="tag-filter" role="group" aria-label="Filtr tagów">
          <Icon name="tag" size={16} className="tag-filter-icon" />
          {current.tags.map((t) => (
            <Link
              key={t.name}
              href={href(q, tag === t.name ? "" : t.name)}
              className="pill"
              aria-pressed={tag === t.name}
              role="button"
            >
              #{t.name} <span className="pill-count">({t.count})</span>
            </Link>
          ))}
        </div>
      )}

      {!current && <p className="loading-line" role="status">Ładowanie biblioteki…</p>}
      {current?.error && (
        <div className="notice notice-error" role="alert">
          <p>{current.error}</p>
        </div>
      )}
      {current?.list && current.list.items.length === 0 && (
        <div className="notice notice-empty" role="status">
          {filtered ? (
            <>
              <h2>Brak wpisów pasujących do filtrów</h2>
              <p>Zmień frazę lub wybierz inny tag.</p>
            </>
          ) : (
            <>
              <h2>Twoja biblioteka jest pusta</h2>
              <p>Wyszukaj zdjęcie i kliknij „Zapisz w bibliotece” albo utwórz wpis z lokalnie zapisanych zdjęć.</p>
              <div className="actions" style={{ justifyContent: "center" }}>
                <Link href="/" className="btn btn-glass">
                  <Icon name="search" size={16} />
                  Przejdź do wyszukiwarki
                </Link>
                <Link href="/biblioteka/nowy" className="btn btn-primary">
                  <Icon name="plus" size={16} />
                  Utwórz wpis
                </Link>
              </div>
            </>
          )}
        </div>
      )}
      {current?.list && current.list.items.length > 0 && (
        <>
          <p className="list-count">Wpisów: <strong>{current.list.total}</strong></p>
          <ul className="entry-list" data-testid="entry-list">
            {current.list.items.map((e) => (
              <li key={e.id} className="entry-row" data-testid="entry-row">
                <div className="entry-media">
                  <LazyImage src={api.url(e.image.thumb_url)} alt={e.image.title} />
                </div>
                <div className="entry-body">
                  <h2>
                    <Link href={`/biblioteka/${e.id}`} className="entry-link">{e.title}</Link>
                  </h2>
                  {e.description && <p>{e.description}</p>}
                  {e.tags.length > 0 && (
                    <ul className="tag-list" aria-label="Tagi">
                      {e.tags.map((t) => (
                        <li key={t} className="tag">#{t}</li>
                      ))}
                    </ul>
                  )}
                  <span className="entry-date">Zmieniono: {formatDateTime(e.updated_at)}</span>
                </div>
              </li>
            ))}
          </ul>
        </>
      )}
    </>
  );
}
