# ScienceNet — protokół odbioru

Stan na 2026-12-16. Wszystkie wyniki poniżej pochodzą z faktycznych uruchomień na tym komputerze
(Windows 11 Pro x64, Python 3.15.3, Node.js 26.15.0). Pełny zapis ostatniego przebiegu:
[wyniki/test-wynik.txt](wyniki/test-wynik.txt).

**Ostatni przebieg `TEST.cmd -Live`: kod wyjścia 0, 9/9 kontroli OK** — ruff, materiały, pytest 51/51,
migracje od zera, ESLint, tsc, build Next.js, Playwright 13/13, test na żywo z NASA 1/1.

Testy automatyczne używają **kontrolowanych odpowiedzi NASA** (podstawiony transport HTTPX w
[backend/tests/fakes.py](../backend/tests/fakes.py), serwer [backend/tests/e2e_server.py](../backend/tests/e2e_server.py)
dla Playwright), osobnej bazy tymczasowej i osobnego katalogu plików. W aplikacji użytkowej nie ma żadnych atrap:
`e2e_server.py` jest uruchamiany wyłącznie przez Playwright, na portach 8100/3100.

## 1. Testy T01–T09

| Test | Wymaganie (skrót) | Gdzie w kodzie testów | Polecenie | Oczekiwany wynik | Uzyskany wynik | Status |
|---|---|---|---|---|---|---|
| **T01** | Pusta baza: „Mars” → `source=nasa` + zapis; „  MARS  ” → `source=database`, ta sama kolejność, 0 dodatkowych `/search` | [test_search.py](../backend/tests/test_search.py) `test_t01_first_search_from_nasa_then_database`, `test_t01_result_fields_and_local_image_urls` | `TEST.cmd` (pytest) | licznik wywołań klienta HTTP `fake.calls["search"]` = 1 po obu zapytaniach; ten sam `cached_at`; identyczna lista `nasa_id`; wiersze w `search_pages`, `images`, `search_page_items` | zgodnie z oczekiwaniem; w demonstracji potwierdzone logami `[NASA]` → `[DB]` ([wyniki/log-demo.txt](wyniki/log-demo.txt)) | ✅ ZALICZONY |
| **T02** | Restart z tą samą bazą, NASA wyłączona: stara strona działa, nowa fraza → zrozumiały błąd bez utraty danych | `test_t02_restart_offline_keeps_saved_pages` | `TEST.cmd` | stara strona 200 `database`; nowa fraza 503 `nasa_unavailable` (po 1 próbie + 2 ponowieniach) z komunikatem „Zapisane wcześniej wyniki nadal działają”; liczba zdjęć i stron bez zmian | zgodnie z oczekiwaniem | ✅ ZALICZONY |
| **T03** | Odrębne klucze (strona, filtr, rozmiar); brak duplikatów `nasa_id`; równoczesne żądania; wygasanie pustego wyniku; złe parametry; 429; 5xx; timeout; uszkodzona odpowiedź | `test_t03_*` (13 funkcji, część sparametryzowana) + `test_normalization_and_keys`, `test_variants_independent_of_order_and_host_checked`, `test_parse_search_optional_fields_missing`, `test_retry_after_parsing` | `TEST.cmd` | 5 różnych kluczy (strona, rozmiar, lata) = 5 pobrań, powtórki z bazy; strony 1 i 2 współdzielą 12 zdjęć → 36 unikalnych `nasa_id`, 0 duplikatów; 6 równoczesnych identycznych = 1 pobranie (1×`nasa`, 5×`database`, ta sama kolejność); pusty wynik po 15 min (przesunięty zegar) pobierany ponownie, dodatni nie wygasa; 422 bez kontaktu z NASA; 429 z krótkim Retry-After ponowione, z długim → 503 bez zapisu; 5xx i timeout ponowione, potem 502/503 bez zapisu; zły JSON/struktura → 502 bez zapisu | zgodnie z oczekiwaniem | ✅ ZALICZONY |
| **T04** | CRUD przez API i osobno w interfejsie; odświeżenie po zapisie i edycji; 404 po usunięciu; dane NASA zostają; anulowanie usuwania | API: [test_entries.py](../backend/tests/test_entries.py) `test_t04_crud_full_cycle`, `test_t04_persistence_after_restart`, `test_t04_nonexistent_image_and_validation`, `test_t04_image_cannot_be_deleted_while_referenced`; UI: [e2e/crud.spec.ts](../frontend/e2e/crud.spec.ts) (2 testy) | `TEST.cmd` | 201 / 200 / 200 / 204 / 404; 422 dla nieistniejącego zdjęcia i błędnych pól; po restarcie wpis istnieje; zdjęcie i strona wyników zostają po usunięciu wpisu; w UI: zapis → odświeżenie → edycja → odświeżenie → „Anuluj” w oknie potwierdzenia (wpis zostaje) → „Usuń” (znika z listy, 404 w API) | zgodnie z oczekiwaniem | ✅ ZALICZONY |
| **T05** | Wolne źródło: pierwsze bajty przed końcem pobierania (prawdziwy serwer HTTP + klient strumieniowy); drugie żądanie z dysku; brak pliku po przerwaniu; odrzucenie niedozwolonego hosta | [test_images.py](../backend/tests/test_images.py) `test_t05_*` (10 testów; 3 na prawdziwym Uvicorn w wątku) | `TEST.cmd` | pierwsze bajty odebrane, gdy źródło jest wstrzymane (bramka); drugie żądanie `X-ScienceNet-Image-Source: disk` i 0 żądań do NASA; po rozłączeniu klienta / błędzie źródła brak pliku i brak `.part`, odpowiedź źródłowa zamknięta; host spoza listy, złe przekierowanie, zły typ i za duży plik odrzucone; równoczesne żądania = 1 pobranie | zgodnie z oczekiwaniem | ✅ ZALICZONY |
| **T06** | Playwright + ruch sieciowy: odległa karta nie pobiera obrazu przed zbliżeniem; wolna miniatura nie blokuje innych przy limicie 4; kolejka przy limicie 1; błąd grafiki i „Ponów”; szybka zmiana zapytania | [e2e/lazy-loading.spec.ts](../frontend/e2e/lazy-loading.spec.ts) (5 testów) | `TEST.cmd` | brak żądania `/content` dla ostatniej karty przed przewinięciem, jest po przewinięciu; przy limicie 4 pozostałe karty `loaded`, gdy wolna wciąż `loading`; przy limicie 1 nigdy > 1 aktywnego pobrania; błąd → komunikat + „Ponów” → poprawne załadowanie; stara odpowiedź nie pojawia się po zmianie frazy (żądanie anulowane) | zgodnie z oczekiwaniem | ✅ ZALICZONY |
| **T07** | Playwright: brak nawigacji typu `document` przy wyszukiwaniu, szczegółach, powrocie i CRUD; historia; widok mobilny i komputerowy; błędy konsoli; klawiatura | [e2e/spa.spec.ts](../frontend/e2e/spa.spec.ts) (6 testów: SPA, bezpośredni URL + przewijanie, klawiatura, stany błędów, układ 390 i 1440 px) | `TEST.cmd` | 1 nawigacja `document` (wejście), dalej 0 — także przy ponownym zatwierdzeniu tej samej frazy (które trafia do FastAPI); Wstecz/Dalej odtwarzają frazę, stronę i pozycję przewijania; 0 błędów konsoli; brak poziomego przewijania i uciętych tytułów przy 390/1440 px; skip link, formularz, karta i szczegóły obsługiwane klawiaturą | zgodnie z oczekiwaniem | ✅ ZALICZONY |
| **T08** | pytest, lint Pythona, lint frontendu, typy, build produkcyjny, E2E; START, ponowny start, STOP, TEST, ponowne uruchomienie; migracje od zera; każdy naprawiony błąd zweryfikowany powtórnie | [scripts/test.ps1](../scripts/test.ps1), [scripts/start.ps1](../scripts/start.ps1), [scripts/stop.ps1](../scripts/stop.ps1) | `TEST.cmd`; ręcznie `START.cmd`, `START.cmd` (drugi raz), `STOP.cmd`, `STOP.cmd` | wszystkie kontrole OK, kod 0; drugi START nie dubluje procesów; STOP zatrzymuje tylko własne procesy; migracje upgrade/downgrade/upgrade/check na pustej bazie | patrz sekcja 3 | ✅ ZALICZONY |
| **T09** | Próba na żywo z odrębną bazą demonstracyjną: data, parametry, źródła, `nasa_id`, wynik miniatury | [test_live.py](../backend/tests/test_live.py) (baza tymczasowa) + demonstracja `START.cmd -Demo` | `TEST.cmd -Live` | prawdziwa odpowiedź NASA, potem odczyt z bazy, miniatura 200 `image/jpeg` | [wyniki/test_na_zywo.json](wyniki/test_na_zywo.json): 2026-12-16, `q=Mars`, `page=1`, `page_size=24`; „Mars” → `nasa`, `total_hits=26917`, 24 pozycje; „  MARS  ” → `database`, 0 dodatkowych `/search`; `nasa_id` NHQ201905310045 („Mars Celebration”); miniatura 200 `image/jpeg` 33 328 B ze strumienia NASA, drugie żądanie z dysku | ✅ ZALICZONY |

Ponowienie próby na żywo (np. gdy NASA jest chwilowo niedostępna): `TEST.cmd -Live`
albo `cd backend` i `..\.venv\Scripts\python -m pytest -m live -q`. Test nie dotyka bazy użytkownika.

## 2. Wymagania funkcjonalne → miejsce realizacji

| Wymaganie | Realizacja | Weryfikacja |
|---|---|---|
| A. pusta baza → pierwsze wyszukanie z NASA, jeden algorytm, brak flagi „pierwsze uruchomienie” | `SearchService.search` ([search_service.py](../backend/app/services/search_service.py)) | T01 |
| B. normalizacja, jednoznaczny klucz, walidacja przed NASA | `normalize_query`, `build_params`, `SearchParams.cache_key` | T01, T03 |
| C. osobne tabele zdjęć / stron / pozycji, `total_hits`, data, kompletność | [models.py](../backend/app/models.py), [0001_initial.py](../backend/alembic/versions/0001_initial.py) | T01, T03, migracje |
| D. odtworzenie z bazy w oryginalnej kolejności, zero żądań do NASA, `no-store` | `_load`, `Cache-Control: no-store`, `fetch(..., {cache: "no-store"})` | T01, T02, T07 |
| E. pobranie tylko potrzebnej strony, zapis atomowy, deduplikacja, blokada + ponowne sprawdzenie | `_store`, `_KeyLocks` | T03 |
| F. pusty wynik 15 min; błędy nie zapisywane; limity czasu; ponowienia; Retry-After | `expires_at`, [client.py](../backend/app/nasa/client.py) `_get_json` | T03 |
| G. `items, total_hits, page, page_size, source, cached_at`; etykiety źródła w UI; osobne logi | `SearchResponse`, [SearchView.tsx](../frontend/components/SearchView.tsx), logi `[DB]`/`[NASA]`/`[OBRAZ]` | T01, zrzuty 02–03, log-demo |
| Warianty obrazów bez stałej kolejności, bez `/asset` dla każdej karty | [parsing.py](../backend/app/nasa/parsing.py) `extract_variants`, `pick_variant` | T03 (`test_variants_…`), T05 (`…missing_variants_use_asset_endpoint`) |
| Strumieniowanie + `.part` + atomowa publikacja + FileResponse; limit, hosty, przekierowania, typ | [image_service.py](../backend/app/services/image_service.py), `NasaClient.open_image` | T05 |
| Lazy loading, kolejka 4/1, szkielet, „Ponów”, anulowanie | [LazyImage.tsx](../frontend/components/LazyImage.tsx), [imageQueue.ts](../frontend/lib/imageQueue.ts) | T06 |
| Bez sieci: zapisane wyniki i obrazy z dysku, komunikat dla brakujących | `find_cached`, obsługa błędu w `LazyImage` | T02, T05 (`…offline_serves_cached_files_only`) |
| CRUD z UI i API, 201/200/204/404/422, restart, nieistniejące zdjęcie | [routes.py](../backend/app/api/routes.py), [repositories/entries.py](../backend/app/repositories/entries.py), komponenty `EntryForm`, `EntryView`, `LibraryView`, `NewEntryView` | T04 |
| Wpis nie usuwa zdjęcia ani wyników | FK `RESTRICT`, `entry_tags` CASCADE | T04 |
| SPA, stan w URL, Wstecz/Dalej, przewijanie, klawiatura, 390/1440 px | `next/link`, [scrollMemory.ts](../frontend/lib/scrollMemory.ts), [navigation.ts](../frontend/lib/navigation.ts), [globals.css](../frontend/app/globals.css) | T07, zrzuty |
| Opisy zewnętrzne jako tekst | React renderuje tekst (brak `dangerouslySetInnerHTML` w projekcie) | przegląd kodu, T07 (długie tytuły) |
| `/health`, `/docs`, migracja, FK, indeksy, unikalność | [main.py](../backend/app/main.py), migracja 0001 | `test_health_and_openapi`, migracje od zera |
| START/STOP/TEST, porty, tylko 127.0.0.1 | [scripts/](../scripts/) | sekcja 3 |

## 3. Uruchamianie z Windows (T08 — część ręczna)

| Próba | Wynik |
|---|---|
| `START.cmd` dwuklikiem / z innego katalogu (`cmd /c "…\START.cmd"` z `C:\`) | API i portal gotowe, przeglądarka otwarta, adresy wypisane; `run\state.json` z PID-ami |
| Ponowny `START.cmd` przy działającej aplikacji | „ScienceNet już działa” — otwarcie przeglądarki, **bez nowych procesów** (liczba procesów bez zmian) |
| `STOP.cmd` | zatrzymane drzewo procesów backendu i frontendu; porty 8000 i 3000 wolne |
| `STOP.cmd` drugi raz | „Brak zapisanych procesów ScienceNet (nic do zatrzymania)”, kod 0 |
| Port 8000 zajęty przez obcy proces | START wybrał 8001, dostosował CORS i adres API; **obcy proces nie został zatrzymany** |
| `START.cmd` z wyjściem przekierowanym do potoku | kończy się po ok. 3 s (usługi nie dziedziczą uchwytu potoku) |
| `START.cmd -Demo` | nowa baza `data\demo-RRRRMMDD-GGMMSS`; baza `data\sciencenet.db` nietknięta |
| `TEST.cmd` dwa razy pod rząd + `TEST.cmd -Live` | kod 0 za każdym razem |
| Migracje od zera (w katalogu tymczasowym z „ś” w nazwie) | `upgrade head` → `downgrade base` → `upgrade head` → `alembic check` bez różnic |
| Rozpakowana kopia ZIP w folderze ze spacją | patrz sekcja 6 |

## 4. Zrzuty działającego interfejsu

Wykonane 2026-12-16 w Chromium na **osobnej bazie demonstracyjnej** (`START.cmd -Demo`), z prawdziwymi danymi
NASA. Nie zawierają danych prywatnych.

| Widok | 1440 px | 390 px |
|---|---|---|
| Start (bez wyszukiwania w tle) | ![](zrzuty/01-start-1440.png) | — |
| Pierwsze wyszukanie „Mars” — **Źródło wyników — NASA API** | ![](zrzuty/02-wyniki-nasa-1440.png) | — |
| Powtórka „  MARS ” — **Źródło wyników — lokalna baza** (4 ms) | ![](zrzuty/03-wyniki-baza-1440.png) | ![](zrzuty/10-wyniki-390.png) |
| Galeria na telefonie | — | ![](zrzuty/10b-galeria-390.png) |
| Szczegóły zdjęcia (podgląd `medium`, opis jako tekst, link do NASA) | ![](zrzuty/04-szczegoly-1440.png) | ![](zrzuty/11-szczegoly-390.png) |
| Formularz — walidacja wymaganego tytułu | ![](zrzuty/05-formularz-walidacja-1440.png) | — |
| Formularz — wypełniony | ![](zrzuty/06-formularz-1440.png) | — |
| Wpis zapisany (daty utworzenia i modyfikacji, metadane źródłowe) | ![](zrzuty/07-wpis-1440.png) | — |
| Biblioteka z filtrem tagów | ![](zrzuty/08-biblioteka-1440.png) | ![](zrzuty/12-biblioteka-390.png) |
| Swagger UI | ![](zrzuty/09-swagger-1440.png) | — |

Pomiar przy 390 px: szerokość przewijania dokumentu = szerokość okna (0 px poziomego przewijania).

## 5. Przypadki nieuruchomione i nieudane

### Nieuruchomione (świadomie, z podaniem powodu)

| Przypadek | Powód | Co zrobiono zamiast |
|---|---|---|
| Otwarcie `ScienceNet.drawio` w aplikacji draw.io | draw.io (desktop ani rozszerzenie VS Code) nie jest zainstalowane; program opcjonalny | kontrola XML, unikalności `id` i odwołań `source`/`target`/`parent` (`sprawdz_materialy.py`) |
| Otwarcie `proces-wyszukiwania.bpmn` w Bizagi Modeler | Bizagi nie jest zainstalowany (wymaga rejestracji) | walidacja `bpmn-moddle` (0 ostrzeżeń) i render `bpmn-js` w Chromium (0 ostrzeżeń, 59 elementów) — podgląd [materialy/proces-wyszukiwania-podglad.png](materialy/proces-wyszukiwania-podglad.png) |
| Import CSV do Jira i Asany, umieszczenie mapy w Miro | wymaga kont w usługach zewnętrznych; zgodnie z zasadami nie zakładano kont i nie wysyłano danych | pliki przygotowane do importu, kontrola UTF-8 i liczby kolumn, instrukcja mapowania w [NARZEDZIA.md](NARZEDZIA.md) |
| Testy w innych przeglądarkach niż Chromium | poza zakresem; zainstalowano tylko Chromium dla Playwright | — |
| Instalacja na „czystym” drugim komputerze | brak drugiej maszyny | uruchomienie z rozpakowanego ZIP w osobnym folderze ze spacją (sekcja 6) |

### Nieudane

W ostatnich przebiegach: **brak**. Błędy wykryte w trakcie pracy (każdy naprawiony u przyczyny
i zweryfikowany ponownym przebiegiem testów):

| Błąd | Przyczyna | Naprawa | Weryfikacja |
|---|---|---|---|
| T05: pierwsze bajty nie docierały przed końcem pobierania | `aiter_bytes(64 KiB)` buforował porcje | `aiter_bytes()` bez rozmiaru — porcje przekazywane od razu | `test_t05_first_bytes_arrive_before_download_finishes` |
| Możliwy wyciek pliku `.part`/połączenia, gdy strumień nie wystartował | sprzątanie tylko w generatorze | `ClosingStreamingResponse` + idempotentne `cleanup()` | `test_t05_client_disconnect_…`, `…upstream_failure_…` |
| `START.cmd` zawieszał się przy przekierowanym wyjściu | usługi dziedziczyły uchwyt potoku | start przez ShellExecute + przekierowanie `cmd` do plików | ponowna próba z potokiem: koniec po 3 s |
| Szybka zmiana frazy nadpisywała wpisywany tekst | synchronizacja pola z URL dla własnych zmian adresu | synchronizacja tylko dla nawigacji zewnętrznej | `szybka zmiana frazy…` (T06) |
| Po powrocie ze szczegółów lista wracała na górę | pozycja zapisywana jako 0 w chwili zmiany trasy | zapis i zamrożenie pozycji przy kliknięciu linku | `bezpośrednie otwarcie adresu … przywrócenie pozycji przewijania` (T07) |
| Zagnieżdżony przycisk „Ponów” w linku karty (dostępność) | `<button>` wewnątrz `<a>` | karta z „rozciągniętym” linkiem, przycisk poza linkiem | T06 (błąd grafiki), T07 (klawiatura) |
| Niestabilne testy (limit 4, szybka zmiana frazy, zamknięcie źródła) | zależność od czasu i współdzielonej bazy E2E | jawne oczekiwanie na stan, unikalne frazy | 2 kolejne przebiegi TEST.cmd + przebieg `-Live` bez błędów |

## 6. Archiwum ZIP i uruchomienie z rozpakowanej kopii

`ScienceNet.zip` (w katalogu projektu) zawiera katalog `ScienceNet/` ze **121 plikami**: źródła backendu i frontendu,
`package-lock.json` i przypięte `requirements*.txt`, skrypty, pliki `.cmd`, `.vscode/`, dokumentację, zrzuty, wyniki
i materiały. Lista plików pochodzi z `git ls-files` z regułami `.gitignore` i jest dodatkowo sprawdzana w skrypcie
budującym. **Nie ma w nim**: `.git`, `.env`, `data/` (bazy, obrazy, bazy demo), `run/`, `logs/`, `.venv/`,
`node_modules/`, `.next/`, `.next-test/`, `test-results/`, `playwright-report/`, `__pycache__`, pamięci podręcznych.
`zipfile.testzip()`: brak uszkodzonych wpisów.

Próba z 2026-12-16: archiwum rozpakowane (`Expand-Archive`) do `%TEMP%\Odbiór ScienceNet z ZIP\` (spacja
i polski znak w nazwie), polecenia wywoływane z `C:\`, **przy działającej głównej instancji** na 8000/3000:

| Krok w kopii | Wynik |
|---|---|
| `TEST.cmd` na świeżej kopii (tworzy własne `.venv`, `npm ci`) | kod 0 w 93 s: ruff, materiały, pytest 51/51, migracje od zera, ESLint, tsc, build, Playwright 13/13 |
| `START.cmd` | porty 8000/3000 zajęte → API **8001**, portal **3001**; CORS `Access-Control-Allow-Origin: http://127.0.0.1:3001`; własna baza `…\ScienceNet\data\sciencenet.db` w kopii |
| `GET /api/search?q=hubble`, potem `?q= HUBBLE ` | `x-sciencenet-source: nasa`, potem `database` (prawdziwe API NASA, baza kopii) |
| `START.cmd` drugi raz | „ScienceNet już działa” — liczba procesów kopii bez zmian (4 → 4) |
| `STOP.cmd`, potem `STOP.cmd` drugi raz | zatrzymane procesy kopii (porty 8001/3001 wolne), potem „nic do zatrzymania”, kod 0 |
| Główna instancja po teście kopii | `/health` = `ok`, portal 200 — **nienaruszona** |

Po próbie zadanie SN-20 oznaczono w `jira.csv` / `asana.csv` jako wykonane i zbudowano archiwum ponownie;
końcowe archiwum różni się od sprawdzonego wyłącznie plikami dokumentacji (`jira.csv`, `asana.csv`, `ODBIOR.md`,
`STATUS.md`) — porównanie skrótów SHA-256 wszystkich plików obu archiwów.
