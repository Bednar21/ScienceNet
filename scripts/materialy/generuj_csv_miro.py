"""Generator CSV (Asana, Jira) i materiałów Miro dla ScienceNet."""
# Uruchomienie z katalogu projektu: .venv\Scripts\python scripts\materialy\generuj_csv_miro.py docs\materialy [zip-done]
import csv
import sys
from pathlib import Path
from xml.sax.saxutils import escape

OUT = Path(sys.argv[1])
ZIP_DONE = len(sys.argv) > 2 and sys.argv[2] == "zip-done"

# (klucz, epik, tytuł, priorytet, opis, kryteria akceptacji, stan)
T = [
    ("SN-1", "Infrastruktura", "Środowisko i repozytorium", "High",
     "Weryfikacja Windows/PowerShell, Git, Python, Node LTS, VS Code; .venv, lokalne paczki npm, Chromium Playwright, .gitignore, .env.example.",
     "Polecenia wersji działają; zależności przypięte (requirements*.txt, package-lock.json); brak sekretów i danych w repozytorium.", "Done"),
    ("SN-2", "Backend", "Model danych i migracja Alembic", "Highest",
     "Tabele images (UQ nasa_id), search_pages, search_page_items, entries, tags, entry_tags; klucze obce, indeksy, ograniczenia.",
     "alembic upgrade/downgrade/upgrade/check na pustej bazie przechodzi; PRAGMA foreign_keys=ON.", "Done"),
    ("SN-3", "Backend", "Klient NASA (HTTPX async)", "Highest",
     "Wyszukiwanie /search i /asset, skończone limity czasu, ponowienia dla transportu/429/5xx, Retry-After, walidacja struktury odpowiedzi.",
     "Testy: 429 z krótkim i długim Retry-After, 5xx, timeout, zły JSON, zła struktura — nic nie jest zapisywane jako brak wyników.", "Done"),
    ("SN-4", "Backend", "Algorytm wyszukiwania: najpierw SQLite, potem NASA", "Highest",
     "Normalizacja frazy, jednoznaczny klucz, odczyt kompletnej strony, blokada per klucz z ponownym sprawdzeniem, atomowy zapis, TTL pustego wyniku 15 min.",
     "T01: „Mars” → source=nasa, „  MARS  ” → source=database, ta sama kolejność, 0 dodatkowych /search; T02 po restarcie offline; T03 odrębne klucze i deduplikacja.", "Done"),
    ("SN-5", "Backend", "Strumieniowanie i pamięć plików obrazów", "High",
     "GET /api/images/{id}/content?variant=thumb|preview; StreamingResponse z zapisem .part, atomowa publikacja, FileResponse z dysku, limit rozmiaru, jedna blokada na plik.",
     "T05: pierwsze bajty przed końcem pobierania (prawdziwy serwer HTTP), drugi odczyt z dysku bez NASA, brak pliku po przerwaniu.", "Done"),
    ("SN-6", "Backend", "Bezpieczeństwo adresów obrazów", "High",
     "Adres wyłącznie z bazy, HTTPS na hoście images-assets.nasa.gov, kontrola przekierowań, typu zawartości i rozmiaru, bezpieczne nazwy plików.",
     "Niedozwolony host, przekierowanie poza hosty, HTTP, text/html i zbyt duży plik są odrzucane testami.", "Done"),
    ("SN-7", "Backend", "API biblioteki (CRUD)", "High",
     "POST/GET /api/entries, GET/PATCH/DELETE /api/entries/{id}, /api/tags, /api/images; kody 201/200/204/404/422; czytelne błędy po polsku.",
     "Test pełnego cyklu, nieistniejące zdjęcie → 422, trwałość po restarcie, dane NASA nietknięte po usunięciu wpisu.", "Done"),
    ("SN-8", "Frontend", "Wyszukiwarka SPA", "Highest",
     "Formularz z frazą, latami i przykładami; parametry w URL; Wstecz/Dalej; przywracanie strony i przewijania; etykieta źródła i czas pobrania.",
     "T07: brak nawigacji document; historia działa; ponowne zatwierdzenie trafia do FastAPI (źródło: lokalna baza).", "Done"),
    ("SN-9", "Frontend", "Galeria: lazy loading i kolejka miniatur", "Highest",
     "IntersectionObserver, loading=lazy, decoding=async, kolejka (domyślnie 4, opcja 1), szkielety, błąd + Ponów, anulowanie przy zmianie frazy.",
     "T06: odległa karta nie pobiera przed przewinięciem; wolna miniatura nie blokuje innych; limit 1 = po jednej; ponowienie działa.", "Done"),
    ("SN-10", "Frontend", "Widok szczegółów zdjęcia", "Medium",
     "Większy podgląd pobierany dopiero w szczegółach, metadane NASA jako tekst, link do oryginału, przycisk Zapisz w bibliotece.",
     "Podgląd pobierany raz; opis renderowany bez HTML; link do images.nasa.gov.", "Done"),
    ("SN-11", "Frontend", "Moja biblioteka — formularze CRUD", "High",
     "Lista, wyszukiwanie, filtr tagów, nowy wpis z karty lub z biblioteki (wybór zdjęcia), edycja z walidacją, usuwanie z potwierdzeniem.",
     "T04 w UI: tworzenie, odświeżenie, edycja, zmiana zdjęcia, anulowanie usuwania, trwałe usunięcie, 404 po usunięciu.", "Done"),
    ("SN-12", "Frontend", "Dostępność i responsywność", "Medium",
     "Skip link, fokus, etykiety, aria-live, klawiatura; układ 390 i 1440 px bez ucinania.",
     "Testy E2E klawiatury i układu (brak poziomego przewijania, tytuły się mieszczą).", "Done"),
    ("SN-13", "Testy", "Testy backendu (pytest) z kontrolowaną NASA", "Highest",
     "Atrapa transportu HTTP tylko w testach, tymczasowa baza na test, liczniki wywołań.",
     "51 testów zielonych w TEST.cmd.", "Done"),
    ("SN-14", "Testy", "Testy E2E Playwright", "High",
     "Serwer testowy z kontrolowanymi odpowiedziami, osobne porty 8100/3100, osobna kompilacja .next-test.",
     "13 testów zielonych, stabilnych przy powtórzeniach.", "Done"),
    ("SN-15", "Testy", "Test na żywo z prawdziwym API NASA", "High",
     "Odrębna baza tymczasowa, prawdziwe wyszukiwanie i plik miniatury, wynik w docs/wyniki/test_na_zywo.json.",
     "source=nasa → database, 0 dodatkowych wywołań, miniatura image/jpeg strumieniem, potem z dysku.", "Done"),
    ("SN-16", "Infrastruktura", "START.cmd, STOP.cmd, TEST.cmd, LOGI.cmd", "Highest",
     "Start dwuklikiem z dowolnego katalogu, wykrywanie zmian zależności, migracje, kontrola gotowości, brak dublowania, zatrzymanie tylko zweryfikowanych procesów, tryb demo.",
     "Sprawdzone z cmd.exe: ponowny start, konflikt portu, STOP dwukrotnie, TEST zwraca 1 przy błędzie.", "Done"),
    ("SN-17", "Dokumentacja", "Diagramy draw.io i BPMN (Bizagi)", "Medium",
     "Architektura, ERD, sekwencje obu ścieżek i pobierania obrazu; BPMN 2.0 z DI.",
     "XML poprawny, odwołania między elementami spójne (scripts/sprawdz_materialy.py).", "Done"),
    ("SN-18", "Dokumentacja", "Materiały Asana, Jira, Miro", "Low",
     "CSV UTF-8 z opisami, priorytetami, kryteriami i stanem; mapa ścieżki użytkownika SVG i teksty karteczek.",
     "Stała liczba kolumn w CSV; instrukcja mapowania w docs/NARZEDZIA.md.", "Done"),
    ("SN-19", "Dokumentacja", "README, ARCHITEKTURA, ODBIOR, PREZENTACJA, NARZEDZIA", "High",
     "Dokumentacja po polsku na podstawie faktycznej implementacji, zrzuty z działającego interfejsu.",
     "Każdy test T01–T09 ma dowód i status w ODBIOR.md.", "Done"),
    ("SN-20", "Infrastruktura", "Archiwum ScienceNet.zip i test z rozpakowanej kopii", "High",
     "Wyłącznie źródła, dokumentacja, materiały i skrypty; bez sekretów, danych, historii Git, logów, zależności i kompilacji.",
     "Uruchomienie z rozpakowanej kopii w folderze ze spacją w nazwie.", "Done" if ZIP_DONE else "In Progress"),
]

JIRA_STATUS = {"Done": "Done", "In Progress": "In Progress", "To Do": "To Do"}
ASANA_SECTION = {"Done": "Gotowe", "In Progress": "W toku", "To Do": "Do zrobienia"}
PL_PRIORITY = {"Highest": "Krytyczny", "High": "Wysoki", "Medium": "Średni", "Low": "Niski"}

epics = sorted({t[1] for t in T}, key=[t[1] for t in T].index)

with open(OUT / "jira.csv", "w", encoding="utf-8", newline="") as f:
    w = csv.writer(f, quoting=csv.QUOTE_ALL)
    w.writerow(["Issue Id", "Parent Id", "Issue Type", "Summary", "Priority", "Status", "Labels", "Description", "Acceptance Criteria"])
    for n, e in enumerate(epics, start=1):
        children = [t for t in T if t[1] == e]
        status = "Done" if all(t[6] == "Done" for t in children) else "In Progress"
        w.writerow([f"E{n}", "", "Epic", e, "High", status, "sciencenet", f"Epik: {e}", ""])
    for key, epic, title, prio, desc, ac, st in T:
        w.writerow([key, f"E{epics.index(epic) + 1}", "Task", title, prio, JIRA_STATUS[st], "sciencenet", desc, ac])

with open(OUT / "asana.csv", "w", encoding="utf-8", newline="") as f:
    w = csv.writer(f, quoting=csv.QUOTE_ALL)
    w.writerow(["Name", "Section/Column", "Description", "Priority", "Tags", "Acceptance Criteria", "Completed"])
    for key, epic, title, prio, desc, ac, st in T:
        w.writerow([f"[{key}] {title}", ASANA_SECTION[st], desc, PL_PRIORITY[prio], epic, ac, "Yes" if st == "Done" else "No"])

# ---------------- Miro: mapa ścieżki użytkownika (SVG) + karteczki ----------------
STAGES = [
    ("1. Start", "Dwuklik START.cmd, otwiera się portal", "Wyszukiwarka, przykłady, wskazówka o angielskich frazach", "Strona startowa NIE wysyła zapytań do NASA"),
    ("2. Pierwsze wyszukanie", "Wpisuje „Mars” i zatwierdza", "„Źródło wyników — NASA API” i czas pobrania", "Brak strony w SQLite → NASA /search → atomowy zapis"),
    ("3. Powtórka", "Zatwierdza „  MARS  ” ponownie", "„Źródło wyników — lokalna baza”, ta sama kolejność", "Normalizacja → ten sam klucz → odczyt z SQLite, 0 żądań do NASA"),
    ("4. Przewijanie galerii", "Przewija w dół (karta Network otwarta)", "Karty pojawiają się niezależnie, szkielety, Ponów przy błędzie", "IntersectionObserver + kolejka 4 (lub 1); strumień → plik na dysku"),
    ("5. Szczegóły", "Klika kartę", "Większy podgląd, metadane, autor, link do NASA", "Wariant preview pobierany dopiero tutaj; SPA bez przeładowania"),
    ("6. Zapis (Create)", "„Zapisz w bibliotece” → formularz", "Komunikat „Wpis zapisany w bibliotece.”", "POST /api/entries → 201, wpis w SQLite"),
    ("7. Biblioteka (Read)", "Szuka, filtruje po tagu", "Lista z miniaturami i datami", "GET /api/entries?q=&tag="),
    ("8. Edycja (Update)", "Edytuj → zmienia notatkę / zdjęcie", "„Zmiany zapisane w bazie.”", "PATCH /api/entries/{id} → 200, nowa data zmiany"),
    ("9. Usunięcie (Delete)", "Usuń → potwierdza nazwę wpisu", "Wpis znika z listy, zdjęcia NASA zostają", "DELETE → 204, potem 404; dane NASA nietknięte"),
    ("10. Restart", "STOP.cmd, START.cmd", "Wyniki i wpisy nadal są", "Ta sama baza data/sciencenet.db; obrazy z data/images"),
]
ROWS = ["Działanie użytkownika", "Co widzi", "Co robi system"]
COLORS = ["#fff2a8", "#c9f0ff", "#d5f5d0"]


def wrap(text, width=26):
    words, lines, cur = text.split(), [], ""
    for wd in words:
        if len(cur) + len(wd) + 1 > width and cur:
            lines.append(cur)
            cur = wd
        else:
            cur = f"{cur} {wd}".strip()
    if cur:
        lines.append(cur)
    return lines


CW, CH, LX, TY = 210, 112, 200, 110
svg = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{LX + CW * len(STAGES) + 30}" height="{TY + 70 + CH * len(ROWS) + 60}" '
       f'viewBox="0 0 {LX + CW * len(STAGES) + 30} {TY + 70 + CH * len(ROWS) + 60}" font-family="Segoe UI, Arial, sans-serif">']
svg.append('<rect width="100%" height="100%" fill="#ffffff"/>')
svg.append('<text x="30" y="50" font-size="30" font-weight="700" fill="#14213d">ScienceNet — mapa ścieżki użytkownika</text>')
svg.append('<text x="30" y="82" font-size="16" fill="#555">Wyszukiwanie (NASA → lokalna baza), szczegóły zdjęcia i pełny CRUD w „Mojej bibliotece”</text>')
for i, (stage, *_cells) in enumerate(STAGES):
    x = LX + i * CW
    svg.append(f'<rect x="{x + 5}" y="{TY}" width="{CW - 10}" height="56" rx="10" fill="#14213d"/>')
    for k, line in enumerate(wrap(stage, 20)):
        svg.append(f'<text x="{x + CW / 2}" y="{TY + 24 + k * 18}" font-size="15" font-weight="700" fill="#fff" text-anchor="middle">{escape(line)}</text>')
    if i < len(STAGES) - 1:
        svg.append(f'<path d="M{x + CW - 6} {TY + 28} l10 0" stroke="#fca311" stroke-width="3"/>')
for r, row in enumerate(ROWS):
    y = TY + 70 + r * CH
    for k, line in enumerate(wrap(row, 16)):
        svg.append(f'<text x="30" y="{y + 40 + k * 20}" font-size="16" font-weight="700" fill="#14213d">{escape(line)}</text>')
    for i, stage in enumerate(STAGES):
        x = LX + i * CW
        svg.append(f'<rect x="{x + 8}" y="{y + 8}" width="{CW - 16}" height="{CH - 16}" rx="6" fill="{COLORS[r]}" stroke="#d0d0d0"/>')
        for k, line in enumerate(wrap(stage[r + 1], 24)[:6]):
            svg.append(f'<text x="{x + 18}" y="{y + 32 + k * 18}" font-size="13" fill="#222">{escape(line)}</text>')
svg.append(f'<text x="30" y="{TY + 70 + CH * len(ROWS) + 35}" font-size="13" fill="#777">Projekt edukacyjny, niepowiązany z NASA. Kolory: żółty — użytkownik, niebieski — interfejs, zielony — system.</text>')
svg.append("</svg>")
(OUT / "miro-mapa-sciezki.svg").write_text("\n".join(svg) + "\n", encoding="utf-8")

with open(OUT / "miro-karteczki.csv", "w", encoding="utf-8", newline="") as f:
    w = csv.writer(f, quoting=csv.QUOTE_ALL)
    w.writerow(["Etap", "Rodzaj", "Kolor", "Tekst karteczki"])
    for stage in STAGES:
        for r, row in enumerate(ROWS):
            w.writerow([stage[0], row, ["żółty", "niebieski", "zielony"][r], stage[r + 1]])

md = ["# Karteczki do tablicy Miro — ScienceNet", "",
      "Każdy wiersz to jedna karteczka. Kolory: żółty — działanie użytkownika, niebieski — co widzi, zielony — co robi system.",
      "Wklej grupę wierszy do Miro (Ctrl+V na tablicy) — każdy wiersz stanie się osobną karteczką.", ""]
for stage in STAGES:
    md.append(f"## {stage[0]}")
    for r, row in enumerate(ROWS):
        md.append(f"- **{row}:** {stage[r + 1]}")
    md.append("")
(OUT / "miro-karteczki.md").write_text("\n".join(md), encoding="utf-8")
print("CSV i Miro zapisane")
