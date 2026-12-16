// T07: SPA bez przeładowań, historia przeglądarki, URL, przewijanie, źródło wyników, klawiatura, układ 390/1440.
import { expect, test } from "@playwright/test";

import { trackConsoleErrors, trackDocuments, trackImages } from "./helpers";

test("wyszukiwanie → szczegóły → wstecz/dalej → paginacja → biblioteka bez nawigacji document", async ({ page }) => {
  const docs = trackDocuments(page);
  const errors = trackConsoleErrors(page);
  const searches: string[] = [];
  page.on("request", (r) => {
    if (r.url().includes("/api/search")) searches.push(r.url());
  });
  await page.goto("/");
  expect(docs).toHaveLength(1);
  // Strona startowa nie zużywa zapytania do API w tle.
  await page.waitForTimeout(500);
  expect(searches).toHaveLength(0);

  // Przykład „Mars” (mógł już trafić do bazy w innym pliku testów — źródło dowolne).
  await page.getByRole("button", { name: "Mars", exact: true }).click();
  await expect(page).toHaveURL(/\/\?q=Mars$/);
  await expect(page.getByTestId("card")).toHaveCount(24);
  // Nowy klucz (filtr lat) → pierwsze zatwierdzenie z NASA (atrapa w testach), drugie z bazy.
  await page.getByLabel("Rok od").fill("2000");
  await page.getByRole("button", { name: "Szukaj" }).click();
  await expect(page).toHaveURL(/ys=2000/);
  await expect(page.getByTestId("source")).toHaveText("Źródło wyników — NASA API");
  await page.getByRole("button", { name: "Szukaj" }).click();
  await expect(page.getByTestId("source")).toHaveText("Źródło wyników — lokalna baza");
  expect(searches).toHaveLength(3); // ponowne zatwierdzenie tej samej frazy trafia do FastAPI
  await expect(page.getByTestId("result-bar")).toContainText("Pobrano z NASA:");
  await page.getByRole("button", { name: "Wyczyść lata" }).click();
  await page.getByRole("button", { name: "Szukaj" }).click();
  await expect(page).toHaveURL(/\/\?q=Mars$/);
  await expect(page.getByTestId("source")).toHaveText("Źródło wyników — lokalna baza");

  // Szczegóły: większy podgląd pobierany dopiero tutaj.
  const preview = trackImages(page, "preview");
  const firstTitle = (await page.locator(".card-link").first().textContent())!;
  await page.locator(".card-link").first().click();
  await expect(page).toHaveURL(/\/zdjecie\/\d+$/);
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(firstTitle);
  await expect(page.getByTestId("preview")).toHaveAttribute("data-phase", "loaded");
  expect(preview.started.length).toBe(1);
  await expect(page.getByRole("link", { name: /Zobacz w NASA/ })).toHaveAttribute("href", /images\.nasa\.gov\/details\//);

  await page.goBack();
  await expect(page).toHaveURL(/\?q=Mars$/);
  await expect(page.getByTestId("card")).toHaveCount(24);
  await expect(page.getByLabel("Fraza wyszukiwania")).toHaveValue("Mars");
  await page.goForward();
  await expect(page).toHaveURL(/\/zdjecie\/\d+$/);
  await page.getByRole("button", { name: /Wróć/ }).click();
  await expect(page).toHaveURL(/\?q=Mars$/);

  // Paginacja zapisana w URL + Wstecz.
  await page.getByTestId("next-page").click();
  await expect(page).toHaveURL(/page=2/);
  await expect(page.getByText("Strona 2 z 5")).toBeVisible();
  await expect(page.getByTestId("source")).toHaveText("Źródło wyników — NASA API");
  await page.goBack();
  await expect(page.getByText("Strona 1 z 5")).toBeVisible();

  await page.getByRole("link", { name: "Moja biblioteka" }).click();
  await expect(page.getByRole("heading", { name: "Moja biblioteka" })).toBeVisible();
  await page.goBack();
  await expect(page.getByTestId("card")).toHaveCount(24);

  expect(docs, "w trakcie pracy nie może być pełnych przeładowań dokumentu").toHaveLength(1);
  expect(errors).toEqual([]);
});

test("bezpośrednie otwarcie adresu z parametrami i przywrócenie pozycji przewijania", async ({ page }) => {
  await page.goto("/?q=mars&page=2");
  await expect(page.getByText("Strona 2 z 5")).toBeVisible();
  await expect(page.getByLabel("Fraza wyszukiwania")).toHaveValue("mars");
  await page.goto("/?q=mars");
  await expect(page.getByTestId("card")).toHaveCount(24);
  const docs = trackDocuments(page);
  const card = page.getByTestId("card").nth(17);
  await card.scrollIntoViewIfNeeded();
  await page.mouse.wheel(0, 200);
  await page.waitForTimeout(300);
  const y = await page.evaluate(() => window.scrollY);
  expect(y).toBeGreaterThan(600);
  await card.locator(".card-link").click();
  await expect(page).toHaveURL(/\/zdjecie\//);
  await page.goBack();
  await expect(page.getByTestId("card")).toHaveCount(24);
  await expect.poll(() => page.evaluate(() => window.scrollY)).toBeGreaterThan(y - 80);
  expect(Math.abs((await page.evaluate(() => window.scrollY)) - y)).toBeLessThan(80);
  expect(docs).toHaveLength(0);
});

test("obsługa klawiaturą: skip link, formularz, karta, szczegóły", async ({ page }) => {
  await page.goto("/");
  await page.keyboard.press("Tab");
  await expect(page.getByRole("link", { name: "Przejdź do treści" })).toBeFocused();
  await page.getByLabel("Fraza wyszukiwania").focus();
  await page.keyboard.type("jupiter");
  await page.keyboard.press("Enter");
  await expect(page.getByTestId("card").first()).toBeVisible();
  let found = false;
  for (let i = 0; i < 40 && !found; i++) {
    await page.keyboard.press("Tab");
    found = await page.evaluate(() => document.activeElement?.classList.contains("card-link") ?? false);
  }
  expect(found, "karta osiągalna klawiszem Tab").toBe(true);
  await page.keyboard.press("Enter");
  await expect(page).toHaveURL(/\/zdjecie\//);
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
});

test("błędy: pusta fraza, zły zakres lat, brak wyników, niedziałające API", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Szukaj" }).click();
  await expect(page.locator("#blad-formularza")).toContainText("Wpisz frazę");
  await page.getByLabel("Fraza wyszukiwania").fill("mars");
  await page.getByLabel("Rok od").fill("2020");
  await page.getByLabel("Rok do").fill("2010");
  await page.getByRole("button", { name: "Szukaj" }).click();
  await expect(page.locator("#blad-formularza")).toContainText("nie może być późniejszy");
  await page.getByRole("button", { name: "Wyczyść lata" }).click();
  await page.getByLabel("Fraza wyszukiwania").fill("nic-takiego");
  await page.getByRole("button", { name: "Szukaj" }).click();
  await expect(page.getByText(/Brak wyników dla „nic-takiego”/)).toBeVisible();

  await page.route("**/api/search**", (route) => route.abort("connectionrefused"));
  await page.getByLabel("Fraza wyszukiwania").fill("jupiter");
  await page.getByRole("button", { name: "Szukaj" }).click();
  await expect(page.locator(".notice-error")).toContainText("Brak połączenia z lokalnym API");
  await page.unroute("**/api/search**");
  await page.getByRole("button", { name: "Spróbuj ponownie" }).click();
  await expect(page.getByTestId("card").first()).toBeVisible();
});

for (const vp of [
  { name: "mobile-390", width: 390, height: 844 },
  { name: "desktop-1440", width: 1440, height: 900 },
]) {
  test(`układ bez ucinania i poziomego przewijania: ${vp.name}`, async ({ page }, info) => {
    await page.setViewportSize({ width: vp.width, height: vp.height });
    await page.goto("/?q=jupiter");
    await expect(page.locator('[data-testid="thumb"][data-phase="loaded"]').first()).toBeVisible();
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
    expect(overflow).toBeLessThanOrEqual(0);
    const badTitles = await page.locator(".card-title").evaluateAll((els) =>
      els.filter((e) => e.scrollWidth > e.clientWidth + 1).length,
    );
    expect(badTitles).toBe(0);
    await page.screenshot({ path: info.outputPath(`galeria-${vp.name}.png`), fullPage: false });
    await page.locator(".card-link").last().click();
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    const overflow2 = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
    expect(overflow2).toBeLessThanOrEqual(0);
  });
}
