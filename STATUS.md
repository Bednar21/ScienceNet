# STATUS — ScienceNet

Ostatnia aktualizacja: 2026-12-16 (projekt ukończony i zweryfikowany)

## Środowisko (zweryfikowane)
- Windows 11 Pro x64, PowerShell 5.1, katalog: `%USERPROFILE%\Desktop\szkolenie\szkolenie.app\ScienceNet`
- Git 2.56.1 (tożsamość ustawiona lokalnie dla repozytorium, commity wypchnięte na https://github.com/Bednar21/ScienceNet), Python 3.15.3, Node v26.15.0 LTS, npm 11.21.3, VS Code 1.151
- Chromium Playwright 1259 (`%LOCALAPPDATA%\ms-playwright`)

## Wymagania i postęp
- [x] Backend: FastAPI, SQLite + Alembic, klient NASA (HTTPX async), algorytm A–G, strumieniowanie obrazów
- [x] Frontend: Next.js 16.5.2 SPA, lazy loading + kolejka 4/1, CRUD „Moja biblioteka”, 390/1440 px
- [x] Redesign UI „ScienceNet 2.0” (aerospace, ciemny motyw): globals.css z tokenami, własne ikony SVG, czcionki przez `next/font/google` (serwowane lokalnie), Command Center wyszukiwania, pasek statusu z rzeczywistymi danymi, galeria 1/2/3/4 kolumny; bez Tailwinda i lucide-react (brak nowych zależności). Sprawdzone wizualnie na 390/768/1024/1440/1920 px (baza demo), zrzuty w `docs/zrzuty/` odświeżone
- [x] Tło „Cinematic Deep Space” (CosmicBackground + lib/cosmos.ts, Canvas 2D, bez nowych zależności): mgławice proceduralne, 3 warstwy gwiazd + pył, parallax, stany start / wyniki / biblioteka z płynnym przejściem, reduced motion = tło statyczne, pauza przy interakcji, adaptacja jakości
- [x] Opis źródłowy PL/EN: przycisk „Przetłumacz” w szczegółach zdjęcia (oryginał EN ⇄ tłumaczenie PL), backend `GET /api/images/{id}/translation` przez darmowe MyMemory (bez klucza), tłumaczenia pamiętane w SQLite (migracja `0002_translations`), zapamiętany wybór języka; test na żywo: opis Curiosity przetłumaczony w 1,3 s, drugie żądanie z bazy
- [x] START/STOP/TEST/LOGI/DEMO.cmd sprawdzone z cmd.exe (ponowny start, konflikt portu, potok, `-Demo`, `-ContinueDemo`)
- [x] Testy T01–T09 z dowodami → `docs/ODBIOR.md`, `docs/wyniki/`
- [x] Zrzuty z prawdziwymi danymi NASA (osobna baza demo) → `docs/zrzuty/`
- [x] Materiały: drawio, BPMN (bpmn-moddle/bpmn-js OK), Jira/Asana CSV, Miro SVG/PNG + karteczki, `.vscode/`
- [x] Dokumentacja: README, ARCHITEKTURA, ODBIOR, PREZENTACJA, NARZEDZIA
- [x] ScienceNet.zip (121 plików) + TEST/START/STOP z rozpakowanej kopii w folderze ze spacją (porty 8001/3001, główna instancja nietknięta)
- [x] Finalne uruchomienie z katalogu projektu: portal :3000, API :8000 (tylko 127.0.0.1), przeglądarka otwarta; baza użytkownika pusta — pierwsze wyszukanie nie zużyte

## Wyniki kontroli (ostatni przebieg)
- `TEST.cmd -Live`: kod 0 — ruff OK, materiały OK, pytest 51/51, migracje od zera OK, ESLint OK, tsc OK, build OK, Playwright 13/13, test na żywo 1/1
- `TEST.cmd` z zajętym portem 8100: kod 0 (E2E na 8101), obcy proces nietknięty
- Końcowy `TEST.cmd` (przy działającej aplikacji): kod 0, 8/8 kontroli OK
- Po dodaniu tła kosmicznego (2026-12-16): `TEST.cmd` kod 0, 8/8 kontroli OK (Playwright 13/13). Pomiar 1440 px (Chromium, GPU i renderowanie programowe): 60 kl./s na starcie, w wynikach i przy przewijaniu; mediana opóźnienia klawisza 16–24 ms (bez tła 16 ms); brak długich zadań z tła; brak błędów konsoli; brak poziomego przewijania na 390/768/1024/1440/1920 px
- Po redesignie UI (2026-12-16): `TEST.cmd` kod 0, 8/8 kontroli OK (pytest 51/51, ESLint, tsc, build, Playwright 13/13); przegląd wizualny w Chromium na 390/768/1024/1440/1920 px — brak poziomego przewijania, brak błędów konsoli poza celowo otwartym adresem 404

## Naprawione błędy (zweryfikowane ponownym testem)
1. `aiter_bytes(64 KiB)` buforował strumień → porcje przekazywane od razu (T05).
2. Generator strumienia mógł nie zostać zamknięty → `ClosingStreamingResponse` + idempotentne `cleanup()`.
3. Usługi dziedziczyły uchwyt potoku START.cmd → start przez ShellExecute + `cmd /c >> log`.
4. Szybka zmiana frazy: URL nadpisywał wpisany tekst → synchronizacja tylko dla nawigacji zewnętrznej.
5. Pozycja przewijania zapisywana jako 0 przy wyjściu do szczegółów → zapis i zamrożenie przy kliknięciu linku.
6. Brak restartu na tej samej bazie demo → `START.cmd -ContinueDemo`; DEMO.cmd do startu dwuklikiem.
7. E2E na stałych portach 8100/3100 → wybór wolnych portów przy konflikcie.

## Kolejny krok
Brak — wymagania zrealizowane. Do wykonania przez użytkownika (opcjonalnie): import CSV/mapy do Jira/Asana/Miro na własnym koncie.
