// T06: lazy loading, kolejka miniatur (limit 4 i 1), niezależność kart, błąd + ponowienie, szybka zmiana frazy.
import { expect, test } from "@playwright/test";

import { cardIds, trackImages } from "./helpers";

test("odległa karta nie pobiera zdjęcia przed zbliżeniem do ekranu", async ({ page }) => {
  const traffic = trackImages(page);
  await page.goto("/?q=mars");
  await expect(page.getByTestId("card")).toHaveCount(24);
  await expect(page.locator('[data-testid="thumb"][data-phase="loaded"]').first()).toBeVisible();
  await page.waitForTimeout(1500); // czas na ewentualne (błędne) pobrania w tle

  const ids = await cardIds(page);
  const last = ids[ids.length - 1]!;
  const lastCard = page.locator(`[data-image-id="${last}"]`);
  expect(traffic.requestedIds().has(last), "ostatnia karta nie może pobrać obrazu przed przewinięciem").toBe(false);
  await expect(lastCard.getByTestId("thumb")).toHaveAttribute("data-phase", "idle");
  await expect(lastCard.locator("img")).toHaveCount(0); // brak aktywnego src
  const before = traffic.requestedIds().size;
  expect(before).toBeLessThan(24);

  await lastCard.scrollIntoViewIfNeeded();
  await expect.poll(() => traffic.requestedIds().has(last)).toBe(true);
  await expect(lastCard.getByTestId("thumb")).toHaveAttribute("data-phase", "loaded");
  const img = lastCard.locator("img");
  await expect(img).toHaveAttribute("loading", "lazy");
  await expect(img).toHaveAttribute("decoding", "async");
  // Każda miniatura pobrana dokładnie raz (brak podwójnego pobierania przez optymalizator).
  const counts = new Map<number, number>();
  for (const s of traffic.started) counts.set(s.id, (counts.get(s.id) ?? 0) + 1);
  expect([...counts.values()].every((c) => c === 1)).toBe(true);
});

test("limit 4: wolna miniatura nie blokuje pozostałych kart", async ({ page }) => {
  const traffic = trackImages(page);
  await page.goto("/?q=slow");
  await expect(page.getByTestId("card")).toHaveCount(12);
  const slow = page.locator('[data-nasa-id="SLOW-00"] [data-testid="thumb"]');
  // Pozostałe karty pojawiają się niezależnie, gdy SLOW-00 wciąż się pobiera (6 s).
  await expect.poll(() => page.locator('[data-testid="thumb"][data-phase="loaded"]').count(), { timeout: 4000 }).toBeGreaterThanOrEqual(6);
  await expect(slow).toHaveAttribute("data-phase", "loading");
  expect(traffic.maxInFlight).toBeLessThanOrEqual(4);
  expect(traffic.maxInFlight).toBeGreaterThan(1);
  await expect(slow).toHaveAttribute("data-phase", "loaded", { timeout: 15_000 });
});

test("limit 1: miniatury ładują się dosłownie po jednej", async ({ page }) => {
  const traffic = trackImages(page);
  await page.goto("/?q=mars&limit=1");
  await expect(page.getByTestId("card")).toHaveCount(24);
  await expect(page.locator("#limit")).toHaveValue("1");
  await expect.poll(() => page.locator('[data-testid="thumb"][data-phase="loaded"]').count(), { timeout: 15_000 }).toBeGreaterThanOrEqual(6);
  expect(traffic.maxInFlight).toBe(1);
  // Kolejność: każde kolejne żądanie startuje dopiero po zakończeniu poprzedniego.
  for (let i = 1; i < Math.min(traffic.started.length, 6); i++) {
    const prevEnd = traffic.finished[i - 1]!.at;
    expect(traffic.started[i]!.at).toBeGreaterThanOrEqual(prevEnd - 5);
  }
  // Zmiana ustawienia w interfejsie działa od razu: nowe karty (po przewinięciu) ładują się równolegle.
  await page.selectOption("#limit", "4");
  const startedBefore = traffic.started.length;
  await page.getByTestId("card").last().scrollIntoViewIfNeeded();
  await expect.poll(() => traffic.started.length, { timeout: 5000 }).toBeGreaterThan(startedBefore);
  await expect.poll(() => traffic.maxInFlight, { timeout: 5000 }).toBeGreaterThan(1);
});

test("błąd jednej grafiki: komunikat, przycisk Ponów i ponowne pobranie", async ({ page }) => {
  const traffic = trackImages(page);
  await page.goto("/?q=broken");
  const broken = page.locator('[data-nasa-id="BROKEN-00"]');
  await expect(broken.getByText("Obraz niedostępny")).toBeVisible();
  await expect(page.locator('[data-nasa-id="BROKEN-01"] [data-testid="thumb"]')).toHaveAttribute("data-phase", "loaded");
  const retry = broken.getByRole("button", { name: /Ponów/ });
  await retry.click();
  await expect(broken.getByTestId("thumb")).toHaveAttribute("data-phase", "loaded");
  const brokenId = Number(await broken.getAttribute("data-image-id"));
  expect(traffic.started.filter((s) => s.id === brokenId)).toHaveLength(2);
  // Po błędzie miejsce w kolejce zostało zwolnione: po przewinięciu ładują się wszystkie karty.
  await page.getByTestId("card").last().scrollIntoViewIfNeeded();
  await expect.poll(() => page.locator('[data-testid="thumb"][data-phase="loaded"]').count()).toBe(12);
});

test("szybka zmiana frazy anuluje stare żądania i nie pokazuje starych wyników", async ({ page }) => {
  const searchFailed: string[] = [];
  page.on("requestfailed", (r) => {
    if (r.url().includes("/api/search")) searchFailed.push(r.url());
  });
  await page.goto("/");
  const q = page.getByLabel("Fraza wyszukiwania");
  const slowPhrase = `wolne-${Date.now()}`; // nowy klucz => zawsze wolna ścieżka przez NASA
  const slowRequest = page.waitForRequest((r) => r.url().includes("/api/search") && r.url().includes(`q=${slowPhrase}`));
  await q.fill(slowPhrase);
  await q.press("Enter");
  await slowRequest; // żądanie jest w drodze (serwer odpowiada po 2 s)
  await q.fill("jupiter");
  await q.press("Enter");
  await expect(page.locator('[data-nasa-id^="JUPITER-"]').first()).toBeVisible();
  await page.waitForTimeout(2600); // dłużej niż odpowiedź dla „wolne” (2 s)
  await expect(page.locator('[data-nasa-id^="WOLNE-"]')).toHaveCount(0);
  await expect(page).toHaveURL(/q=jupiter/);
  expect(searchFailed.some((u) => u.includes(`q=${slowPhrase}`)), "żądanie dla starej frazy zostało przerwane").toBe(true);

  // Zmiana frazy w trakcie pobierania miniatur przerywa je i zwalnia kolejkę.
  const traffic = trackImages(page);
  await page.selectOption("#limit", "1");
  await q.fill("mars");
  await q.press("Enter");
  await expect.poll(() => traffic.started.length).toBeGreaterThan(0);
  await q.fill("hubble");
  await q.press("Enter");
  await expect(page.locator('[data-nasa-id^="HUBBLE-"] [data-testid="thumb"][data-phase="loaded"]').first()).toBeVisible();
  const marsCount = traffic.started.length;
  await page.waitForTimeout(800);
  const marsIdsAfter = traffic.started.slice(marsCount).map((s) => s.id);
  const hubbleIds = new Set(await cardIds(page));
  expect(marsIdsAfter.every((id) => hubbleIds.has(id)), "po zmianie frazy brak nowych pobrań starych kart").toBe(true);
});
