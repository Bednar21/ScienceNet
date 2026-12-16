// T04 (interfejs): Create / Read / Update / Delete w „Mojej bibliotece”, odświeżenie strony, anulowanie usuwania.
import { expect, test } from "@playwright/test";

import { API } from "../playwright.config";
import { trackConsoleErrors, trackDocuments } from "./helpers";

test("pełny CRUD z interfejsu, trwałość po odświeżeniu, anulowanie usuwania", async ({ page, request }) => {
  const errors = trackConsoleErrors(page);
  await page.goto("/?q=apollo%2011");
  const docs = trackDocuments(page);
  const card = page.getByTestId("card").first();
  const nasaId = await card.getAttribute("data-nasa-id");

  // CREATE z karty wyniku
  await card.getByRole("link", { name: /Zapisz w bibliotece/ }).click();
  await expect(page).toHaveURL(/\/biblioteka\/nowy\?image=\d+/);
  const title = page.getByLabel("Tytuł wpisu *");
  await expect(title).not.toHaveValue("");
  await title.fill("");
  await page.getByRole("button", { name: "Zapisz wpis" }).click();
  await expect(page.getByText("Tytuł jest wymagany.")).toBeVisible();
  await title.fill("Lądowanie Apollo 11 — notatka");
  await page.getByLabel("Opis").fill("Analiza zdjęcia z misji.");
  await page.getByLabel("Notatka badawcza").fill("Sprawdzić datę wykonania.");
  await page.getByLabel("Tagi").fill("Apollo, księżyc, apollo");
  await page.getByRole("button", { name: "Zapisz wpis" }).click();
  await expect(page).toHaveURL(/\/biblioteka\/\d+$/);
  await expect(page.getByRole("status").filter({ hasText: "Wpis zapisany w bibliotece." })).toBeVisible();
  const entryId = Number(page.url().split("/").pop());
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Lądowanie Apollo 11 — notatka");
  await expect(page.getByText(nasaId!)).toBeVisible();
  await expect(page.locator(".tag")).toHaveText(["#apollo", "#księżyc"]);
  expect(docs).toHaveLength(0);

  // READ po odświeżeniu (pełne przeładowanie celowo)
  await page.reload();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Lądowanie Apollo 11 — notatka");
  await expect(page.getByText("Sprawdzić datę wykonania.")).toBeVisible();
  await expect(page.getByText("Utworzono")).toBeVisible();
  docs.length = 0;

  // UPDATE: walidacja, anulowanie, zapis, zmiana zdjęcia
  await page.getByRole("button", { name: "Edytuj" }).click();
  await page.getByLabel("Tytuł wpisu *").fill("x".repeat(201));
  await page.getByRole("button", { name: "Zapisz zmiany" }).click();
  await expect(page.getByText("Tytuł może mieć najwyżej 200 znaków.")).toBeVisible();
  await page.getByRole("button", { name: "Anuluj" }).click();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Lądowanie Apollo 11 — notatka");
  await page.getByRole("button", { name: "Edytuj" }).click();
  await page.getByLabel("Tytuł wpisu *").fill("Apollo 11 — wersja poprawiona");
  await page.getByRole("button", { name: "Zmień zdjęcie" }).click();
  const options = page.locator(".picker-grid button");
  await expect(options.first()).toBeVisible();
  const other = options.filter({ hasNot: page.locator('[aria-pressed="true"]') }).nth(1);
  await other.click();
  await page.getByRole("button", { name: "Zapisz zmiany" }).click();
  await expect(page.getByRole("status").filter({ hasText: "Zmiany zapisane w bazie." })).toBeVisible();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Apollo 11 — wersja poprawiona");
  await expect(page.getByText(nasaId!, { exact: true })).toHaveCount(0);
  await page.reload();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Apollo 11 — wersja poprawiona");
  docs.length = 0;

  // DELETE: potwierdzenie z nazwą, rezygnacja, trwałe usunięcie
  await page.getByRole("button", { name: "Usuń" }).click();
  const dialog = page.getByRole("dialog");
  await expect(dialog).toContainText("„Apollo 11 — wersja poprawiona”");
  await dialog.getByRole("button", { name: "Anuluj" }).click();
  await expect(dialog).toBeHidden();
  expect((await request.get(`${API}/api/entries/${entryId}`)).status()).toBe(200);
  await page.getByRole("button", { name: "Usuń" }).click();
  await dialog.getByRole("button", { name: "Usuń trwale" }).click();
  await expect(page).toHaveURL(/\/biblioteka$/);
  await expect(page.getByRole("status").filter({ hasText: "Usunięto wpis „Apollo 11 — wersja poprawiona”." })).toBeVisible();
  await expect(page.getByText("Twoja biblioteka jest pusta")).toBeVisible();
  expect((await request.get(`${API}/api/entries/${entryId}`)).status()).toBe(404);
  // Dane NASA pozostały
  const again = await request.get(`${API}/api/search?q=apollo%2011`);
  expect((await again.json()).source).toBe("database");
  expect(docs).toHaveLength(0);
  expect(errors).toEqual([]);
});

test("tworzenie wpisu z poziomu biblioteki z wyborem zdjęcia, wyszukiwanie i filtr tagów", async ({ page }) => {
  await page.goto("/?q=hubble");
  await expect(page.getByTestId("card").first()).toBeVisible();
  await page.getByRole("link", { name: "Moja biblioteka" }).click();
  const docs = trackDocuments(page);
  for (const [t, tags] of [["Mgławica — obserwacje", "hubble, mgławice"], ["Teleskop — historia", "hubble"]] as const) {
    await page.getByRole("link", { name: "Nowy wpis", exact: true }).click();
    await expect(page).toHaveURL(/\/biblioteka\/nowy$/);
    await expect(page.getByText("Nie wybrano zdjęcia.")).toBeVisible();
    await page.getByLabel("Szukaj wśród zdjęć zapisanych lokalnie").fill("hubble");
    await page.getByRole("button", { name: "Filtruj" }).click();
    await page.locator(".picker-grid button").first().click();
    await page.getByLabel("Tytuł wpisu *").fill(t);
    await page.getByLabel("Tagi").fill(tags);
    await page.getByRole("button", { name: "Zapisz wpis" }).click();
    await expect(page).toHaveURL(/\/biblioteka\/\d+$/);
    await page.getByRole("link", { name: "← Moja biblioteka" }).click();
  }
  await expect(page.getByTestId("entry-row")).toHaveCount(2);
  await page.getByRole("button", { name: /#mgławice/ }).click();
  await expect(page).toHaveURL(/tag=mg/);
  await expect(page.getByTestId("entry-row")).toHaveCount(1);
  await page.getByRole("link", { name: "Wyczyść filtry" }).click();
  await expect(page).toHaveURL(/\/biblioteka$/);
  await expect(page.getByTestId("entry-row")).toHaveCount(2);
  await page.getByLabel("Szukaj we wpisach").fill("teleskop");
  await page.getByRole("button", { name: "Szukaj", exact: true }).click();
  await expect(page).toHaveURL(/q=teleskop/);
  await expect(page.getByTestId("entry-row")).toHaveCount(1);
  await expect(page.getByTestId("entry-row")).toContainText("Teleskop — historia");
  expect(docs).toHaveLength(0);
});
