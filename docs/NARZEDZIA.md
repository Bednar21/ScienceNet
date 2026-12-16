# ScienceNet — materiały dla narzędzi projektowych

Wszystkie materiały powstały **na podstawie faktycznej implementacji** i leżą w [docs/materialy/](materialy/).
Generatory (odtwarzalność): [scripts/materialy/](../scripts/materialy/); kontrola poprawności:
`.venv\Scripts\python -X utf8 scripts\materialy\sprawdz_materialy.py` (uruchamiana też w `TEST.cmd`).

> **Przygotowanie pliku ≠ użycie usługi.** Pliki dla Jira, Asany i Miro są gotowe do importu i sprawdzone
> lokalnie (UTF-8, stała liczba kolumn, poprawny XML/SVG). Nie zakładano kont ani nie wysyłano niczego do tych
> usług — import wykonuje użytkownik na własnym koncie. Draw.io i Bizagi Modeler nie są zainstalowane na tym
> komputerze, więc otwarcie w tych programach nie zostało sprawdzone; diagram BPMN zweryfikowano bibliotekami
> bpmn.io (szczegóły niżej).

| Narzędzie | Plik | Zawartość | Weryfikacja lokalna |
|---|---|---|---|
| Draw.io | [ScienceNet.drawio](materialy/ScienceNet.drawio) | 3 strony: Architektura · Model danych (ERD) · Sekwencje: wyszukiwanie i obraz | XML poprawny, 80 komórek, 43 połączenia, wszystkie `id` unikalne, odwołania `source`/`target`/`parent` istnieją |
| Bizagi Modeler | [proces-wyszukiwania.bpmn](materialy/proces-wyszukiwania.bpmn) | BPMN 2.0 z BPMN DI: pula, 3 tory, 17 elementów, 18 opisanych przepływów | `bpmn-moddle`: 0 ostrzeżeń; `bpmn-js` w Chromium: 0 ostrzeżeń, 59 kształtów — [podgląd PNG](materialy/proces-wyszukiwania-podglad.png) |
| Jira | [jira.csv](materialy/jira.csv) | 5 epików + 20 zadań (SN-1…SN-20) | UTF-8, 9 kolumn w każdym z 25 wierszy |
| Asana | [asana.csv](materialy/asana.csv) | 20 zadań w sekcjach | UTF-8, 7 kolumn w każdym z 20 wierszy |
| Miro | [miro-mapa-sciezki.svg](materialy/miro-mapa-sciezki.svg) / [.png](materialy/miro-mapa-sciezki.png), [miro-karteczki.csv](materialy/miro-karteczki.csv), [miro-karteczki.md](materialy/miro-karteczki.md) | mapa ścieżki użytkownika: 10 etapów × 3 rzędy (działanie, co widzi, co robi system) | SVG poprawny; CSV 4 kolumny, 30 wierszy |
| Git | [.gitignore](../.gitignore) | lokalne repozytorium (`git init`) | `git status` nie pokazuje danych, `.env`, logów, zależności ani kompilacji |
| VS Code | [.vscode/tasks.json](../.vscode/tasks.json), [extensions.json](../.vscode/extensions.json), [settings.json](../.vscode/settings.json) | 8 zadań, 8 rekomendowanych rozszerzeń, ustawienia obszaru roboczego | JSON poprawny; zadania wywołują te same skrypty co pliki `.cmd` |

## Draw.io

- **Otwarcie:** https://app.diagrams.net → *File → Open from → Device* → `ScienceNet.drawio`, albo aplikacja
  draw.io Desktop, albo rozszerzenie VS Code **Draw.io Integration** (`hediet.vscode-drawio`, w rekomendacjach) —
  wtedy plik otwiera się bezpośrednio w edytorze. Strony przełącza się kartami u dołu.
- **Strona „Architektura”:** przeglądarka (SPA) → Next.js (:3000) i FastAPI (:8000) z warstwami
  (trasy, walidacja, repozytoria, usługi wyszukiwania i obrazów, klient NASA) → SQLite i `data/images` → NASA
  (`images-api.nasa.gov`, `images-assets.nasa.gov`).
- **Strona „Model danych (ERD)”:** tabele `images`, `search_pages`, `search_page_items`, `entries`, `tags`,
  `entry_tags` z kluczami i krotnościami (zgodnie z [0001_initial.py](../backend/alembic/versions/0001_initial.py)).
- **Strona „Sekwencje”:** (1) pierwsze wyszukanie → NASA → zapis, (2) powtórka → odczyt z SQLite bez NASA,
  (3) osobne pobranie obrazu: z dysku albo strumień z NASA z zapisem `.part` i atomową publikacją.

## Bizagi Modeler (BPMN 2.0)

- **Otwarcie:** Bizagi Modeler → *Plik → Importuj → BPMN 2.0* (`.bpmn`). Alternatywnie bez instalacji:
  https://demo.bpmn.io → *Open* (przeciągnij plik), albo rozszerzenie VS Code `bpmn-io.vs-code-bpmn-io`.
- **Zawartość:** pula „ScienceNet — wyszukiwanie zdjęć NASA”, tory: *Użytkownik i przeglądarka (SPA)*,
  *API ScienceNet (FastAPI + SQLite)*, *NASA Image and Video Library*.
  Zdarzenia: start (zatwierdzenie wyszukiwania), koniec „Błąd 422 — bez kontaktu z NASA”, koniec z błędem
  „Błąd pokazany użytkownikowi” (definicja błędu `NASA_ERROR`), koniec „Wyniki wyświetlone”.
  Zadania: walidacja i normalizacja, sprawdzenie kompletnej strony w SQLite, blokada i ponowne sprawdzenie,
  pobranie strony z NASA, atomowy zapis, odczyt z SQLite, komunikat o błędzie, wyświetlenie wyników, leniwe
  ładowanie miniatur. Bramki XOR z opisanymi przepływami: *Parametry poprawne?*, *Kompletna i niewygasła strona?*,
  *Strona zapisana w międzyczasie?*, *Odpowiedź poprawna?* (warunki zapisane też jako `conditionExpression`).
- Kluczowe zadania mają dokumentację (`documentation`) opisującą zachowanie z kodu (np. limity czasu i ponowienia, transakcja zapisu, ważność pustego wyniku).
- Jeżeli Bizagi zgłosi ostrzeżenie o rozszerzeniach — plik nie używa rozszerzeń producentów, tylko standardowego
  BPMN 2.0 i BPMN DI (OMG).

## Jira (import CSV)

- **Import:** Jira Cloud → *Ustawienia (⚙) → System → Import zewnętrzny → CSV* (lub w projekcie:
  *⋯ → Importuj zgłoszenia z CSV*). Kodowanie pliku: **UTF-8**, separator: przecinek.
- **Mapowanie kolumn:**

| Kolumna CSV | Pole Jira | Uwagi |
|---|---|---|
| `Issue Id` | Issue Id | identyfikator wewnętrzny importu (E1…E5, SN-1…SN-20) — służy tylko do powiązań |
| `Parent Id` | Parent Id | zadanie → epik (np. SN-3 → E2) |
| `Issue Type` | Issue Type | `Epic` / `Task` |
| `Summary` | Summary | tytuł |
| `Priority` | Priority | `Highest`, `High`, `Medium`, `Low` |
| `Status` | Status | `Done`, `In Progress`; w kreatorze zmapuj na statusy przepływu projektu |
| `Labels` | Labels | etykieta `sciencenet` (wspólna dla całego projektu) |
| `Description` | Description | opis zakresu |
| `Acceptance Criteria` | Description (dołącz) lub pole niestandardowe „Acceptance Criteria” | w projektach bez takiego pola wybierz „Append to Description” |

## Asana (import CSV)

- **Import:** w projekcie Asany → *⌄ obok nazwy projektu → Importuj → CSV* (albo przy tworzeniu projektu:
  *Importuj arkusz kalkulacyjny*). Kodowanie UTF-8.
- **Mapowanie kolumn:**

| Kolumna CSV | Pole Asany | Uwagi |
|---|---|---|
| `Name` | Task name | z prefiksem `[SN-n]` zgodnym z Jira |
| `Section/Column` | Section / Column | `Gotowe`, `W toku` — tworzy sekcje (kolumny tablicy) |
| `Description` | Description | |
| `Priority` | pole niestandardowe „Priorytet” (lista) | `Krytyczny`, `Wysoki`, `Średni`, `Niski` |
| `Tags` | Tags | obszar: Infrastruktura, Backend, Frontend, Testy, Dokumentacja |
| `Acceptance Criteria` | Description (dołącz) lub pole tekstowe | |
| `Completed` | Completed / status ukończenia | `Yes`/`No`; jeśli kreator nie oferuje mapowania, zaznacz ukończone zadania z sekcji „Gotowe” |

**Stan wykonania w CSV** odpowiada rzeczywistości: wszystkie zadania zrealizowane są `Done`/`Gotowe`; zadanie
SN-20 (archiwum ZIP i odbiór z rozpakowanej kopii) ma stan zgodny z wynikiem weryfikacji opisanym w
[ODBIOR.md](ODBIOR.md), sekcja 6.

## Miro

- **Mapa:** na tablicy Miro *Upload → Obraz* i wybierz `miro-mapa-sciezki.svg` (ostre przy powiększeniu)
  albo `.png`. Rzędy: żółty — działanie użytkownika, niebieski — co widzi, zielony — co robi system.
  10 etapów: start, pierwsze wyszukanie (NASA), powtórka (baza), przewijanie galerii, szczegóły,
  Create, Read, Update, Delete, restart.
- **Karteczki:** otwórz `miro-karteczki.csv` w arkuszu (UTF-8), zaznacz kolumnę „Tekst karteczki” i wklej
  na tablicę (*Ctrl+V*) — Miro tworzy jedną karteczkę na wiersz; kolor z kolumny „Kolor” nadaj grupowo.
  Wersja do czytania: `miro-karteczki.md`.

## Git

- Repozytorium jest zainicjowane lokalnie (`git init`), z [.gitignore](../.gitignore) wykluczającym: `.env`,
  `data/` (baza, obrazy, bazy demo), `run/`, `logs/`, `*.db*`, `.venv/`, `node_modules/`, pamięci podręczne,
  `frontend/.next*`, wyniki testów i `ScienceNet.zip`.
- Tożsamość Git ustawiono **tylko dla tego repozytorium** (`git config --local user.name/user.email`,
  konfiguracja globalna bez zmian) i wykonano 4 logiczne commity na gałęzi `master`: backend, frontend,
  skrypty i konfiguracja, dokumentacja z materiałami. Historia: `git log --oneline`.
- Zdalne repozytorium (publiczne): https://github.com/Bednar21/ScienceNet — `origin`, gałąź `master`
  śledzi `origin/master`. Kolejne zmiany: `git add …`, `git commit`, `git push`.

## VS Code

- Otwórz **folder `ScienceNet`** (*File → Open Folder*) — zadania i ustawienia są w `.vscode/` tego folderu
  i nie zmieniają preferencji globalnych.
- **Zadania** (*Terminal → Run Task…*, test domyślny: *Ctrl+Shift+P → Tasks: Run Test Task*):
  `ScienceNet: Start`, `Start (osobna baza demo)`, `Start (wznowienie ostatniej bazy demo)`, `Stop`, `Testy`,
  `Testy + test na żywo z NASA`, `Logi na żywo`, `Kontrola materiałów`.
- **Rekomendowane rozszerzenia** (VS Code tylko je proponuje): Python (`ms-python.python`), Ruff
  (`charliermarsh.ruff`), ESLint (`dbaeumer.vscode-eslint`), Playwright Test (`ms-playwright.playwright`),
  Draw.io Integration (`hediet.vscode-drawio`), BPMN Editor (`bpmn-io.vs-code-bpmn-io`), Rainbow CSV
  (`mechatroner.rainbow-csv`), SQLite Viewer (`qwtel.sqlite-viewer`).
- **Ustawienia obszaru roboczego:** interpreter `.venv`, pytest z katalogu `backend`, ESLint z katalogu
  `frontend`, TypeScript z `frontend/node_modules`.
