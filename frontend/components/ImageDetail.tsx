"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { errorMessage, formatNasaDate, isAbort, type ImageOut } from "@/lib/api";

import { useApi } from "./ApiProvider";
import { BackButton } from "./BackButton";
import { Icon } from "./Icons";
import { LazyImage } from "./LazyImage";

type State = { id: number; image?: ImageOut; error?: string; status?: number };

export function ImageDetail({ id }: { id: number }) {
  const api = useApi();
  const [state, setState] = useState<State | null>(null);

  useEffect(() => {
    const ctrl = new AbortController();
    api
      .image(id, ctrl.signal)
      .then((image) => setState({ id, image }))
      .catch((err: unknown) => {
        if (!isAbort(err)) setState({ id, error: errorMessage(err), status: (err as { status?: number }).status });
      });
    return () => ctrl.abort();
  }, [api, id]);

  const current = state?.id === id ? state : null;
  const img = current?.image;

  return (
    <>
      <div className="breadcrumbs">
        <BackButton fallback="/" label="Wróć" />
      </div>
      {!current && <p className="loading-line" role="status">Ładowanie szczegółów zdjęcia…</p>}
      {current?.error && (
        <div className="notice notice-error" role="alert">
          <h1>{current.status === 404 ? "Nie znaleziono zdjęcia" : "Błąd"}</h1>
          <p>{current.error}</p>
          <Link href="/" className="btn">Przejdź do wyszukiwarki</Link>
        </div>
      )}
      {img && (
        <article className="detail" aria-labelledby="tytul-zdjecia">
          <div className="detail-media">
            {/* Większy wariant pobierany dopiero tutaj, w szczegółach. */}
            <LazyImage
              src={api.url(img.preview_url)}
              alt={img.title}
              lazy={false}
              aspectRatio="4 / 3"
              fit="contain"
              testId="preview"
            />
            <p className="detail-media-caption">
              <span>Wariant podglądu: {img.preview_variant ?? "brak"}</span>
              <span>miniatura: {img.thumb_variant ?? "brak"}</span>
            </p>
          </div>
          <div className="detail-info">
            <p className="kicker kicker-id">
              <span>NASA ID</span> <code>{img.nasa_id}</code>
            </p>
            <h1 id="tytul-zdjecia" className="detail-title">{img.title}</h1>
            <dl className="meta-grid">
              {img.date_created && (<div><dt>Data</dt><dd>{formatNasaDate(img.date_created)}</dd></div>)}
              {img.center && (<div><dt>Centrum</dt><dd>{img.center}</dd></div>)}
              {img.photographer && (<div><dt>Autor</dt><dd>{img.photographer}</dd></div>)}
              {img.secondary_creator && (<div><dt>Współtwórca</dt><dd>{img.secondary_creator}</dd></div>)}
              {img.location && (<div><dt>Miejsce</dt><dd>{img.location}</dd></div>)}
            </dl>
            {img.keywords.length > 0 && (
              <>
                <h2 className="section-label">Słowa kluczowe</h2>
                <ul className="tag-list" aria-label="Słowa kluczowe">
                  {img.keywords.map((k) => (
                    <li key={k} className="keyword">{k}</li>
                  ))}
                </ul>
              </>
            )}
            {img.description && (
              <>
                <h2 className="section-label">Opis źródłowy</h2>
                {/* Opis z NASA renderowany wyłącznie jako tekst (bez interpretacji HTML). */}
                <p className="description" lang="en">{img.description}</p>
              </>
            )}
            <div className="actions">
              <Link href={`/biblioteka/nowy?image=${img.id}`} className="btn btn-primary">
                <Icon name="bookmark" size={17} />
                Zapisz w bibliotece
              </Link>
              <a href={img.nasa_url} className="btn btn-glass" target="_blank" rel="noopener noreferrer">
                Zobacz w NASA Image Library
                <Icon name="external" size={16} />
              </a>
            </div>
            <p className="small detail-note">
              Metadane pochodzą z lokalnej bazy SQLite (zapisane przy wyszukiwaniu). Podpis autora i opis są
              oryginalnymi danymi NASA.
            </p>
          </div>
        </article>
      )}
    </>
  );
}
