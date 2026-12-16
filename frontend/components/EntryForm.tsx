"use client";

import { useEffect, useState, type FormEvent } from "react";

import { ApiError, errorMessage, isAbort, type Entry, type EntryInput, type ImageOut } from "@/lib/api";

import { useApi } from "./ApiProvider";
import { Icon } from "./Icons";
import { LazyImage } from "./LazyImage";

export const LIMITS = { title: 200, text: 5000, tag: 40, tags: 20 };

interface Props {
  initial?: Entry;
  initialImage?: ImageOut | null;
  submitLabel: string;
  onSubmit: (data: EntryInput) => Promise<void>;
  onCancel: () => void;
}

type Errors = Partial<Record<"title" | "description" | "note" | "tags" | "image_id" | "form", string>>;

export function parseTags(raw: string): string[] {
  const out: string[] = [];
  for (const part of raw.split(",")) {
    const t = part.split(/\s+/).filter(Boolean).join(" ").toLowerCase();
    if (t && !out.includes(t)) out.push(t);
  }
  return out;
}

function validate(title: string, description: string, note: string, tags: string[], image: ImageOut | null): Errors {
  const e: Errors = {};
  if (!title.trim()) e.title = "Tytuł jest wymagany.";
  else if (title.trim().length > LIMITS.title) e.title = `Tytuł może mieć najwyżej ${LIMITS.title} znaków.`;
  if (description.length > LIMITS.text) e.description = `Opis może mieć najwyżej ${LIMITS.text} znaków.`;
  if (note.length > LIMITS.text) e.note = `Notatka może mieć najwyżej ${LIMITS.text} znaków.`;
  if (tags.length > LIMITS.tags) e.tags = `Można dodać najwyżej ${LIMITS.tags} tagów.`;
  else if (tags.some((t) => t.length > LIMITS.tag)) e.tags = `Tag może mieć najwyżej ${LIMITS.tag} znaków.`;
  if (!image) e.image_id = "Wybierz zdjęcie z lokalnych wyników.";
  return e;
}

export function EntryForm({ initial, initialImage, submitLabel, onSubmit, onCancel }: Props) {
  const api = useApi();
  const [title, setTitle] = useState(initial?.title ?? initialImage?.title?.slice(0, LIMITS.title) ?? "");
  const [description, setDescription] = useState(initial?.description ?? "");
  const [note, setNote] = useState(initial?.note ?? "");
  const [tagsRaw, setTagsRaw] = useState((initial?.tags ?? []).join(", "));
  const [image, setImage] = useState<ImageOut | null>(initial?.image ?? initialImage ?? null);
  const [picking, setPicking] = useState(!initial && !initialImage);
  const [errors, setErrors] = useState<Errors>({});
  const [saving, setSaving] = useState(false);

  const submit = async (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const tags = parseTags(tagsRaw);
    const found = validate(title, description, note, tags, image);
    setErrors(found);
    if (Object.keys(found).length > 0 || !image) return;
    setSaving(true);
    try {
      await onSubmit({
        title: title.trim(),
        description: description.trim() || null,
        note: note.trim() || null,
        tags,
        image_id: image.id,
      });
    } catch (err) {
      const next: Errors = { form: errorMessage(err) };
      if (err instanceof ApiError) {
        for (const fe of err.errors) {
          const key = (fe.field ?? "").split(".")[0] as keyof Errors;
          if (key && ["title", "description", "note", "tags", "image_id"].includes(key)) next[key] = fe.message;
        }
      }
      setErrors(next);
      setSaving(false);
    }
  };

  const err = (k: keyof Errors) =>
    errors[k] ? (
      <span id={`err-${k}`} className="field-error">
        {errors[k]}
      </span>
    ) : null;
  const inv = (k: keyof Errors) => (errors[k] ? { "aria-invalid": true as const, "aria-describedby": `err-${k}` } : {});

  return (
    <form className="form" onSubmit={submit} noValidate aria-label={submitLabel}>
      {errors.form && (
        <div className="notice notice-error" role="alert">
          {errors.form}
        </div>
      )}
      <div className="form-grid">
        <div className="form-fields">
          <div className="field">
            <label htmlFor="title">Tytuł wpisu *</label>
            <input id="title" value={title} onChange={(e) => setTitle(e.target.value)} maxLength={LIMITS.title + 50}
              required {...inv("title")} />
            <span className="field-hint field-count">{title.trim().length}/{LIMITS.title}</span>
            {err("title")}
          </div>
          <div className="field">
            <label htmlFor="description">Opis</label>
            <textarea id="description" value={description} onChange={(e) => setDescription(e.target.value)} {...inv("description")} />
            <span className="field-hint field-count">{description.length}/{LIMITS.text}</span>
            {err("description")}
          </div>
          <div className="field">
            <label htmlFor="note">Notatka badawcza</label>
            <textarea id="note" value={note} onChange={(e) => setNote(e.target.value)} {...inv("note")} />
            <span className="field-hint field-count">{note.length}/{LIMITS.text}</span>
            {err("note")}
          </div>
          <div className="field">
            <label htmlFor="tags">Tagi</label>
            <input id="tags" value={tagsRaw} onChange={(e) => setTagsRaw(e.target.value)} placeholder="np. mars, geologia, referat" {...inv("tags")} />
            <span className="field-hint">Oddziel przecinkami. Wielkość liter jest ujednolicana.</span>
            {err("tags")}
          </div>
        </div>
        <div className="picked-image">
          <span className="field-label" id="image-label">Zdjęcie *</span>
          {image ? (
            <>
              <LazyImage src={api.url(image.thumb_url)} alt={image.title} lazy={false} testId="picked-image" />
              <span className="picked-caption">
                {image.title} <code>({image.nasa_id})</code>
              </span>
            </>
          ) : (
            <span className="picked-empty"><Icon name="image" size={22} />Nie wybrano zdjęcia.</span>
          )}
          {err("image_id")}
          <button type="button" className="btn btn-glass btn-small" onClick={() => setPicking((p) => !p)} aria-expanded={picking} aria-controls="picker">
            <Icon name="image" size={15} />
            {picking ? "Ukryj wybór zdjęcia" : image ? "Zmień zdjęcie" : "Wybierz zdjęcie"}
          </button>
        </div>
      </div>
      {picking && (
        <ImagePicker
          selectedId={image?.id ?? null}
          onPick={(img) => {
            setImage(img);
            setPicking(false);
            setErrors((e) => ({ ...e, image_id: undefined }));
            if (!title.trim()) setTitle(img.title.slice(0, LIMITS.title));
          }}
        />
      )}
      <div className="actions form-actions">
        <button type="submit" className="btn btn-primary" disabled={saving}>
          <Icon name="bookmark" size={16} />
          {saving ? "Zapisywanie…" : submitLabel}
        </button>
        <button type="button" className="btn" onClick={onCancel} disabled={saving}>
          Anuluj
        </button>
      </div>
    </form>
  );
}

function ImagePicker({ selectedId, onPick }: { selectedId: number | null; onPick: (img: ImageOut) => void }) {
  const api = useApi();
  const [q, setQ] = useState("");
  const [query, setQuery] = useState("");
  const [state, setState] = useState<{ query: string; items?: ImageOut[]; total?: number; error?: string } | null>(null);

  useEffect(() => {
    const ctrl = new AbortController();
    api
      .images(query, 60, 0, ctrl.signal)
      .then((r) => setState({ query, items: r.items, total: r.total }))
      .catch((e: unknown) => {
        if (!isAbort(e)) setState({ query, error: errorMessage(e) });
      });
    return () => ctrl.abort();
  }, [api, query]);

  const current = state?.query === query ? state : null;
  return (
    <section id="picker" className="picker" aria-label="Wybór zdjęcia z lokalnych wyników">
      <div className="toolbar toolbar-tight">
        <div className="field">
          <label htmlFor="picker-q">Szukaj wśród zdjęć zapisanych lokalnie</label>
          <input id="picker-q" value={q} onChange={(e) => setQ(e.target.value)}
            onKeyDown={(e) => { if (e.key === "Enter") { e.preventDefault(); setQuery(q); } }} placeholder="tytuł lub NASA ID" />
        </div>
        <button type="button" className="btn btn-glass" onClick={() => setQuery(q)}>
          <Icon name="filter" size={15} />
          Filtruj
        </button>
      </div>
      {!current && <p className="small loading-line" role="status">Ładowanie zdjęć…</p>}
      {current?.error && <p className="field-error" role="alert">{current.error}</p>}
      {current?.items && current.items.length === 0 && (
        <p className="small">Brak zdjęć w lokalnej bazie{query ? " dla tego filtra" : ""}. Najpierw wyszukaj coś w wyszukiwarce.</p>
      )}
      {current?.items && current.items.length > 0 && (
        <ul className="picker-grid">
          {current.items.map((img) => (
            <li key={img.id}>
              <button type="button" onClick={() => onPick(img)} aria-pressed={img.id === selectedId} aria-label={`Wybierz: ${img.title}`}>
                <LazyImage src={api.url(img.thumb_url)} alt="" allowRetry={false} />
                <span>{img.title}</span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
