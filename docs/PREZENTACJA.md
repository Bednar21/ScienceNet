# ScienceNet — scenariusz demonstracji (5 minut)

## Przygotowanie (przed zajęciami, ok. 2 minuty)

1. Dwuklik **`DEMO.cmd`** — start z **nową, pustą bazą demonstracyjną** `data\demo-RRRRMMDD-GGMMSS`.
   Baza użytkownika `data\sciencenet.db` nie jest używana ani zmieniana, więc pierwsze wyszukanie
   w niej nadal pozostaje „nowe”. (Jeśli aplikacja już działa ze zwykłą bazą, najpierw `STOP.cmd`.)
2. Dwuklik **`LOGI.cmd`** — drugie okno z logami na żywo: zielone `[DB]`, żółte `[NASA]`, niebieskie `[OBRAZ]`.
   Ustaw je obok przeglądarki.
3. W przeglądarce (http://127.0.0.1:3000) naciśnij **F12 → zakładka Network**, filtr **Fetch/XHR**.
   Opcja „Disable cache” niepotrzebna — wyszukiwarka i tak wysyła `Cache-Control: no-store`.
4. Nie wyszukuj niczego przed pokazem: pierwsze wyszukanie ma trafić do NASA na oczach prowadzącego.

## Scenariusz

| Czas | Kliknięcia | Oczekiwany efekt (co pokazać) |
|---|---|---|
| **0:00–0:30** | Pokaż stronę startową. | Wyszukiwarka, filtry lat, przykłady „Mars”, „Apollo 11”, „Hubble”, „Jupiter”, podpowiedź o angielskich frazach. W Network **brak** żądania `/api/search` — start niczego nie pobiera w tle. |
| **0:30–1:15** | Kliknij przykład **„Mars”**. | Plakietka **„Źródło wyników — NASA API”**, „Pobrano z NASA: <czas>”, ok. 26 917 trafień, czas API ~0,4–0,5 s. W logach kolejno: `[DB] odczyt: brak kompletnej strony` → `[NASA] GET https://images-api.nasa.gov/search?...` → `[DB] zapisano atomowo stronę: 24 zdjęć`. W Network: `search?q=Mars…`, nagłówek odpowiedzi `x-sciencenet-source: nasa`. |
| **1:15–1:45** | W polu frazy wpisz **`  MARS  `** (spacje, wielkie litery) i naciśnij **Enter**. | Plakietka **„Źródło wyników — lokalna baza”**, ta sama kolejność zdjęć, ten sam czas „Pobrano z NASA”, czas API kilka–kilkanaście ms. W logach **tylko** `[DB] odczyt strony z SQLite: 24 pozycji` — **żadnej linii `[NASA]`**. W Network nowe żądanie (dotarło do FastAPI), `x-sciencenet-source: database`. |
| **1:45–2:30** | W Network zmień filtr na **All** i wpisz `content`. Ustaw **„Równoległe miniatury: 1”**. Kliknij **„Następna →”** (strona 2). | Strona 2 to nowy klucz → jedno wyjście do NASA (`[NASA] …page=2`). Miniatury pobierają się **dosłownie po jednej** (w Network jedno żądanie `content?variant=thumb` naraz; w logach `[OBRAZ] pobieranie pliku z NASA (strumień)` → `zapisano atomowo na dysku`). Przewijaj powoli: żądania pojawiają się dopiero, gdy karta zbliża się do ekranu. Przywróć limit **4**. |
| **2:30–2:45** | Kliknij **„← Poprzednia”**, potem przycisk przeglądarki **Wstecz** i **Dalej**. | Bez przeładowania strony (w Network brak żądania typu `document`); strona 1 z bazy; miniatury z pamięci przeglądarki lub `[OBRAZ] z dysku (bez NASA)`. |
| **2:45–3:15** | Kliknij zdjęcie, potem **„Zapisz w bibliotece”**. Dodaj tagi `mars, referat` i notatkę; **„Zapisz wpis”**. | Szczegóły: większy podgląd (`variant=preview`), opis NASA, autor, link do NASA. Formularz ma tytuł podpowiedziany z NASA. Po zapisie: „Wpis zapisany w bibliotece.”, daty utworzenia i modyfikacji. |
| **3:15–3:45** | **F5** (odświeżenie). **„Edytuj”** → zmień notatkę → **„Zapisz zmiany”**. **F5**. | Wpis jest po odświeżeniu (SQLite, nie `localStorage`). „Zmiany zapisane w bazie.”, zmieniona data modyfikacji. |
| **3:45–4:10** | **„Moja biblioteka”** → kliknij tag **#mars** → otwórz wpis → **„Usuń”** → **„Anuluj”** → **„Usuń”** → **„Usuń trwale”**. | Filtr tagów w URL. Okno potwierdzenia z nazwą wpisu; po „Anuluj” wpis zostaje; po „Usuń trwale” znika z listy. Zdjęcie NASA zostaje (powtórne „Mars” nadal z bazy). |
| **4:10–4:50** | Restart: dwuklik **`STOP.cmd`**, potem w terminalu z katalogu projektu **`START.cmd -ContinueDemo`** (ta sama baza demo). Wyszukaj **„Mars”**. | Po restarcie procesów: **„Źródło wyników — lokalna baza”**, w logach `[DB]`, brak `[NASA]`; miniatury `[OBRAZ] z dysku`. |
| **4:50–5:00** | Otwórz http://127.0.0.1:8000/docs. | Swagger UI: `/api/search`, `/api/images/{id}/content`, CRUD `/api/entries`. |

Plan awaryjny (brak internetu na sali): przygotuj wcześniej bazę demo z kilkoma frazami (np. „Mars”, „Hubble”)
i pokaż wszystko od kroku „powtórka z bazy” przez `START.cmd -ContinueDemo`; zapisane strony i obrazy działają
bez sieci, a nowa fraza pokaże zrozumiały komunikat błędu (503) bez utraty danych.

## 10 prawdopodobnych pytań i krótkie odpowiedzi

1. **Skąd wiadomo, że druga odpowiedź naprawdę pochodzi z bazy, a nie z pamięci przeglądarki?**
   Każde zatwierdzenie wysyła nowe `fetch` z `cache: "no-store"`, a API odpowiada `Cache-Control: no-store`
   — w Network widać nowe żądanie i nagłówek `x-sciencenet-source`. Pole `source` ustala
   `SearchService.search` na podstawie tego, czy strona została wczytana z SQLite (`_load`), a w logach jest
   `[DB]` bez `[NASA]`. W teście T01 licznik wywołań podstawionego klienta HTTP pozostaje równy 1.
2. **Dlaczego „  MARS  ” i „Mars” to to samo zapytanie?** `normalize_query` obcina skrajne spacje, scala białe
   znaki i zamienia na małe litery; klucz to np. `v1|q=mars|media=image|ys=|ye=|page=1|size=24`.
   Inna strona, rozmiar strony lub filtr lat dają inny klucz (T03).
3. **Co się stanie, gdy dwie karty jednocześnie wyślą to samo nowe zapytanie?** Pierwsze bierze blokadę klucza
   (`_KeyLocks`) i pobiera z NASA, drugie czeka, a po uzyskaniu blokady ponownie sprawdza bazę i czyta już
   zapisaną stronę. Test: 6 równoczesnych żądań = 1 wywołanie NASA.
4. **Dlaczego trzy tabele zamiast jednej z wynikami?** `images` (unikalne `nasa_id`, deduplikacja między
   zapytaniami), `search_pages` (klucz, `total_hits`, data pobrania, kompletność, wygaśnięcie) i
   `search_page_items` (pozycja zdjęcia na stronie — odtworzenie oryginalnej kolejności).
5. **Co, jeśli NASA nie działa albo zwraca 429?** Ponowienia tylko dla błędów przejściowych (maks. 2, z
   `Retry-After` do 10 s), potem 503/502 z komunikatem, że zapisane wyniki działają. Błąd nigdy nie jest
   zapisywany jako „brak wyników”; zapisywany jest tylko poprawny pusty wynik — na 15 minut.
6. **Na czym polega strumieniowanie obrazu?** Przy pierwszym żądaniu `image_service` otwiera strumień HTTPX
   i przez `StreamingResponse` wysyła porcje od razu do przeglądarki, równolegle zapisując je do pliku `.part`;
   po sukcesie `os.replace` publikuje plik atomowo, a przy błędzie lub przerwaniu `.part` jest usuwany.
   Kolejne żądania to `FileResponse` z dysku. T05 dowodzi, że pierwsze bajty przychodzą przed końcem pobierania.
7. **Czym różni się strumieniowanie od lazy loadingu i od stopniowego wyświetlania obrazu?**
   Lazy loading decyduje, *kiedy* zacząć pobierać (IntersectionObserver + kolejka z limitem 4/1),
   strumieniowanie — *jak* płyną bajty (porcjami, bez ładowania całości do RAM), a stopniowe rysowanie obrazu
   zależy od formatu pliku (np. progresywny JPEG) i robi je przeglądarka.
8. **Czy klient może podać dowolny adres obrazu?** Nie. Endpoint przyjmuje tylko `id` z bazy i `variant`
   (`thumb`/`preview`). Adres pochodzi z danych NASA i musi być HTTPS na `images-assets.nasa.gov`; każde
   przekierowanie, typ zawartości (JPEG/PNG/GIF/WebP) i rozmiar (≤ 25 MiB) są sprawdzane. Nazwę pliku
   na dysku tworzy serwer (`00000012-thumb.jpg`).
9. **Jak działa SPA i przywracanie widoku?** Next.js App Router z `next/link` i `router.push`; stan wyszukiwania
   jest w URL (`?q=…&page=…`), więc Wstecz/Dalej i bezpośredni link odtwarzają wyniki, a pozycja przewijania
   jest zapisywana przy kliknięciu karty (`scrollMemory.ts`). T07 sprawdza, że po wejściu nie ma kolejnych
   nawigacji typu `document`.
10. **Co usuwa „Usuń trwale” i dlaczego zdjęcie zostaje?** Tylko wiersz `entries` i jego powiązania z tagami
    (`entry_tags`, CASCADE). Klucz obcy `entries.image_id` ma `ON DELETE RESTRICT` — zdjęcie i zapisane strony
    wyników są danymi źródłowymi NASA, wspólnymi dla wielu wpisów i wyszukiwań. Nieużywane tagi są sprzątane.

## Po pokazie

`STOP.cmd`. Bazy demonstracyjne zostają w `data\demo-*` (można je usunąć ręcznie); zwykła baza
`data\sciencenet.db` jest nietknięta.
