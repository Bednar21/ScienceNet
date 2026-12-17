# ScienceNet — architektura

Dokument opisuje faktyczną implementację (stan z 2026-12-16). Diagramy edytowalne:
[materialy/ScienceNet.drawio](materialy/ScienceNet.drawio) (architektura, ERD, sekwencje) i
[materialy/proces-wyszukiwania.bpmn](materialy/proces-wyszukiwania.bpmn) (proces BPMN).

## 1. Widok ogólny

```
 Przeglądarka (SPA)              Next.js 16 (App Router)          FastAPI (1 proces Uvicorn)            NASA
 ┌──────────────────┐  HTML/RSC  ┌────────────────────┐            ┌────────────────────────────┐      ┌──────────────────────┐
 │ komponenty React │◄──────────►│ serwer stron :3000 │            │ :8000  routes.py           │ HTTPS│ images-api.nasa.gov  │
 │ (use client)     │            └────────────────────┘            │  ├─ search_service ────────┼─────►│  /search, /asset     │
 │                  │   fetch JSON (CORS, no-store)                │  ├─ image_service ─────────┼─────►│ images-assets.nasa.gov│
 │                  │─────────────────────────────────────────────►│  ├─ repositories (CRUD)    │      └──────────────────────┘
 │ <img src=/api/…> │◄──── bajty obrazu (plik lub strumień) ───────│  └─ SQLite + data/images   │
 └──────────────────┘                                              └────────────────────────────┘
```

- **Next.js** renderuje tylko widoki (App Router, komponenty klienckie dla interakcji). Nie zawiera
  logiki biznesowej ani tras API — dane pobiera przeglądarka bezpośrednio z FastAPI przez typowanego
  klienta [frontend/lib/api.ts](../frontend/lib/api.ts). Adres API jest przekazywany w czasie działania
  (`SCIENCENET_API_BASE`), więc zmiana portu nie wymaga przebudowy.
- **FastAPI** odpowiada za dane i logikę. Warstwy są rozdzielone:

| Warstwa | Plik | Odpowiedzialność |
|---|---|---|
| Trasy | [backend/app/api/routes.py](../backend/app/api/routes.py) | HTTP, parametry, kody odpowiedzi, nagłówki |
| Walidacja | [backend/app/schemas.py](../backend/app/schemas.py) | modele Pydantic wejścia/wyjścia, limity długości, tagi |
| Model i baza | [backend/app/models.py](../backend/app/models.py), [db.py](../backend/app/db.py) | SQLAlchemy 2 (async), klucze obce, ograniczenia, WAL |
| Dostęp do danych | [backend/app/repositories/](../backend/app/repositories/) | CRUD wpisów, lista zdjęć, tagi |
| Logika wyszukiwania | [backend/app/services/search_service.py](../backend/app/services/search_service.py) | normalizacja, klucz, „najpierw SQLite”, blokady, zapis atomowy |
| Pliki obrazów | [backend/app/services/image_service.py](../backend/app/services/image_service.py) | strumieniowanie, `.part` → atomowa publikacja, FileResponse |
| Klient NASA | [backend/app/nasa/client.py](../backend/app/nasa/client.py), [parsing.py](../backend/app/nasa/parsing.py) | HTTPX async, limity czasu, ponowienia, Retry-After, kontrola hostów |
| Błędy | [backend/app/errors.py](../backend/app/errors.py) | jednolity format `{detail, code, errors}` po polsku |
| Migracje | [backend/alembic/versions/0001_initial.py](../backend/alembic/versions/0001_initial.py) | schemat początkowy |

## 2. Najważniejsze decyzje (krótko)

| Decyzja | Uzasadnienie |
|---|---|
| SQLite w pliku + WAL, `foreign_keys=ON`, `busy_timeout` | jeden użytkownik lokalny, zero instalacji serwera bazy; WAL pozwala czytać podczas zapisu |
| Jeden proces Uvicorn | blokady per klucz (`asyncio.Lock`) działają w obrębie procesu — wystarcza w wariancie lokalnym |
| SQLAlchemy async + aiosqlite, HTTPX async, AnyIO do plików | żadna operacja I/O nie blokuje pętli zdarzeń; `os.replace` i usuwanie plików przez `anyio.to_thread` |
| Osobne tabele zdjęć, stron wyników i pozycji | deduplikacja `nasa_id`, odtworzenie oryginalnej kolejności, flaga kompletności strony |
| Brak globalnej flagi „pierwsze uruchomienie” | pusta baza = brak strony dla klucza; ten sam algorytm dla każdego zapytania |
| Dodatnie wyniki nie wygasają, puste — po 15 min | zgodnie z wymaganiem: powtórka zawsze z bazy (dowód działania SQLite) |
| Obrazy przez własny endpoint, nie bezpośrednio z NASA | kontrola hostów, limit rozmiaru, pamięć na dysku, działanie bez sieci dla pobranych plików |
| `images.unoptimized` w Next.js | brak podwójnego pobierania przez optymalizator obrazów; jedno żądanie na obraz |
| Własna kolejka miniatur (limit 4 / 1) zamiast samego `loading="lazy"` | przeglądarka nie gwarantuje limitu równoległości; kolejka daje deterministyczny pokaz „po jednym” |
| Wpis biblioteki odwołuje się do zdjęcia (`RESTRICT`) | usunięcie wpisu nie usuwa zdjęcia ani wyników; zdjęcia używanego przez wpis nie da się usunąć |

## 3. Model danych

```
images (1) ──< search_page_items >── (1) search_pages          images (1) ──< entries (1) ──< entry_tags >── (1) tags
```

| Tabela | Kolumny (najważniejsze) | Ograniczenia i indeksy |
|---|---|---|
| `images` | `id`, `nasa_id`, `title`, `description`, `date_created`, `center`, `keywords` (JSON), `photographer`, `secondary_creator`, `location`, `variants` (JSON: nazwa → adres HTTPS), `first_seen_at`, `updated_at` | `nasa_id` UNIQUE |
| `search_pages` | `id`, `cache_key`, `query`, `media_type`, `year_start`, `year_end`, `page`, `page_size`, `total_hits`, `item_count`, `skipped_count`, `is_complete`, `fetched_at`, `expires_at` | `cache_key` UNIQUE; indeks `query`; CHECK `page ≥ 1`, `1 ≤ page_size ≤ 50`, `total_hits ≥ 0` |
| `search_page_items` | `search_page_id`, `position`, `image_id` | PK (`search_page_id`, `position`); UNIQUE (`search_page_id`, `image_id`); FK → `search_pages` ON DELETE CASCADE; FK → `images` ON DELETE RESTRICT; CHECK `position ≥ 0` |
| `entries` | `id`, `title`, `description`, `note`, `image_id`, `created_at`, `updated_at` | FK → `images` ON DELETE RESTRICT; indeksy `title`, `image_id` |
| `tags` | `id`, `name` | `name` UNIQUE |
| `entry_tags` | `entry_id`, `tag_id` | PK złożony; FK ON DELETE CASCADE (usunięcie wpisu usuwa tylko powiązania) |

Czasy są zapisywane w UTC (`UTCDateTime`), interfejs pokazuje je w strefie przeglądarki.
Nieużywane tagi są usuwane po edycji lub usunięciu wpisu.

**Klucz strony wyników** — jednoznaczny, z wersją formatu, znormalizowaną frazą (zakodowaną), typem mediów,
filtrami lat, numerem i rozmiarem strony, np.:
`v1|q=mars|media=image|ys=|ye=|page=1|size=24`

## 4. Algorytm wyszukiwania (reguły A–G)

[search_service.py](../backend/app/services/search_service.py), metoda `SearchService.search`:

1. **Walidacja przed NASA** (`build_params`): fraza po normalizacji (obcięcie spacji, scalenie białych znaków,
   małe litery) nie może być pusta; lata 1900…bieżący+1; `year_start ≤ year_end`; `page ≥ 1`; `1 ≤ page_size ≤ 50`;
   `page × page_size ≤ 10000` (limit NASA). Błąd → 422, zero żądań do NASA.
2. **Odczyt z bazy** po kluczu: tylko strona `is_complete=1` i niewygasła (`expires_at` puste lub w przyszłości).
   Jest → odtworzenie w kolejności `position`, `source="database"`, log `[DB] odczyt strony z SQLite`.
3. **Blokada klucza** (`_KeyLocks`) i **ponowne sprawdzenie bazy** — równoczesne identyczne zapytania czekają
   na jedno pobranie; drugie znajduje już zapisaną stronę.
4. **Pobranie z NASA** wyłącznie potrzebnej strony (`/search?q=…&media_type=image&page=…&page_size=…`),
   **bez otwartej transakcji**. Limity czasu (15 s odpowiedź, 5 s połączenie), maks. 2 ponowienia tylko dla
   błędów transportu, 429 i 5xx, z odczekaniem `Retry-After` (do 10 s; dłuższe → natychmiastowy błąd 503
   z nagłówkiem `Retry-After`). Niepoprawny JSON lub struktura → błąd bez ponowień.
5. **Zapis atomowy** w jednej transakcji: usunięcie wygasłej strony o tym kluczu, upsert zdjęć po `nasa_id`
   (`INSERT … ON CONFLICT DO UPDATE … RETURNING id`), pozycje strony, `is_complete=1`. Niepoprawne elementy
   i duplikaty w obrębie strony są pomijane i liczone w `skipped_count`. Pusty poprawny wynik dostaje
   `expires_at = teraz + 15 min`.
6. **Błędy NASA nigdy nie są zapisywane** jako „brak wyników”. Odpowiedź: 503 (`nasa_unavailable`,
   `nasa_rate_limited`) lub 502 (`nasa_server_error`, `nasa_bad_response`, `nasa_rejected`) z komunikatem
   „Zapisane wcześniej wyniki nadal działają”.
7. **Odpowiedź**: `items`, `total_hits`, `page`, `page_size`, `total_pages`, `source` (`nasa`/`database`),
   `cached_at` (czas pobrania z NASA). Nagłówki `X-ScienceNet-Source` i `Cache-Control: no-store`.

Źródło jest wyznaczane wyłącznie przez to, skąd faktycznie pochodzą dane — nie ma liczników kliknięć.

### Logi (osobno dla trzech zdarzeń)

Rzeczywisty fragment z demonstracji ([wyniki/log-demo.txt](wyniki/log-demo.txt)):

```
16:56:21,345 sciencenet.search: [DB] odczyt: brak kompletnej strony key=v1|q=mars|media=image|ys=|ye=|page=1|size=24
16:56:21,348 sciencenet.search: [NASA] brak strony w bazie -> wyjście do NASA /search key=v1|q=mars|…
16:56:21,761 sciencenet.nasa:   [NASA] GET https://images-api.nasa.gov/search?q=mars&media_type=image&page=1&page_size=24 -> HTTP 200 (412 ms, próba 1)
16:56:21,820 sciencenet.search: [DB] zapisano atomowo stronę: 24 zdjęć (pominięto 0), total_hits=26917
16:56:21,887 sciencenet.images: [OBRAZ] pobieranie pliku z NASA (strumień): id=1 wariant=thumb(thumb) https://images-assets.nasa.gov/…~thumb.jpg
16:56:21,993 sciencenet.images: [OBRAZ] zapisano atomowo na dysku: 00000001-thumb.jpg (33328 B)
16:56:28,579 sciencenet.images: [OBRAZ] z dysku (bez NASA): id=1 wariant=thumb plik=00000001-thumb.jpg
16:56:45,916 sciencenet.search: [DB] odczyt strony z SQLite: 24 pozycji, pobrana 2026-12-16T15:56:21… key=v1|q=mars|…
```

## 5. Obrazy: warianty, strumieniowanie, pamięć na dysku

**Warianty.** Odpowiedź `/search` zawiera w `links` adresy wariantów (`~thumb`, `~small`, `~medium`, `~large`,
`~orig`) w zmiennej kolejności. Parser rozpoznaje je po nazwie pliku, nie po pozycji, i zapisuje w `images.variants`
— dzięki temu galeria nie potrzebuje dodatkowego zapytania `/asset` dla każdej karty. Wybór:

- miniatura (`variant=thumb`): `thumb` → `small` → link `rel=preview` → `medium`,
- podgląd (`variant=preview`): `medium` → `large` → `small` → `thumb` → `preview`.

Gdy w danych wyszukiwania nie ma żadnego pasującego wariantu, serwer raz pyta `/asset/{nasa_id}` i zapisuje
wynik. **Jeżeli dostępny jest tylko jeden wariant** (np. wyłącznie `~thumb`), jest on użyty zarówno jako
miniatura, jak i podgląd; widok szczegółów pokazuje, który wariant faktycznie wyświetlono
(„Wariant podglądu: medium (miniatura: thumb)”).

**Bezpieczeństwo adresów.** Klient wysyła wyłącznie `id` zdjęcia z bazy i nazwę wariantu (`thumb`/`preview`).
Adres źródłowy pochodzi z zapisanych danych NASA, musi być HTTPS na dokładnie dozwolonym hoście
(`images-assets.nasa.gov`; adresy `http://` z `/asset` są podnoszone do `https://` tylko dla tego hosta),
bez danych logowania i niestandardowych portów. Przekierowania są śledzone ręcznie (maks. 3) i każde jest
sprawdzane tak samo. Dozwolone typy: JPEG, PNG, GIF, WebP; limit 25 MiB (nagłówek `Content-Length` i licznik
bajtów w trakcie). Nazwa pliku na dysku jest budowana z `id` i wariantu (`00000012-thumb.jpg`) — nigdy z danych
klienta.

**Przepływ żądania `GET /api/images/{id}/content?variant=thumb`:**

1. Plik jest na dysku → `FileResponse` (nagłówek `X-ScienceNet-Image-Source: disk`), bez kontaktu z NASA.
2. Brak pliku → blokada dla pliku (inne żądanie tego samego pliku czeka maks. 20 s), ponowne sprawdzenie dysku.
3. Otwarcie strumienia HTTPX i `StreamingResponse` (`X-ScienceNet-Image-Source: nasa-stream`): każda porcja
   z NASA jest od razu wysyłana do przeglądarki **i** dopisywana do pliku `.part`. Cały plik nigdy nie jest
   wczytywany do RAM.
4. Sukces (zgodna długość) → `os.replace(.part, plik docelowy)` — atomowa publikacja.
5. Błąd, przerwanie przez klienta lub anulowanie → zamknięcie odpowiedzi NASA, usunięcie `.part`, zwolnienie
   blokady (`ClosingStreamingResponse` + idempotentne `cleanup()`). Porzucone `.part` są czyszczone przy starcie.

## 6. Interfejs (SPA) i lazy loading

- Widoki: `/` (wyszukiwarka, paginacja), `/zdjecie/[id]` (szczegóły), `/biblioteka` (lista, wyszukiwanie, tagi),
  `/biblioteka/nowy`, `/biblioteka/[id]` (odczyt, edycja, usuwanie).
- Stan wyszukiwania jest w URL (`?q=mars&ys=1990&ye=2020&page=2`): bezpośrednie otwarcie, Wstecz/Dalej
  i odświeżenie odtwarzają widok. Nawigacja przez `next/link` i `router.push` — bez przeładowania dokumentu.
  Pozycja przewijania listy jest zapamiętywana przy kliknięciu w kartę i przywracana po powrocie.
- Każde zatwierdzenie formularza wykonuje nowe `fetch` z `cache: "no-store"` (także dla tej samej frazy),
  więc trafia do FastAPI — inaczej nie dałoby się pokazać odczytu z SQLite.
- Zmiana frazy przerywa poprzednie żądanie (`AbortController`), a klucz żądania chroni przed
  wyświetleniem spóźnionej, starej odpowiedzi.
- [LazyImage](../frontend/components/LazyImage.tsx): (1) **IntersectionObserver** z marginesem 200 px — `src`
  jest ustawiany dopiero, gdy karta zbliża się do ekranu; (2) **kolejka** [imageQueue.ts](../frontend/lib/imageQueue.ts)
  — maks. 4 równoległe miniatury (przełącznik „Równoległe miniatury”: 1, 2, 4, 8; zapamiętany w `localStorage`
  tylko jako preferencja); miejsce jest zwalniane po załadowaniu, błędzie i odmontowaniu; (3) `loading="lazy"`
  i `decoding="async"`. Karta ma zarezerwowane proporcje, szkielet ładowania, tekst alternatywny,
  komunikat błędu i przycisk „Ponów”. Każda karta pojawia się sama, gdy jej obraz jest gotowy.

## 7. Czym różnią się mechanizmy (często mylone)

| Mechanizm | Gdzie | Co przechowuje / robi | Kiedy działa |
|---|---|---|---|
| **Pamięć zapytań w SQLite** | `data/sciencenet.db`, tabele `search_pages` + `search_page_items` + `images` | kompletne strony wyników (metadane, kolejność, `total_hits`, czas pobrania) | powtórne wyszukanie tego samego klucza — zero żądań do NASA, także po restarcie |
| **Lokalne pliki obrazów** | `data/images/` | bajty miniatur i podglądów | drugie żądanie tego samego obrazu — `FileResponse` z dysku, także bez sieci |
| **Pamięć przeglądarki (HTTP cache)** | przeglądarka | obrazy (`Cache-Control: public, max-age=86400`); odpowiedzi wyszukiwarki **nie** (`no-store`) | ponowne wyświetlenie tej samej miniatury w tej samej przeglądarce |
| **SPA** | Next.js App Router + router klienta | zmiana widoku bez przeładowania dokumentu, stan w URL | każda nawigacja w portalu |
| **Asynchroniczność** | FastAPI/SQLAlchemy/HTTPX/AnyIO (`async/await`) | jeden proces obsługuje wiele żądań naraz, czekając na sieć i dysk bez blokowania | zawsze w backendzie; w frontendzie: `fetch`, kolejka |
| **Strumieniowanie HTTP** | `StreamingResponse` + `httpx.aiter_bytes()` | bajty pliku płyną porcjami NASA → serwer → przeglądarka, zanim całość dotrze | pierwsze pobranie obrazu |
| **Stopniowe dekodowanie obrazu** | przeglądarka | rysowanie częściowo pobranego obrazu (np. progresywny JPEG, przeplot PNG) | zależy od **formatu** pliku, nie od serwera — strumieniowanie tylko to umożliwia |
| **Lazy loading** | `LazyImage` (IntersectionObserver + kolejka + `loading="lazy"`) | decyzja, **kiedy** w ogóle zacząć pobierać obraz | dopiero gdy karta zbliża się do ekranu |

## 8. Endpointy

| Metoda i ścieżka | Parametry | Odpowiedzi |
|---|---|---|
| `GET /health` | — | 200 `{status, database, schema_revision, version}` |
| `GET /docs`, `GET /openapi.json` | — | Swagger UI, schemat OpenAPI |
| `GET /api/search` | `q`, `year_start`, `year_end`, `page` (≥1), `page_size` (1–50, domyślnie 24) | 200, 422, 502, 503 (+`Retry-After`) |
| `GET /api/images` | `q`, `limit` (≤100), `offset` | 200 — zdjęcia zapisane lokalnie (wybór zdjęcia we wpisie) |
| `GET /api/images/{id}` | — | 200, 404 |
| `GET /api/images/{id}/content` | `variant` = `thumb` \| `preview` | 200 (obraz), 404, 422, 502, 503 |
| `GET /api/images/{id}/translation` | `lang` = `pl` | 200 — opis NASA po polsku (`source`: `translator` \| `database`), 404 (brak zdjęcia / opisu), 422, 502, 503 (limit MyMemory, brak sieci, wyłączone) |
| `GET /api/entries` | `q` (tytuł/opis/notatka), `tag`, `limit`, `offset` | 200 `{items, total}` |
| `POST /api/entries` | JSON `{title, description?, note?, tags?, image_id}` | **201**, 422 (walidacja lub nieistniejące zdjęcie) |
| `GET /api/entries/{id}` | — | 200, 404 |
| `PATCH /api/entries/{id}` | JSON z dowolnym podzbiorem pól (także `image_id`) | 200, 404, 422 |
| `DELETE /api/entries/{id}` | — | **204**, 404 |
| `GET /api/tags` | — | 200 `[{name, count}]` |

CORS jest dozwolony wyłącznie dla adresu portalu (`http://127.0.0.1:<port>` i `http://localhost:<port>`).

## 9. Rzeczywiste przykłady odpowiedzi

Zebrane 2026-12-16 z działającej aplikacji na osobnej bazie demonstracyjnej (dane z prawdziwego API NASA).

`GET /health`
```json
{"status":"ok","database":"ok","schema_revision":"0002_translations","version":"1.0.0"}
```

`GET /api/search?q=mars` (powtórka — `x-sciencenet-source: database`, `cache-control: no-store`; pokazano 1 z 24 pozycji)
```json
{
  "query": "mars",
  "year_start": null,
  "year_end": null,
  "media_type": "image",
  "items": [
    {
      "id": 1,
      "nasa_id": "NHQ201905310045",
      "title": "Mars Celebration",
      "description": "The Mars celebration Friday, May 31, 2019, in Mars, Pennsylvania. NASA is in the small town to celebrate Mars exploration and share the agency’s excitement about landing astronauts on the Moon in five years. The celebration includes a weekend of Science, Technology, Engineering, Arts and Mathematics (STEAM) activities. Photo Credit: (NASA/Bill Ingalls)",
      "date_created": "2019-05-31T00:00:00Z",
      "center": "HQ",
      "keywords": ["Mars", "Mars Celebration", "Pennsylvania"],
      "photographer": "NASA/Bill Ingalls",
      "secondary_creator": null,
      "location": "Mars, PA, USA",
      "nasa_url": "https://images.nasa.gov/details/NHQ201905310045",
      "thumb_url": "/api/images/1/content?variant=thumb",
      "preview_url": "/api/images/1/content?variant=preview",
      "thumb_variant": "thumb",
      "preview_variant": "medium"
    }
  ],
  "total_hits": 26917,
  "page": 1,
  "page_size": 24,
  "total_pages": 417,
  "source": "database",
  "cached_at": "2026-12-16T15:56:21.761944Z"
}
```

`GET /api/images/2/content?variant=thumb` (drugie żądanie) — nagłówki:
```
content-type: image/jpeg
content-length: 39552
x-sciencenet-image-source: disk
```

`GET /api/search?q=%20%20&page=0` → **422**
```json
{"detail":"Niepoprawne dane wejściowe","code":"validation_error","errors":[{"field":"page","message":"Wartość jest za mała"}]}
```

`POST /api/entries` z `{"title":"","image_id":999}` → **422**
```json
{"detail":"Niepoprawne dane wejściowe","code":"validation_error","errors":[{"field":"title","message":"Tytuł jest wymagany"}]}
```

`GET /api/entries/9999` → **404**
```json
{"detail":"Nie znaleziono: wpis o id 9999","code":"not_found"}
```

`GET /api/tags`
```json
[{"name":"eksploracja","count":1},{"name":"mars","count":1},{"name":"referat","count":1}]
```

Błąd NASA (z testu T02, NASA wyłączona) → **503** `nasa_unavailable`, komunikat:
„Nie udało się pobrać wyników z NASA: Brak połączenia z NASA (ConnectError). Zapisane wcześniej wyniki nadal
działają — spróbuj ponownie za chwilę.”

## 10. Ograniczenia znane i świadome

- Blokady wyszukiwania i obrazów działają w obrębie jednego procesu API (wariant lokalny).
  Przy kilku procesach chroni nas nadal unikalność `cache_key` i `nasa_id` w bazie oraz atomowe `os.replace`.
- Brak pełnego trybu offline: bez sieci działają tylko zapisane strony i pobrane już obrazy.
- Wyszukiwanie lokalne w bibliotece to `LIKE` (bez wyszukiwania pełnotekstowego) — wystarcza dla jednego użytkownika.
- NASA nie zwraca więcej niż 10 000 wyników na zapytanie (`page × page_size ≤ 10000`) — portal to egzekwuje.
