// Opis źródłowy NASA: przycisk „Przetłumacz” przełącza oryginał EN ⇄ tłumaczenie PL
// (tłumacz w testach to atrapa backendu E2E; aplikacja użytkowa używa MyMemory).
import { expect, test } from "@playwright/test";

import { trackConsoleErrors } from "./helpers";

test("przycisk Przetłumacz: EN → PL → EN, pamięć wyboru i tłumaczenie z bazy", async ({ page }) => {
  const errors = trackConsoleErrors(page);
  const translations: string[] = [];
  page.on("request", (r) => {
    if (r.url().includes("/translation")) translations.push(r.url());
  });

  await page.goto("/?q=Mars");
  await expect(page.getByTestId("card")).toHaveCount(24);
  await page.locator(".card-link").first().click();
  await expect(page).toHaveURL(/\/zdjecie\/\d+$/);

  const desc = page.getByTestId("description");
  const button = page.getByTestId("translate");
  await expect(desc).toHaveAttribute("lang", "en");
  const original = (await desc.textContent())!;
  expect(original).toContain("MARS-");
  await expect(page.getByTestId("desc-lang")).toHaveText("EN · oryginał");
  await expect(button).toHaveAccessibleName("Przetłumacz na polski");
  expect(translations).toHaveLength(0); // bez kliknięcia nic nie jest tłumaczone

  // EN → PL: stan ładowania, potem tłumaczenie jako zwykły tekst.
  await button.click();
  await expect(button).toHaveText(/Tłumaczenie…/);
  await expect(button).toBeDisabled();
  await expect(desc).toHaveAttribute("lang", "pl");
  await expect(desc).toHaveText(`Tłumaczenie testowe: ${original.trim()}`);
  await expect(page.getByTestId("desc-lang")).toHaveText("PL · tłumaczenie");
  await expect(page.getByTestId("translate-note")).toContainText("Tłumaczenie maszynowe (MyMemory)");
  await expect(button).toHaveAccessibleName("Przetłumacz na angielski (oryginał)");
  expect(translations).toHaveLength(1);

  // PL → EN → PL bez ponownych żądań.
  await button.click();
  await expect(desc).toHaveText(original);
  await expect(desc).toHaveAttribute("lang", "en");
  await button.click();
  await expect(desc).toHaveAttribute("lang", "pl");
  expect(translations).toHaveLength(1);

  // Wybór języka zostaje zapamiętany: po odświeżeniu opis od razu po polsku, z lokalnej bazy.
  await page.reload();
  await expect(desc).toHaveAttribute("lang", "pl");
  await expect(page.getByTestId("translate-note")).toContainText("z lokalnej bazy");
  expect(translations).toHaveLength(2);

  // Klawiatura: przycisk działa z Enter.
  await button.focus();
  await page.keyboard.press("Enter");
  await expect(desc).toHaveAttribute("lang", "en");
  await page.reload();
  await expect(desc).toHaveAttribute("lang", "en");
  expect(translations).toHaveLength(2);

  expect(errors).toEqual([]);
});
