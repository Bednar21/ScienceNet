"use client";

// Krótki komunikat przenoszony między widokami SPA (np. „Wpis zapisany”).
// Zmienna modułu przetrwa nawigację klienta; przy pełnym przeładowaniu znika
// (to tylko informacja o wyniku operacji, dane są w SQLite).
let pending: string | null = null;

export function setFlash(message: string): void {
  pending = message;
}

export function peekFlash(): string | null {
  return pending;
}

export function clearFlash(): void {
  pending = null;
}
