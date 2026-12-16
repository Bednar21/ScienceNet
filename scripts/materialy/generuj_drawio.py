"""Generator pliku ScienceNet.drawio (3 strony: architektura, ERD, sekwencje)."""
# Uruchomienie z katalogu projektu: .venv\Scripts\python scripts\materialy\generuj_drawio.py docs\materialy\ScienceNet.drawio
import sys
from xml.sax.saxutils import escape

OUT = sys.argv[1]
_id = [100]


def nid():
    _id[0] += 1
    return f"c{_id[0]}"


class Page:
    def __init__(self, name, pid):
        self.name, self.pid, self.cells = name, pid, []

    def box(self, x, y, w, h, label, style="rounded=1;whiteSpace=wrap;html=1;fillColor=#dae8fc;strokeColor=#6c8ebf;"):
        i = nid()
        self.cells.append(f'<mxCell id="{i}" value="{escape(label, {chr(34): "&quot;"})}" style="{style}" vertex="1" parent="1">'
                          f'<mxGeometry x="{x}" y="{y}" width="{w}" height="{h}" as="geometry"/></mxCell>')
        return i

    def edge(self, s, t, label="", style="endArrow=block;html=1;rounded=0;edgeStyle=orthogonalEdgeStyle;"):
        i = nid()
        self.cells.append(f'<mxCell id="{i}" value="{escape(label, {chr(34): "&quot;"})}" style="{style}" edge="1" parent="1" source="{s}" target="{t}">'
                          f'<mxGeometry relative="1" as="geometry"/></mxCell>')
        return i

    def arrow(self, x1, y, x2, label, dashed=False, color="#000000"):
        i = nid()
        st = f"endArrow=block;html=1;strokeColor={color};fontSize=11;" + ("dashed=1;" if dashed else "")
        self.cells.append(f'<mxCell id="{i}" value="{escape(label, {chr(34): "&quot;"})}" style="{st}" edge="1" parent="1">'
                          f'<mxGeometry relative="1" as="geometry"><mxPoint x="{x1}" y="{y}" as="sourcePoint"/>'
                          f'<mxPoint x="{x2}" y="{y}" as="targetPoint"/></mxGeometry></mxCell>')
        return i

    def xml(self):
        body = "".join(self.cells)
        return (f'<diagram id="{self.pid}" name="{escape(self.name)}"><mxGraphModel dx="1400" dy="900" grid="1" gridSize="10" '
                f'guides="1" tooltips="1" connect="1" arrows="1" fold="1" page="1" pageScale="1" pageWidth="1654" pageHeight="1169" math="0" shadow="0">'
                f'<root><mxCell id="0"/><mxCell id="1" parent="0"/>{body}</root></mxGraphModel></diagram>')


GREEN = "rounded=1;whiteSpace=wrap;html=1;fillColor=#d5e8d4;strokeColor=#82b366;"
YELLOW = "rounded=1;whiteSpace=wrap;html=1;fillColor=#fff2cc;strokeColor=#d6b656;"
ORANGE = "rounded=1;whiteSpace=wrap;html=1;fillColor=#ffe6cc;strokeColor=#d79b00;"
GREY = "rounded=0;whiteSpace=wrap;html=1;fillColor=#f5f5f5;strokeColor=#666666;fontColor=#333333;dashed=1;verticalAlign=top;align=left;spacingLeft=8;"
DB = "shape=cylinder3;whiteSpace=wrap;html=1;boundedLbl=1;backgroundOutline=1;size=12;fillColor=#d5e8d4;strokeColor=#82b366;"
NOTE = "shape=note;whiteSpace=wrap;html=1;size=14;fillColor=#f8f8f8;strokeColor=#999999;align=left;spacingLeft=6;fontSize=11;"

# ---------------- Strona 1: architektura ----------------
a = Page("Architektura", "architektura")
a.box(40, 40, 420, 470, "Komputer użytkownika — przeglądarka", GREY)
spa = a.box(70, 90, 360, 150, "<b>Next.js SPA (React, TypeScript)</b><br>Wyszukiwarka · Szczegóły · Moja biblioteka<br>stan wyszukiwania w URL, router klienta (Link)<br>fetch(cache: 'no-store') do FastAPI")
lazy = a.box(70, 270, 360, 110, "<b>Galeria</b><br>IntersectionObserver → kolejka miniatur (limit 4 / 1)<br>&lt;img loading=lazy decoding=async&gt;", YELLOW)
a.box(70, 400, 360, 90, "Pamięć przeglądarki: tylko ustawienia (limit miniatur), pozycja przewijania (sessionStorage). Brak danych biblioteki w localStorage.", NOTE)
a.box(520, 40, 560, 470, "Usługi lokalne (127.0.0.1)", GREY)
nxt = a.box(550, 90, 220, 90, "<b>Next.js server</b><br>next start :3000<br>HTML/JS aplikacji", "rounded=1;whiteSpace=wrap;html=1;fillColor=#e1d5e7;strokeColor=#9673a6;")
api = a.box(800, 90, 250, 250, "<b>FastAPI + Uvicorn :8000</b><br>api/routes.py (HTTP, walidacja)<br>services/search_service.py<br>services/image_service.py<br>repositories/ (SQLAlchemy 2)<br>nasa/client.py (HTTPX async)<br>OpenAPI /docs, /health", GREEN)
db = a.box(800, 380, 120, 110, "<b>SQLite</b><br>data/sciencenet.db<br>(Alembic)", DB)
files = a.box(940, 380, 120, 110, "<b>Pliki obrazów</b><br>data/images/<br>zapis .part → os.replace", DB)
nasa = a.box(1160, 90, 250, 90, "<b>NASA Image and Video Library API</b><br>images-api.nasa.gov /search, /asset", ORANGE)
assets = a.box(1160, 250, 250, 90, "<b>Serwer plików NASA</b><br>images-assets.nasa.gov (HTTPS)", ORANGE)
a.edge(spa, nxt, "pobranie aplikacji")
a.edge(spa, api, "GET /api/search, /api/entries (JSON)")
a.edge(lazy, api, "GET /api/images/{id}/content (każdy obraz osobno)")
a.edge(api, db, "odczyt / zapis atomowy")
a.edge(api, files, "FileResponse / zapis strumienia")
a.edge(api, nasa, "tylko przy braku strony w bazie")
a.edge(api, assets, "strumień porcji (brak pliku na dysku)")
a.box(40, 540, 1370, 70, "Zasada: FastAPI jest jedynym źródłem danych i logiki. Pusta baza = brak strony → pierwsze wyszukiwanie idzie do NASA; kompletna strona → odczyt z SQLite (source=database), także po restarcie. Obrazy: miniatura w galerii, większy podgląd dopiero w szczegółach.", NOTE)

# ---------------- Strona 2: ERD ----------------
e = Page("Model danych (ERD)", "erd")
T = "swimlane;fontStyle=1;childLayout=stackLayout;horizontal=1;startSize=26;horizontalStack=0;resizeParent=1;resizeLast=0;collapsible=0;html=1;fillColor=#dae8fc;strokeColor=#6c8ebf;align=center;"


def table(p, x, y, w, name, cols, fill="#dae8fc"):
    body = "<br>".join(cols)
    return p.box(x, y, w, 26 + 18 * len(cols) + 10, f"<b>{name}</b><hr>{body}",
                 f"rounded=0;whiteSpace=wrap;html=1;align=left;verticalAlign=top;spacingLeft=8;fillColor={fill};strokeColor=#6c8ebf;")


img = table(e, 40, 60, 300, "images (dane NASA)", ["PK id", "UQ nasa_id", "title, description", "date_created, center", "keywords (JSON)", "photographer, secondary_creator, location", "variants (JSON: thumb/small/medium/…)", "first_seen_at, updated_at"])
sp = table(e, 460, 60, 300, "search_pages", ["PK id", "UQ cache_key", "IX query, media_type", "year_start, year_end", "page (≥1), page_size (1–50)", "total_hits, item_count, skipped_count", "is_complete", "fetched_at, expires_at (NULL = nie wygasa)"])
spi = table(e, 460, 330, 300, "search_page_items", ["PK,FK search_page_id → search_pages (CASCADE)", "PK position", "FK image_id → images (RESTRICT)", "UQ (search_page_id, image_id)"])
ent = table(e, 40, 330, 300, "entries (dane użytkownika)", ["PK id", "IX title (≤200)", "description, note", "FK image_id → images (RESTRICT)", "created_at, updated_at"], "#d5e8d4")
tag = table(e, 40, 560, 300, "tags", ["PK id", "UQ name (≤40)"], "#d5e8d4")
et = table(e, 460, 560, 300, "entry_tags", ["PK,FK entry_id → entries (CASCADE)", "PK,FK tag_id → tags (CASCADE)"], "#d5e8d4")
ER = "endArrow=ERmany;startArrow=ERmandOne;html=1;edgeStyle=orthogonalEdgeStyle;endFill=0;startFill=0;"
e.edge(sp, spi, "1 : N pozycji", ER)
e.edge(img, spi, "1 : N", ER)
e.edge(img, ent, "1 : N (wpis wymaga zdjęcia)", ER)
e.edge(ent, et, "1 : N", ER)
e.edge(tag, et, "1 : N", ER)
e.box(820, 60, 380, 200, "Usunięcie wpisu (entries) kasuje tylko entry_tags (CASCADE). Zdjęcie (images) i zapamiętane wyniki (search_pages, search_page_items) pozostają. RESTRICT nie pozwala usunąć zdjęcia używanego przez wpis lub stronę wyników. Klucz cache_key: v1|q=…|media=image|ys=…|ye=…|page=…|size=…", NOTE)

# ---------------- Strona 3: sekwencje ----------------
s = Page("Sekwencje: wyszukiwanie i obraz", "sekwencje")
actors = ["Użytkownik", "Przeglądarka (SPA)", "FastAPI", "SQLite", "NASA API /search", "NASA pliki", "Dysk (data/images)"]
X = {}
for n, name in enumerate(actors):
    x = 40 + n * 200
    X[name] = x + 70
    s.box(x, 20, 140, 40, f"<b>{name}</b>", "rounded=0;whiteSpace=wrap;html=1;fillColor=#dae8fc;strokeColor=#6c8ebf;")
    i = nid()
    s.cells.append(f'<mxCell id="{i}" style="endArrow=none;dashed=1;html=1;strokeColor=#999999;" edge="1" parent="1">'
                   f'<mxGeometry relative="1" as="geometry"><mxPoint x="{x + 70}" y="60" as="sourcePoint"/>'
                   f'<mxPoint x="{x + 70}" y="1390" as="targetPoint"/></mxGeometry></mxCell>')

y = 90
def msg(a1, a2, text, dashed=False, color="#000000"):
    global y
    if a1 == a2:  # czynność wewnętrzna: notatka przy linii życia
        s.box(X[a1] + 8, y - 14, 300, 28, text, "rounded=0;whiteSpace=wrap;html=1;fillColor=#f5f5f5;strokeColor=#999999;fontSize=11;align=left;spacingLeft=4;")
    else:
        s.arrow(X[a1], y, X[a2], text, dashed, color)
    y += 38

s.box(20, y - 10, 1400, 34, "<b>Ścieżka A — brak strony w bazie (np. pusta baza, pierwsze „Mars”)</b>", "rounded=0;html=1;fillColor=#ffe6cc;strokeColor=#d79b00;align=left;spacingLeft=8;")
y += 40
msg("Użytkownik", "Przeglądarka (SPA)", "zatwierdza „Mars” (formularz / przykład)")
msg("Przeglądarka (SPA)", "FastAPI", "GET /api/search?q=Mars&page=1&page_size=24 (no-store)")
msg("FastAPI", "FastAPI", "walidacja, normalizacja → klucz v1|q=mars|…")
msg("FastAPI", "SQLite", "SELECT kompletnej strony po cache_key")
msg("SQLite", "FastAPI", "brak  →  log [DB] brak kompletnej strony", True)
msg("FastAPI", "FastAPI", "blokada per klucz + ponowne sprawdzenie bazy")
msg("FastAPI", "NASA API /search", "GET /search?q=mars&media_type=image&page=1&page_size=24 (timeout, retry 429/5xx)", color="#d79b00")
msg("NASA API /search", "FastAPI", "200 Collection+JSON (items, total_hits)", True, "#d79b00")
msg("FastAPI", "SQLite", "1 transakcja: strona + upsert zdjęć (nasa_id) + powiązania, is_complete=1")
msg("FastAPI", "Przeglądarka (SPA)", "200 {items, total_hits, source: \"nasa\", cached_at}", True)
msg("Przeglądarka (SPA)", "Użytkownik", "„Źródło wyników — NASA API” + czas pobrania", True)
y += 10
s.box(20, y - 10, 1400, 34, "<b>Ścieżka B — kompletna strona w bazie („  MARS  ”, odświeżenie, restart)</b>", "rounded=0;html=1;fillColor=#d5e8d4;strokeColor=#82b366;align=left;spacingLeft=8;")
y += 40
msg("Użytkownik", "Przeglądarka (SPA)", "zatwierdza „  MARS  ” ponownie")
msg("Przeglądarka (SPA)", "FastAPI", "GET /api/search?q=MARS… (zawsze trafia do API)")
msg("FastAPI", "SQLite", "SELECT strony + JOIN pozycji ORDER BY position")
msg("SQLite", "FastAPI", "24 pozycje w oryginalnej kolejności  →  log [DB] odczyt", True)
msg("FastAPI", "Przeglądarka (SPA)", "200 {source: \"database\", cached_at} — 0 żądań do NASA", True)
y += 10
s.box(20, y - 10, 1400, 34, "<b>Osobne pobieranie obrazu (każda karta ma własne żądanie, po zbliżeniu do ekranu)</b>", "rounded=0;html=1;fillColor=#fff2cc;strokeColor=#d6b656;align=left;spacingLeft=8;")
y += 40
msg("Przeglądarka (SPA)", "FastAPI", "GET /api/images/{id}/content?variant=thumb (miejsce w kolejce)")
msg("FastAPI", "Dysk (data/images)", "czy istnieje 0000000{id}-thumb.jpg?")
msg("Dysk (data/images)", "FastAPI", "nie", True)
msg("FastAPI", "NASA pliki", "GET https://images-assets.nasa.gov/…~thumb.jpg (host z białej listy)", color="#d79b00")
msg("NASA pliki", "FastAPI", "porcje bajtów (stream)", True, "#d79b00")
msg("FastAPI", "Przeglądarka (SPA)", "StreamingResponse: każda porcja od razu do przeglądarki", True)
msg("FastAPI", "Dysk (data/images)", "ta sama porcja do pliku .part → po sukcesie os.replace (atomowo)")
msg("Przeglądarka (SPA)", "FastAPI", "kolejne żądanie tego obrazu")
msg("FastAPI", "Dysk (data/images)", "plik istnieje")
msg("FastAPI", "Przeglądarka (SPA)", "FileResponse z dysku (bez NASA)", True)

xml = '<?xml version="1.0" encoding="UTF-8"?>\n<mxfile host="app.diagrams.net" agent="ScienceNet" version="24.0.0">' + a.xml() + e.xml() + s.xml() + "</mxfile>\n"
open(OUT, "w", encoding="utf-8").write(xml)
print("zapisano", OUT, len(xml))
