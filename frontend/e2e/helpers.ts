import type { Page, Request } from "@playwright/test";

export const IMAGE_RE = /\/api\/images\/(\d+)\/content\?variant=(thumb|preview)/;

export interface ImageTraffic {
  started: { id: number; variant: string; at: number }[];
  finished: { id: number; at: number; failed: boolean; error?: string }[];
  maxInFlight: number;
  inFlight: () => number;
  requestedIds: () => Set<number>;
}

/** Obserwacja ruchu sieciowego do endpointu obrazów (tak jak karta Network w DevTools). */
export function trackImages(page: Page, variant: "thumb" | "preview" = "thumb"): ImageTraffic {
  const live = new Set<Request>();
  const t: ImageTraffic = {
    started: [],
    finished: [],
    maxInFlight: 0,
    inFlight: () => live.size,
    requestedIds: () => new Set(t.started.map((s) => s.id)),
  };
  const match = (r: Request) => {
    const m = IMAGE_RE.exec(r.url());
    return m && m[2] === variant ? Number(m[1]) : null;
  };
  page.on("request", (r) => {
    const id = match(r);
    if (id === null) return;
    live.add(r);
    t.started.push({ id, variant, at: Date.now() });
    t.maxInFlight = Math.max(t.maxInFlight, live.size);
  });
  const done = (r: Request, failed: boolean) => {
    const id = match(r);
    if (id === null || !live.has(r)) return;
    live.delete(r);
    t.finished.push({ id, at: Date.now(), failed, error: r.failure()?.errorText });
  };
  page.on("requestfinished", (r) => done(r, false));
  page.on("requestfailed", (r) => done(r, true));
  return t;
}

/** Liczy nawigacje typu „document” — w SPA po pierwszym wejściu powinno ich być 0. */
export function trackDocuments(page: Page): string[] {
  const docs: string[] = [];
  page.on("request", (r) => {
    if (r.resourceType() === "document" && r.frame() === page.mainFrame()) docs.push(r.url());
  });
  return docs;
}

export function trackConsoleErrors(page: Page): string[] {
  const errors: string[] = [];
  page.on("console", (m) => {
    if (m.type() === "error") errors.push(m.text());
  });
  page.on("pageerror", (e) => errors.push(`pageerror: ${e.message}`));
  return errors;
}

export async function cardIds(page: Page): Promise<number[]> {
  return page.locator('[data-testid="card"]').evaluateAll((els) => els.map((e) => Number(e.getAttribute("data-image-id"))));
}
