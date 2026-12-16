"use client";

// Ostatnio oglądana lista wyników — do przycisku „Wróć” w szczegółach,
// oraz licznik nawigacji wewnątrz SPA (czy jest dokąd wrócić w historii aplikacji).
const KEY = "sciencenet.lastSearch";
let inAppNavigations = 0;

export function markNavigation(): void {
  inAppNavigations += 1;
}

export function canGoBackInApp(): boolean {
  return inAppNavigations > 1;
}

export function rememberSearch(href: string): void {
  try {
    window.sessionStorage.setItem(KEY, href);
  } catch {
    /* ignorujemy */
  }
}

export function lastSearch(): string | null {
  try {
    return window.sessionStorage.getItem(KEY);
  } catch {
    return null;
  }
}
