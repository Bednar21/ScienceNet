# ScienceNet — wyszukiwarka zdjęć NASA z własną biblioteką badawczą

ScienceNet to lokalny portal, który przeszukuje publiczne archiwum **NASA Image and Video Library**,
zapamiętuje znalezione strony wyników w bazie **SQLite** i pozwala prowadzić własną bibliotekę wpisów
naukowych (pełny CRUD) z przypisanymi zdjęciami. Projekt edukacyjny, niepowiązany z NASA.

- Pierwsze wyszukanie frazy pobiera prawdziwe dane z NASA i zapisuje je w bazie (`source=nasa`).
- Każde kolejne wyszukanie tej samej strony wyników jest odtwarzane z SQLite bez żadnego żądania
  do NASA (`source=database`), także po restarcie i odświeżeniu przeglądarki.
- Miniatury ładują się leniwie (IntersectionObserver + kolejka z limitem 4, opcjonalnie 1),
  a każdy obraz jest strumieniowany z NASA tylko raz, potem serwowany z dysku.

Dokumentacja szczegółowa: [docs/ARCHITEKTURA.md](docs/ARCHITEKTURA.md) · [docs/ODBIOR.md](docs/ODBIOR.md) ·
[docs/PREZENTACJA.md](docs/PREZENTACJA.md) · [docs/NARZEDZIA.md](docs/NARZEDZIA.md) · postęp: [STATUS.md](STATUS.md)

![Wyniki wyszukiwania pobrane z NASA](docs/zrzuty/02-wyniki-nasa-1440.png)

## 1. Wymagania

| Składnik | Wymagane | Faktycznie użyte i przetestowane |
|---|---|---|
| System | Windows 10/11 x64, PowerShell 5.1+ | Windows 11 Pro x64, Windows PowerShell 5.1 |
| Python | ≥ 3.12 | 3.15.3 (`Python.Python.3.15`, WinGet) |
| Node.js | ≥ 20.9 (LTS) | 26.15.0 LTS (`OpenJS.NodeJS.LTS`), npm 11.21.3 |
| Git | dowolny aktualny | 2.56.1 |
| VS Code | opcjonalnie | 1.151 |
| Przeglądarka | dowolna nowoczesna | testy E2E: Chromium dla Playwright 1.66.0 |
| Sieć | dostęp do `images-api.nasa.gov` i `images-assets.nasa.gov` | bez klucza API, bez konta |

Nie są potrzebne: Docker, WSL, konto w chmurze, klucz NASA, uprawnienia administratora.

### Wersje bibliotek (przypięte)

- **Backend** ([backend/requirements.txt](backend/requirements.txt)): FastAPI 0.168.1, Uvicorn 0.58.0,
  Pydantic 2.14.4, pydantic-settings 2.16.4, SQLAlchemy 2.1.10 (asyncio), Alembic 1.20.1,
  aiosqlite 0.22.1, HTTPX 0.29.0, AnyIO 4.16.0, Starlette 1.10.0.
  Narzędzia ([backend/requirements-dev.txt](backend/requirements-dev.txt)): pytest 9.2.0, pytest-asyncio 1.5.0, ruff 0.17.7.
- **Frontend** ([frontend/package.json](frontend/package.json) + `package-lock.json`): Next.js 16.5.2 (App Router),
  React 19.3.1, TypeScript 6.0.3 (strict), ESLint 9.39.5 + eslint-config-next 16.5.2, @playwright/test 1.66.0.

Uwaga o wersjach: TypeScript 7 i ESLint 10 są już wydane, ale `eslint-config-next` 16.5 wymaga
TypeScript < 6.1, a wtyczki `eslint-plugin-react`, `jsx-a11y` i `import` nie obsługują jeszcze ESLint 10.
Dlatego użyto zgodnej pary TypeScript 6.0 + ESLint 9. `npm ci` wypisuje ostrzeżenie, że ESLint 9 jest
„deprecated” — to informacja o cyklu życia, nie błąd; lint działa i jest częścią TEST.cmd.

### Interfejs (ScienceNet 2.0)

Ciemny motyw „aerospace” zbudowany wyłącznie na tym, co już jest w projekcie — bez nowych pakietów npm:

- **Style:** jeden plik [frontend/app/globals.css](frontend/app/globals.css) z tokenami (kolory, promienie, cienie)
  i klasami komponentów. Tailwind CSS ani lucide-react nie zostały dodane — nie było ich w projekcie,
  a cały wygląd da się uzyskać zwykłym CSS bez nowej zależności i zmiany konfiguracji builda.
- **Ikony:** własne komponenty SVG w [frontend/components/Icons.tsx](frontend/components/Icons.tsx) (dekoracyjne, `aria-hidden`).
- **Czcionki:** Plus Jakarta Sans (tekst) i JetBrains Mono (dane techniczne) przez `next/font/google`,
  część pakietu `next`. Pliki czcionek są pobierane **raz, podczas budowania** (`next build` potrzebuje
  wtedy internetu, tak jak `npm ci`), a potem serwowane lokalnie z `/_next/static/media` — przeglądarka
  użytkownika nie łączy się z Google.
- **Pasek statusu wyników** pokazuje tylko rzeczywiste dane: źródło (NASA API / lokalna baza), czas zapisania
  strony, liczbę trafień, stronę, liczbę pozycji, czas odpowiedzi API zmierzony w przeglądarce
  (`performance.now()`) i bieżący stan kolejki miniatur (aktywne / oczekujące).
- **Skrót klawiszowy:** `/` przenosi fokus do pola wyszukiwania (poza polami formularzy).
- Responsywność: 1 kolumna galerii na telefonie, 2 na tablecie, 3–4 na komputerze; `prefers-reduced-motion`
  wyłącza animacje, uniesienia i powiększenia.
- **Tło „Cinematic Deep Space”** ([CosmicBackground.tsx](frontend/components/CosmicBackground.tsx) +
  [lib/cosmos.ts](frontend/lib/cosmos.ts), bez bibliotek — Canvas 2D i CSS):
  - mgławice: 5 proceduralnych tekstur (szum fBm z zawinięciem domeny, ciemne pasma pyłu, rozmycie Gaussa)
    liczonych raz, w czasie bezczynności przeglądarki; składane na jednym canvasie w połowie rozdzielczości
    i poruszane bardzo powoli (suma sinusoid o niewspółmiernych okresach — bez widocznej pętli);
  - gwiazdy: trzy warstwy głębi (drobne i liczne, średnie pulsujące, nieliczne jasne z poświatą) oraz
    prawie niewidoczny pył; nierównomierny rozkład z łagodnym pasmem, delikatny parallax kursora;
  - trzy stany wynikające z adresu (ten sam parametr `q` co wyszukiwarka): ekran startowy — pełna scena;
    wyniki — tło przyciemnione, mgławice zatrzymane; biblioteka i szczegóły — wersja najbardziej stonowana.
    Przejście start ↔ wyniki jest animowane (zwijanie opisu, nagłówek, szerokość panelu), bez przeładowania;
  - wydajność: `requestAnimationFrame` bez stanu Reacta, DPR ≤ 1,5, liczba gwiazd zależna od powierzchni
    i urządzenia (telefon ok. 55%), ~60 kl./s na starcie i ~30 kl./s w pozostałych widokach, pauza przy
    ukrytej karcie i na 0,7 s przy pisaniu, przewijaniu i kliknięciu; samoczynne obniżenie jakości, gdy
    strona nie utrzymuje ok. 40 kl./s; na telefonie bez parallaksy i z mniejszym rozmyciem;
  - dostępność: warstwa `aria-hidden`, `pointer-events: none`, bez elementów fokusowalnych;
    przy `prefers-reduced-motion` tło jest w pełni statyczne.
- **Opis źródłowy po polsku i po angielsku** ([SourceDescription.tsx](frontend/components/SourceDescription.tsx)):
  w szczegółach każdego zdjęcia przycisk **Przetłumacz** przełącza oryginalny opis NASA (EN) na tłumaczenie
  maszynowe (PL) i z powrotem. Etykieta przy nagłówku mówi, która wersja jest widoczna. Ostatni wybór
  jest zapamiętywany w przeglądarce, więc po przełączeniu na polski kolejne zdjęcia otwierają się od razu po polsku.
  - Tłumaczy backend (`GET /api/images/{id}/translation?lang=pl`) przez darmowy serwis
    [MyMemory](https://mymemory.translated.net) — **bez klucza i bez rejestracji**. Do serwisu trafia wyłącznie
    publiczny tekst opisu NASA. Dłuższe opisy są dzielone na zdania (limit 500 bajtów na zapytanie).
  - Gotowe tłumaczenie jest zapisywane w SQLite (tabela `translations`, migracja `0002_translations`),
    więc każdy opis jest tłumaczony **najwyżej raz** — później, także po restarcie, jest czytany z bazy.
  - Darmowy limit MyMemory wynosi ok. 5 000 znaków dziennie (ok. 10–15 opisów). Po jego wyczerpaniu
    pojawia się komunikat, a oryginał zostaje na ekranie. Limit można podnieść do ok. 50 000 znaków, wpisując
    **własny** adres e-mail w `SCIENCENET_TRANSLATE_EMAIL` (domyślnie pusty — nic nie jest wysyłane).

## 2. Start jednym dwuklikiem

1. Dwuklik **`START.cmd`** w katalogu projektu (działa z dowolnego katalogu wywołania i w ścieżkach
   ze spacjami oraz polskimi znakami).
2. Skrypt sam: wykryje Pythona i Node.js, przy pierwszym starcie utworzy `.venv`, zainstaluje
   zależności (`pip`, `npm ci`), zbuduje frontend, utworzy `.env` z `.env.example`, wykona migracje
   Alembic, uruchomi API i portal, sprawdzi ich gotowość i otworzy przeglądarkę.
3. Kolejne starty niczego nie instalują ponownie (sprawdzane są skróty plików zależności i źródeł),
   a ponowne wywołanie przy działającej aplikacji tylko otwiera przeglądarkę — procesy nie są dublowane.

| Plik | Działanie |
|---|---|
| `START.cmd` | przygotowanie (tylko gdy potrzeba), migracje, start API i portalu, otwarcie przeglądarki |
| `DEMO.cmd` (= `START.cmd -Demo`) | to samo, ale z **nową, pustą bazą demonstracyjną** `data\demo-RRRRMMDD-GGMMSS` — baza użytkownika pozostaje nietknięta |
| `START.cmd -ContinueDemo` | ponowny start z **najnowszą** bazą demonstracyjną (pokaz restartu w trakcie prezentacji) |
| `STOP.cmd` | zatrzymuje wyłącznie procesy uruchomione przez START (weryfikacja PID, czasu startu i linii poleceń) |
| `TEST.cmd` | pełna kontrola jakości; kod wyjścia ≠ 0 przy jakimkolwiek błędzie |
| `TEST.cmd -Live` | dodatkowo test na żywo z prawdziwym API NASA (na osobnej bazie tymczasowej) |
| `LOGI.cmd` | podgląd logów na żywo: `[DB]` odczyt z SQLite, `[NASA]` wyjście do NASA, `[OBRAZ]` pliki graficzne |

Pierwszy start trwa 1–3 minuty (instalacja i build), kolejne kilka sekund.

### Adresy (domyślne)

| Usługa | Adres |
|---|---|
| Portal | http://127.0.0.1:3000 |
| API | http://127.0.0.1:8000 |
| Swagger UI | http://127.0.0.1:8000/docs |
| Stan usługi | http://127.0.0.1:8000/health |

Obie usługi słuchają wyłącznie na `127.0.0.1`. Gdy port jest zajęty, START wybiera następny wolny
(np. 8001 / 3001), dostosowuje CORS i adres API frontendu, a faktyczne adresy wypisuje na końcu
i zapisuje w `run\state.json`.

## 3. Instalacja na drugim komputerze

1. Rozpakuj `ScienceNet.zip` do dowolnego folderu (może zawierać spacje i polskie znaki).
2. Jeżeli brakuje Pythona lub Node.js, uruchom w PowerShell z katalogu projektu:
   `powershell -ExecutionPolicy Bypass -File scripts\install-tools.ps1`
   (WinGet, instalacja dla bieżącego użytkownika tam, gdzie pakiet to wspiera; istniejące wersje zostają).
   Albo ręcznie: `winget install --id Python.Python.3.15 --scope user` i `winget install --id OpenJS.NodeJS.LTS`.
   Po instalacji otwórz nowe okno, aby odświeżyć `PATH`.
3. Dwuklik `START.cmd`. Archiwum nie zawiera bazy ani obrazów — pierwsze wyszukanie pobierze dane z NASA.

## 4. Ręczne uruchomienie awaryjne (bez skryptów START)

W dwóch oknach PowerShell, z katalogu projektu:

```powershell
# okno 1 — backend
py -3 -m venv .venv
.venv\Scripts\python -m pip install -r backend\requirements.txt
cd backend
..\.venv\Scripts\python -m alembic upgrade head
..\.venv\Scripts\python -m uvicorn app.main:create_app --factory --host 127.0.0.1 --port 8000
```

```powershell
# okno 2 — frontend
cd frontend
$env:NEXT_TELEMETRY_DISABLED = "1"
npm ci
npm run build
$env:SCIENCENET_API_BASE = "http://127.0.0.1:8000"
npm run start          # http://127.0.0.1:3000
```

Zatrzymanie: `Ctrl+C` w obu oknach. Tryb deweloperski frontendu: `npm run dev`.

## 5. Konfiguracja

Ustawienia czyta backend ze zmiennych środowiskowych z prefiksem `SCIENCENET_` oraz z pliku `.env`
(tworzonego automatycznie z [.env.example](.env.example); istniejący `.env` nigdy nie jest nadpisywany).
Nie ma tu żadnych sekretów — API NASA Image and Video Library nie wymaga klucza.

| Zmienna | Domyślnie | Znaczenie |
|---|---|---|
| `SCIENCENET_API_PORT` / `SCIENCENET_WEB_PORT` | 8000 / 3000 | preferowane porty (przy konflikcie START wybierze wolne) |
| `SCIENCENET_DATA_DIR` | `data` | katalog bazy i obrazów (względny od katalogu projektu) |
| `SCIENCENET_EMPTY_RESULT_TTL_MINUTES` | 15 | jak długo pamiętany jest poprawny pusty wynik |
| `SCIENCENET_NASA_TIMEOUT_SECONDS` | 15 | limit czasu odpowiedzi NASA |
| `SCIENCENET_NASA_MAX_RETRIES` | 2 | ponowienia tylko dla błędów przejściowych (transport, 429, 5xx) |
| `SCIENCENET_IMAGE_MAX_BYTES` | 26214400 | maksymalny rozmiar pojedynczego obrazu (25 MiB) |
| `SCIENCENET_TRANSLATE_ENABLED` | true | przycisk „Przetłumacz” korzysta z serwisu MyMemory (`false` = tylko tłumaczenia już zapisane w bazie) |
| `SCIENCENET_TRANSLATE_EMAIL` | (pusty) | opcjonalny własny e-mail dla MyMemory — wyższy dzienny limit tłumaczeń |

Frontend otrzymuje adres API w zmiennej `SCIENCENET_API_BASE` (ustawia ją START); jest czytana w czasie
działania serwera Next.js, więc zmiana portu nie wymaga przebudowy. Telemetria Next.js jest wyłączona
(`NEXT_TELEMETRY_DISABLED=1`) we wszystkich skryptach.

## 6. Gdzie są dane

| Co | Gdzie | Uwagi |
|---|---|---|
| Baza SQLite | `data\sciencenet.db` (+ `-wal`, `-shm`) | wyniki wyszukiwań, zdjęcia (metadane), wpisy i tagi |
| Pobrane obrazy | `data\images\` | nazwy `00000012-thumb.jpg`; pliki `.part` to transfery w toku |
| Bazy demonstracyjne | `data\demo-RRRRMMDD-GGMMSS\` | tworzone przez `DEMO.cmd`; każda ma własny katalog `images\`; można je usuwać ręcznie |
| Logi | `logs\backend.log`, `logs\*-console.log`, `logs\*-error.log` | `[DB]`, `[NASA]`, `[OBRAZ]` |
| Stan uruchomienia | `run\state.json` | PID-y i porty dla STOP.cmd |

Dane użytkownika nie trafiają do katalogów kompilacji (`frontend\.next`), są wykluczone z Gita
i z archiwum ZIP. Testy korzystają wyłącznie z katalogów tymczasowych.

## 7. Testy

`TEST.cmd` (albo `powershell -ExecutionPolicy Bypass -File scripts\test.ps1`) uruchamia kolejno:

1. `ruff check` — lint Pythona,
2. kontrolę materiałów narzędziowych (drawio, BPMN, CSV, SVG) — `scripts\materialy\sprawdz_materialy.py`,
3. `pytest` — 51 testów backendu z kontrolowanymi odpowiedziami NASA (T01–T05),
4. migracje od zera: `alembic upgrade head` → `downgrade base` → `upgrade head` → `check` na pustej bazie,
5. ESLint (`--max-warnings=0`), 6. `tsc --noEmit`, 7. produkcyjny `next build` (do `.next-test`),
8. Playwright (Chromium) — 13 testów E2E (T04 UI, T06, T07), na osobnych portach 8100/3100
   (gdy zajęte — kolejne wolne; obcy proces nie jest zatrzymywany).

Testy nigdy nie dotykają bazy użytkownika ani działającej aplikacji. `TEST.cmd -Live` dodaje test na żywo
z prawdziwym API NASA (T09) na bazie tymczasowej; wynik trafia do `docs\wyniki\test_na_zywo.json`.
Szczegóły i dowody: [docs/ODBIOR.md](docs/ODBIOR.md).

## 8. Struktura katalogów

```
ScienceNet/
├─ START.cmd STOP.cmd TEST.cmd LOGI.cmd DEMO.cmd   uruchamianie z Windows (dwuklik)
├─ .env.example                            ustawienia lokalne (kopiowane do .env)
├─ backend/
│  ├─ app/
│  │  ├─ api/routes.py                     trasy HTTP (FastAPI)
│  │  ├─ schemas.py                        walidacja i modele odpowiedzi (Pydantic)
│  │  ├─ models.py, db.py                  model danych i silnik (SQLAlchemy 2, SQLite)
│  │  ├─ repositories/                     dostęp do bazy: wpisy, zdjęcia
│  │  ├─ services/search_service.py        algorytm „najpierw SQLite, potem NASA”
│  │  ├─ services/image_service.py         strumieniowanie i pamięć obrazów na dysku
│  │  ├─ nasa/client.py, nasa/parsing.py   klient HTTPX i parser odpowiedzi NASA
│  │  ├─ config.py, errors.py, main.py     ustawienia, błędy, fabryka aplikacji
│  ├─ alembic/                             migracje (0001_initial, 0002_translations)
│  └─ tests/                               pytest + kontrolowany serwer dla E2E
├─ frontend/
│  ├─ app/                                 strony App Router: /, /zdjecie/[id], /biblioteka…
│  ├─ components/                          komponenty klienckie (wyszukiwarka, galeria, formularze, ikony SVG)
│  ├─ lib/                                 klient API, kolejka miniatur, pamięć przewijania, tło kosmiczne
│  └─ e2e/                                 testy Playwright
├─ docs/                                   dokumentacja, zrzuty, wyniki, materiały narzędziowe
├─ scripts/                                start/stop/test/logi (PowerShell), generatory materiałów
└─ .vscode/                                zadania i rekomendowane rozszerzenia (tylko ten projekt)
```

## 9. Typowe problemy w Windows

| Objaw | Przyczyna i rozwiązanie |
|---|---|
| „Uruchamianie skryptów jest wyłączone w tym systemie” | Uruchamiaj przez `START.cmd`/`TEST.cmd` — przekazują `-ExecutionPolicy Bypass` tylko dla tego wywołania, bez trwałej zmiany zasad. |
| „Nie znaleziono Pythona >= 3.12” mimo instalacji | Alias „python” ze Sklepu Microsoft (WindowsApps) jest pomijany. Zainstaluj Pythona przez WinGet i otwórz nowe okno (odświeżenie `PATH`). |
| Port 8000 lub 3000 zajęty | START wybierze kolejny wolny port i wypisze faktyczny adres. Obcy proces nie jest zatrzymywany. |
| Zapora Windows pyta o dostęp | Usługi słuchają tylko na `127.0.0.1`; dostęp sieciowy nie jest potrzebny — można odmówić. |
| Błąd 503/502 „Nie udało się pobrać wyników z NASA” | Brak sieci lub awaria NASA. Zapisane wcześniej wyniki i pobrane obrazy działają dalej; ponów wyszukiwanie później. |
| `npm ci` kończy się EPERM / EBUSY | Plik w `node_modules` blokuje działający proces lub antywirus. Uruchom `STOP.cmd`, zamknij `npm run dev` i ponów START. |
| Okno START zamyka się po błędzie zbyt szybko | Okno czeka na klawisz przy błędzie; pełne logi są w `logs\`. Podgląd: `LOGI.cmd`. |
| Ścieżka z polskimi znakami lub spacją | Obsługiwana — sprawdzone uruchomieniem z folderu ze spacją i katalogiem testowym „dane testowe ś”. |
| Budowanie frontendu kończy się błędem pobierania czcionki | `next build` pobiera pliki czcionek (`next/font/google`) — wymaga internetu tak jak instalacja zależności. Po zbudowaniu aplikacja działa bez połączenia z Google. Ponów START po przywróceniu sieci. |
| Brak miniatur bez sieci | Bez sieci działają tylko obrazy już zapisane w `data\images`; dla pozostałych karta pokazuje komunikat i przycisk „Ponów”. Pełnego trybu offline nie ma. |

## 10. Licencja i źródła

Zdjęcia i metadane pochodzą z NASA Image and Video Library (https://images.nasa.gov) i zachowują
oryginalne podpisy autorów. ScienceNet nie jest produktem NASA ani nie sugeruje partnerstwa.
