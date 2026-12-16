"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";

import { errorMessage, formatDateTime, formatNasaDate, isAbort, type Entry, type EntryInput } from "@/lib/api";
import { clearFlash, peekFlash, setFlash } from "@/lib/flash";

import { useApi } from "./ApiProvider";
import { EntryForm } from "./EntryForm";
import { Icon } from "./Icons";
import { LazyImage } from "./LazyImage";

export function EntryView({ id }: { id: number }) {
  const api = useApi();
  const router = useRouter();
  const [state, setState] = useState<{ id: number; entry?: Entry; error?: string; status?: number } | null>(null);
  const [editing, setEditing] = useState(false);
  const [message, setMessage] = useState<string | null>(peekFlash);
  const [deleteError, setDeleteError] = useState<string | null>(null);
  const [deleting, setDeleting] = useState(false);
  const dialogRef = useRef<HTMLDialogElement>(null);
  const headingRef = useRef<HTMLHeadingElement>(null);

  useEffect(() => clearFlash(), []);

  useEffect(() => {
    const ctrl = new AbortController();
    api
      .entry(id, ctrl.signal)
      .then((entry) => setState({ id, entry }))
      .catch((e: unknown) => {
        if (!isAbort(e)) setState({ id, error: errorMessage(e), status: (e as { status?: number }).status });
      });
    return () => ctrl.abort();
  }, [api, id]);

  const current = state?.id === id ? state : null;
  const entry = current?.entry;

  const save = async (data: EntryInput) => {
    const updated = await api.updateEntry(id, data);
    setState({ id, entry: updated });
    setEditing(false);
    setMessage("Zmiany zapisane w bazie.");
    requestAnimationFrame(() => headingRef.current?.focus());
  };

  const confirmDelete = async () => {
    if (!entry) return;
    setDeleting(true);
    setDeleteError(null);
    try {
      await api.deleteEntry(entry.id);
      dialogRef.current?.close();
      setFlash(`Usunięto wpis „${entry.title}”.`);
      router.push("/biblioteka");
    } catch (e) {
      setDeleteError(errorMessage(e));
      setDeleting(false);
    }
  };

  return (
    <>
      <div className="breadcrumbs">
        <Link href="/biblioteka" className="btn btn-ghost btn-small">
          ← Moja biblioteka
        </Link>
      </div>
      {!current && <p className="loading-line" role="status">Ładowanie wpisu…</p>}
      {current?.error && (
        <div className="notice notice-error" role="alert">
          <h1>{current.status === 404 ? "Nie znaleziono wpisu" : "Błąd"}</h1>
          <p>{current.error}</p>
          <Link href="/biblioteka" className="btn">Wróć do biblioteki</Link>
        </div>
      )}
      {message && !editing && (
        <div className="notice notice-ok" role="status">
          {message}
        </div>
      )}
      {entry && editing && (
        <>
          <div className="page-head">
            <div>
              <p className="kicker">Biblioteka badawcza · edycja</p>
              <h1>Edycja wpisu</h1>
            </div>
          </div>
          <EntryForm initial={entry} submitLabel="Zapisz zmiany" onSubmit={save} onCancel={() => setEditing(false)} />
        </>
      )}
      {entry && !editing && (
        <article className="detail" aria-labelledby="tytul-wpisu">
          <div className="detail-media">
            <LazyImage src={api.url(entry.image.preview_url)} alt={entry.image.title} lazy={false} fit="contain" testId="preview" />
          </div>
          <div className="detail-info">
            <p className="kicker">Wpis badawczy</p>
            <h1 id="tytul-wpisu" className="detail-title" ref={headingRef} tabIndex={-1}>
              {entry.title}
            </h1>
            {entry.tags.length > 0 && (
              <ul className="tag-list" aria-label="Tagi">
                {entry.tags.map((t) => (
                  <li key={t} className="tag">#{t}</li>
                ))}
              </ul>
            )}
            <dl className="meta-grid meta-grid-dates">
              <div><dt>Utworzono</dt><dd>{formatDateTime(entry.created_at)}</dd></div>
              <div><dt>Zmieniono</dt><dd>{formatDateTime(entry.updated_at)}</dd></div>
            </dl>
            {entry.description && (
              <>
                <h2 className="section-label">Opis</h2>
                <p className="description">{entry.description}</p>
              </>
            )}
            {entry.note && (
              <>
                <h2 className="section-label">Notatka badawcza</h2>
                <p className="description description-note">{entry.note}</p>
              </>
            )}
            <h2 className="section-label">Źródło (NASA)</h2>
            <dl className="meta-grid">
              <div className="meta-wide">
                <dt>Zdjęcie</dt>
                <dd><Link href={`/zdjecie/${entry.image.id}`}>{entry.image.title}</Link></dd>
              </div>
              <div><dt>NASA ID</dt><dd><code>{entry.image.nasa_id}</code></dd></div>
              {entry.image.date_created && (<div><dt>Data</dt><dd>{formatNasaDate(entry.image.date_created)}</dd></div>)}
              {entry.image.center && (<div><dt>Centrum</dt><dd>{entry.image.center}</dd></div>)}
              {entry.image.photographer && (<div><dt>Autor</dt><dd>{entry.image.photographer}</dd></div>)}
              <div>
                <dt>Oryginał</dt>
                <dd>
                  <a href={entry.image.nasa_url} target="_blank" rel="noopener noreferrer">images.nasa.gov ↗</a>
                </dd>
              </div>
            </dl>
            <div className="actions">
              <button type="button" className="btn btn-primary" onClick={() => { setMessage(null); setEditing(true); }}>
                <Icon name="pencil" size={16} />
                Edytuj
              </button>
              <button type="button" className="btn btn-danger-ghost" onClick={() => { setDeleteError(null); dialogRef.current?.showModal(); }}>
                <Icon name="trash" size={16} />
                Usuń
              </button>
            </div>
          </div>
        </article>
      )}
      <dialog ref={dialogRef} className="confirm" aria-labelledby="dlg-title" aria-describedby="dlg-desc">
        <div className="dialog-icon" aria-hidden="true"><Icon name="trash" size={22} /></div>
        <h2 id="dlg-title">Usunąć wpis?</h2>
        <p id="dlg-desc">
          Czy na pewno trwale usunąć wpis „{entry?.title}”? Zdjęcie NASA i zapisane wyniki wyszukiwania pozostaną w bazie.
        </p>
        {deleteError && <p className="field-error" role="alert">{deleteError}</p>}
        <div className="actions">
          <button type="button" className="btn btn-danger" onClick={confirmDelete} disabled={deleting}>
            <Icon name="trash" size={16} />
            {deleting ? "Usuwanie…" : "Usuń trwale"}
          </button>
          <button type="button" className="btn" onClick={() => dialogRef.current?.close()} autoFocus disabled={deleting}>
            Anuluj
          </button>
        </div>
      </dialog>
    </>
  );
}
