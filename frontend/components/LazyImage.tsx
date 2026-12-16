"use client";

import { useEffect, useRef, useState } from "react";

import { thumbQueue, type Ticket } from "@/lib/imageQueue";

import { Icon } from "./Icons";

type Phase = "idle" | "queued" | "loading" | "loaded" | "error";

interface Props {
  src: string;
  alt: string;
  /** true: miniatura w galerii (IntersectionObserver + kolejka). false: ładuj od razu (podgląd). */
  lazy?: boolean;
  aspectRatio?: string;
  className?: string;
  testId?: string;
  fit?: "cover" | "contain";
  /** false, gdy obraz leży wewnątrz innego przycisku (brak zagnieżdżonego przycisku „Ponów”). */
  allowRetry?: boolean;
}

/**
 * Obraz z trzema niezależnymi mechanizmami:
 *  1. IntersectionObserver — src ustawiany dopiero, gdy karta zbliża się do ekranu,
 *  2. kolejka thumbQueue — limit jednocześnie pobieranych miniatur,
 *  3. loading="lazy" + decoding="async" — dodatkowe wsparcie przeglądarki.
 * Każda karta pojawia się sama, gdy jej obraz jest gotowy (nie czeka na inne).
 */
export function LazyImage({ src, alt, lazy = true, aspectRatio = "4 / 3", className, testId, fit = "cover", allowRetry = true }: Props) {
  const wrapRef = useRef<HTMLDivElement>(null);
  const imgRef = useRef<HTMLImageElement>(null);
  const ticketRef = useRef<Ticket | null>(null);
  const [phase, setPhase] = useState<Phase>(lazy ? "idle" : "loading");
  const [attempt, setAttempt] = useState(0);

  // Obserwacja widoczności i prośba o miejsce w kolejce (tylko dla galerii).
  useEffect(() => {
    if (!lazy) return;
    const el = wrapRef.current;
    if (!el) return;
    let cancelled = false;
    let ticket: Ticket | null = null;
    const observer = new IntersectionObserver(
      (entries) => {
        if (!entries.some((e) => e.isIntersecting) || ticket) return;
        observer.disconnect();
        ticket = thumbQueue.request();
        ticketRef.current = ticket;
        setPhase("queued");
        ticket.granted.then(() => {
          if (!cancelled) setPhase("loading");
        });
      },
      { rootMargin: "200px 0px" },
    );
    observer.observe(el);
    return () => {
      cancelled = true;
      observer.disconnect();
      // Anulowanie: zwalniamy miejsce w kolejce (także gdy karta jeszcze czekała).
      ticket?.release();
    };
  }, [lazy, attempt]);

  const showImg = phase === "loading" || phase === "loaded";

  // Odmontowanie karty w trakcie pobierania (np. zmiana frazy) przerywa żądanie obrazka.
  useEffect(() => {
    if (!showImg) return;
    const img = imgRef.current;
    return () => {
      if (img && !img.complete) img.src = "";
    };
  }, [showImg, attempt]);

  const finish = (next: Phase) => {
    ticketRef.current?.release();
    ticketRef.current = null;
    setPhase(next);
  };

  const retry = () => {
    ticketRef.current?.release();
    ticketRef.current = null;
    setPhase(lazy ? "idle" : "loading");
    setAttempt((a) => a + 1);
  };

  const currentSrc = attempt > 0 ? `${src}${src.includes("?") ? "&" : "?"}retry=${attempt}` : src;

  return (
    <div
      ref={wrapRef}
      className={`lazy-image ${className ?? ""}`}
      style={{ aspectRatio }}
      data-phase={phase}
      data-testid={testId}
      aria-busy={phase === "loading" || phase === "queued"}
    >
      {phase !== "loaded" && phase !== "error" && <div className="skeleton" aria-hidden="true" />}
      {showImg && (
        // Zwykły <img> zamiast next/image: brak optymalizatora = brak podwójnego pobierania.
        // eslint-disable-next-line @next/next/no-img-element
        <img
          ref={imgRef}
          key={attempt}
          src={currentSrc}
          alt={alt}
          loading={lazy ? "lazy" : "eager"}
          decoding="async"
          style={{ objectFit: fit }}
          className={phase === "loaded" ? "is-loaded" : ""}
          onLoad={() => finish("loaded")}
          onError={() => finish("error")}
        />
      )}
      {phase === "error" && (
        <div className="image-error" role="group" aria-label="Błąd obrazu">
          <Icon name="image" size={22} className="image-error-icon" />
          <span>Obraz niedostępny</span>
          {allowRetry && (
            <button type="button" className="btn btn-glass btn-small" onClick={retry} aria-label={`Ponów wczytanie obrazu: ${alt}`}>
              <Icon name="refresh" size={14} />
              Ponów
            </button>
          )}
        </div>
      )}
    </div>
  );
}
