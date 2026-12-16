// Kolejka ograniczająca liczbę JEDNOCZEŚNIE pobieranych miniatur (domyślnie 4).
// Karta prosi o miejsce dopiero, gdy zbliża się do ekranu (IntersectionObserver).
// Miejsce jest zwalniane po załadowaniu, po błędzie i przy anulowaniu (odmontowanie karty).

export const DEFAULT_LIMIT = 4;
export const LIMIT_OPTIONS = [1, 2, 4, 8] as const;
const STORAGE_KEY = "sciencenet.thumbLimit";

export interface Ticket {
  /** Rozwiązuje się, gdy karta może ustawić src obrazka. */
  readonly granted: Promise<void>;
  /** Zwolnienie miejsca (load / error / anulowanie). Bezpieczne do wielokrotnego wywołania. */
  release(): void;
}

type Waiter = { grant: () => void; done: boolean; active: boolean };

class ImageQueue {
  private limit = DEFAULT_LIMIT;
  private active = 0;
  private waiting: Waiter[] = [];
  private listeners = new Set<() => void>();

  getLimit(): number {
    return this.limit;
  }

  stats(): { active: number; waiting: number; limit: number } {
    return { active: this.active, waiting: this.waiting.length, limit: this.limit };
  }

  setLimit(limit: number): void {
    this.limit = Math.max(1, Math.floor(limit));
    try {
      window.localStorage.setItem(STORAGE_KEY, String(this.limit));
    } catch {
      /* tryb prywatny — ustawienie tylko na czas sesji */
    }
    this.pump();
  }

  loadSavedLimit(): void {
    try {
      const fromUrl = new URLSearchParams(window.location.search).get("limit");
      const saved = fromUrl ?? window.localStorage.getItem(STORAGE_KEY);
      const n = saved ? Number(saved) : NaN;
      if (Number.isFinite(n) && n >= 1 && n <= 16) this.limit = Math.floor(n);
    } catch {
      /* brak dostępu do localStorage */
    }
  }

  subscribe(fn: () => void): () => void {
    this.listeners.add(fn);
    return () => this.listeners.delete(fn);
  }

  request(): Ticket {
    let grant!: () => void;
    const granted = new Promise<void>((resolve) => {
      grant = resolve;
    });
    const w: Waiter = { grant, done: false, active: false };
    this.waiting.push(w);
    this.pump();
    return {
      granted,
      release: () => {
        if (w.done) return;
        w.done = true;
        if (w.active) {
          this.active -= 1;
        } else {
          this.waiting = this.waiting.filter((x) => x !== w);
        }
        this.pump();
      },
    };
  }

  private pump(): void {
    while (this.active < this.limit && this.waiting.length > 0) {
      const w = this.waiting.shift()!;
      if (w.done) continue;
      w.active = true;
      this.active += 1;
      w.grant();
    }
    if (typeof window !== "undefined") {
      // Udostępnione do obserwacji w testach E2E i w konsoli podczas demonstracji.
      (window as unknown as { __thumbQueue?: unknown }).__thumbQueue = this.stats();
    }
    // Subskrybenci (selektor limitu, pasek telemetrii) widzą rzeczywisty stan kolejki.
    this.listeners.forEach((l) => l());
  }
}

export const thumbQueue = new ImageQueue();
// Limit zapisany przez użytkownika (lub ?limit=1 w adresie) wczytujemy przy starcie modułu,
// zanim pierwsza karta poprosi o miejsce w kolejce.
if (typeof window !== "undefined") thumbQueue.loadSavedLimit();
