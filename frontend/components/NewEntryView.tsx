"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useState } from "react";

import { errorMessage, isAbort, type EntryInput, type ImageOut } from "@/lib/api";
import { setFlash } from "@/lib/flash";

import { useApi } from "./ApiProvider";
import { EntryForm } from "./EntryForm";

export function NewEntryView() {
  const api = useApi();
  const router = useRouter();
  const sp = useSearchParams();
  const raw = sp.get("image");
  const imageId = raw && /^\d+$/.test(raw) ? Number(raw) : null;
  const [state, setState] = useState<{ id: number; image?: ImageOut; error?: string } | null>(null);

  useEffect(() => {
    if (imageId === null) return;
    const ctrl = new AbortController();
    api
      .image(imageId, ctrl.signal)
      .then((image) => setState({ id: imageId, image }))
      .catch((e: unknown) => {
        if (!isAbort(e)) setState({ id: imageId, error: errorMessage(e) });
      });
    return () => ctrl.abort();
  }, [api, imageId]);

  const ready = imageId === null || state?.id === imageId;
  const create = async (data: EntryInput) => {
    const entry = await api.createEntry(data);
    setFlash("Wpis zapisany w bibliotece.");
    router.push(`/biblioteka/${entry.id}`);
  };

  return (
    <>
      <div className="page-head">
        <div>
          <p className="kicker">Biblioteka badawcza · nowy wpis</p>
          <h1>Nowy wpis w bibliotece</h1>
          <p className="page-sub">Wpis jest Twoją notatką — oryginalne metadane NASA pozostają osobno i nie są zmieniane.</p>
        </div>
      </div>
      {!ready && <p className="loading-line" role="status">Ładowanie zdjęcia…</p>}
      {state?.error && (
        <div className="notice notice-error" role="alert">
          Nie udało się wczytać wskazanego zdjęcia: {state.error} Wybierz zdjęcie z listy poniżej.
        </div>
      )}
      {ready && (
        <EntryForm
          key={imageId ?? "none"}
          initialImage={state?.image ?? null}
          submitLabel="Zapisz wpis"
          onSubmit={create}
          onCancel={() => (window.history.length > 1 ? router.back() : router.push("/biblioteka"))}
        />
      )}
    </>
  );
}
