"use client";

import { useEffect, useState } from "react";

import { errorMessage, isAbort, type TranslationOut } from "@/lib/api";

import { useApi } from "./ApiProvider";
import { Icon } from "./Icons";

type Lang = "en" | "pl";

// Ostatnio wybrany język opisu jest pamiętany w przeglądarce: kto przełączył na polski,
// dostaje polski opis także przy kolejnych zdjęciach (każdy opis tłumaczony najwyżej raz,
// potem z lokalnej bazy SQLite).
const PREF_KEY = "sciencenet.description-lang";

function readPref(): Lang {
  try {
    return window.localStorage.getItem(PREF_KEY) === "pl" ? "pl" : "en";
  } catch {
    return "en";
  }
}

function savePref(lang: Lang): void {
  try {
    window.localStorage.setItem(PREF_KEY, lang);
  } catch {
    // Brak dostępu do localStorage (tryb prywatny) — wybór działa do końca wizyty na stronie.
  }
}

/** Opis źródłowy NASA (angielski) z przyciskiem „Przetłumacz” przełączającym PL ⇄ EN. */
export function SourceDescription({ imageId, text }: { imageId: number; text: string }) {
  const api = useApi();
  // Komponent powstaje dopiero po pobraniu danych zdjęcia w przeglądarce (nigdy na serwerze),
  // więc odczyt localStorage przy inicjalizacji nie powoduje rozbieżności hydratacji.
  const [want, setWant] = useState<Lang>(readPref);
  const [result, setResult] = useState<TranslationOut | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loading = want === "pl" && !result && !error;

  useEffect(() => {
    if (want !== "pl" || result || error) return;
    const ctrl = new AbortController();
    api
      .translation(imageId, "pl", ctrl.signal)
      .then(setResult)
      .catch((err: unknown) => {
        if (isAbort(err)) return;
        setError(errorMessage(err));
        setWant("en"); // przy błędzie zostaje oryginał — nic nie znika z ekranu
      });
    return () => ctrl.abort();
  }, [api, imageId, want, result, error]);

  const showPl = want === "pl" && result !== null;

  function toggle(): void {
    const next: Lang = want === "pl" ? "en" : "pl";
    setError(null);
    setWant(next);
    savePref(next);
  }

  return (
    <section className="source-desc" aria-labelledby="opis-zrodlowy" data-testid="source-desc" data-lang={showPl ? "pl" : "en"}>
      <div className="source-desc-head">
        <h2 className="section-label" id="opis-zrodlowy">Opis źródłowy</h2>
        <span className="lang-badge" data-testid="desc-lang">
          {showPl ? "PL · tłumaczenie" : "EN · oryginał"}
        </span>
        <button
          type="button"
          className="btn btn-glass btn-small btn-translate"
          onClick={toggle}
          disabled={loading}
          aria-busy={loading}
          aria-label={loading ? "Tłumaczenie opisu na polski…" : showPl ? "Przetłumacz na angielski (oryginał)" : "Przetłumacz na polski"}
          data-testid="translate"
        >
          <Icon name="translate" size={16} />
          {loading ? "Tłumaczenie…" : "Przetłumacz"}
          <span className="btn-chip" aria-hidden="true">{showPl ? "PL → EN" : "EN → PL"}</span>
        </button>
      </div>
      {/* Opis (oryginał i tłumaczenie) renderowany wyłącznie jako tekst — bez interpretacji HTML. */}
      <p key={showPl ? "pl" : "en"} className="description description-swap" lang={showPl ? "pl" : "en"} data-testid="description">
        {showPl ? result.text : text}
      </p>
      <p className="small translate-note" aria-live="polite" data-testid="translate-note">
        {showPl
          ? `Tłumaczenie maszynowe (${result.provider})${result.source === "database" ? " — z lokalnej bazy" : ""}. Oryginał NASA jest po angielsku.`
          : ""}
      </p>
      {error && (
        <p className="field-error translate-error" role="alert" data-testid="translate-error">
          {error}
        </p>
      )}
    </section>
  );
}
