"use client";

// Zapamiętywanie pozycji przewijania listy wyników (per adres URL wyszukiwania),
// aby po powrocie ze szczegółów (Wstecz) wrócić w to samo miejsce galerii.
import { useEffect } from "react";

const PREFIX = "sciencenet.scroll:";

export function clearScroll(key: string): void {
  try {
    window.sessionStorage.removeItem(PREFIX + key);
  } catch {
    /* ignorujemy */
  }
}

export function restoreScroll(key: string): void {
  let y = 0;
  try {
    y = Number(window.sessionStorage.getItem(PREFIX + key) ?? 0);
  } catch {
    return;
  }
  if (!y) return;
  // Po wyrenderowaniu kart (zarezerwowane wymiary => wysokość strony jest już znana).
  requestAnimationFrame(() => requestAnimationFrame(() => window.scrollTo({ top: y })));
}

export function useScrollMemory(key: string): void {
  useEffect(() => {
    if (!key) return;
    let frame = 0;
    let frozen = false;
    const write = () => {
      try {
        window.sessionStorage.setItem(PREFIX + key, String(Math.round(window.scrollY)));
      } catch {
        /* ignorujemy */
      }
    };
    const save = () => {
      if (frozen) return;
      cancelAnimationFrame(frame);
      frame = requestAnimationFrame(write);
    };
    // Kliknięcie linku = opuszczamy listę. Zapisujemy pozycję od razu i zamrażamy zapis,
    // bo router przewija nową stronę na górę, zanim ten widok zostanie odmontowany.
    const onClick = (e: MouseEvent) => {
      if (frozen || !(e.target instanceof Element) || !e.target.closest("a[href]")) return;
      cancelAnimationFrame(frame);
      write();
      frozen = true;
    };
    window.addEventListener("scroll", save, { passive: true });
    document.addEventListener("click", onClick, true);
    return () => {
      cancelAnimationFrame(frame);
      window.removeEventListener("scroll", save);
      document.removeEventListener("click", onClick, true);
    };
  }, [key]);
}
