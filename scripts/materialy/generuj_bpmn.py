"""Generator BPMN 2.0 (z BPMN DI) procesu wyszukiwania ScienceNet."""
# Uruchomienie z katalogu projektu: .venv\Scripts\python scripts\materialy\generuj_bpmn.py docs\materialy\proces-wyszukiwania.bpmn
import sys
from xml.sax.saxutils import escape, quoteattr

OUT = sys.argv[1]
TASK_W, TASK_H, GW, EV = 120, 80, 50, 36
LANES = [
    ("Lane_User", "Użytkownik i przeglądarka (SPA)", 40, 200),
    ("Lane_Api", "API ScienceNet (FastAPI + SQLite)", 240, 230),
    ("Lane_Nasa", "NASA Image and Video Library", 470, 230),
]
POOL_X, POOL_W = 60, 2160

# (typ, id, nazwa, tor, cx, cy, dokumentacja)
NODES = [
    ("start", "Start_Submit", "Zatwierdzenie wyszukiwania (formularz, przykład lub strona)", "Lane_User", 200, 140,
     "Użytkownik świadomie zatwierdza frazę. Strona startowa nie wysyła zapytania w tle."),
    ("task", "Task_Validate", "Walidacja i normalizacja frazy, lat i strony", "Lane_Api", 300, 355,
     "Usunięcie skrajnych spacji, scalenie białych znaków, małe litery; jednoznaczny klucz z frazy, filtrów, typu mediów, strony i rozmiaru."),
    ("gateway", "Gw_Valid", "Parametry poprawne?", "Lane_Api", 470, 355, ""),
    ("end", "End_Invalid", "Błąd 422 — bez kontaktu z NASA", "Lane_User", 470, 140, ""),
    ("task", "Task_CheckDb", "Sprawdzenie kompletnej strony w SQLite (po kluczu)", "Lane_Api", 620, 355,
     "Pusta baza oznacza brak strony — nie istnieje flaga „pierwsze uruchomienie”."),
    ("gateway", "Gw_Found", "Kompletna i niewygasła strona?", "Lane_Api", 790, 355, ""),
    ("task", "Task_Lock", "Blokada klucza i ponowne sprawdzenie bazy", "Lane_Api", 940, 355,
     "Równoczesne identyczne zapytania czekają na jedno pobranie."),
    ("gateway", "Gw_Again", "Strona zapisana w międzyczasie?", "Lane_Api", 1100, 355, ""),
    ("task", "Task_Fetch", "Pobranie wyłącznie potrzebnej strony z NASA /search", "Lane_Nasa", 1100, 585,
     "Skończone limity czasu, ponowienia tylko dla błędów przejściowych (transport, 429, 5xx) z uwzględnieniem Retry-After. Bez otwartej transakcji zapisu."),
    ("gateway", "Gw_ResponseOk", "Odpowiedź poprawna?", "Lane_Nasa", 1280, 585, ""),
    ("task", "Task_ShowError", "Komunikat o błędzie; zapisane wyniki dalej działają", "Lane_User", 1280, 140,
     "Błąd nie jest zapisywany jako „brak wyników”."),
    ("enderror", "End_Error", "Błąd pokazany użytkownikowi", "Lane_User", 1420, 140, ""),
    ("task", "Task_Store", "Atomowy zapis strony, zdjęć (deduplikacja nasa_id) i powiązań", "Lane_Api", 1460, 355,
     "Jedna transakcja: search_pages + upsert images + search_page_items; pusty wynik ważny 15 minut."),
    ("task", "Task_ReadDb", "Odczyt strony z SQLite w oryginalnej kolejności", "Lane_Api", 1640, 355,
     "Zero żądań do NASA, także po restarcie i odświeżeniu przeglądarki."),
    ("task", "Task_Show", "Wyświetlenie wyników i źródła (NASA API / lokalna baza)", "Lane_User", 1820, 140,
     "Pokazywane są items, total_hits, page, page_size, source i cached_at."),
    ("task", "Task_Thumbs", "Leniwe ładowanie miniatur — osobne żądanie dla każdego obrazu", "Lane_User", 1990, 140,
     "IntersectionObserver + kolejka (limit 4 lub 1). Brak pliku na dysku: strumień z NASA z zapisem .part i atomową publikacją."),
    ("end", "End_Ok", "Wyniki wyświetlone", "Lane_User", 2140, 140, ""),
]

# Ręczne położenie etykiet (x, y, szer., wys.) tam, gdzie domyślne nachodziłyby na linie.
LABEL_AT = {
    "End_Invalid": (494, 126, 130, 28),
    "Gw_Again": (1130, 384, 130, 28),
    "Flow_3": (478, 268, 180, 28),
    "Flow_13": (1112, 480, 160, 42),
}

# (id, źródło, cel, nazwa, warunek, punkty)
FLOWS = [
    ("Flow_1", "Start_Submit", "Task_Validate", "GET /api/search", None, [(218, 140), (300, 140), (300, 315)]),
    ("Flow_2", "Task_Validate", "Gw_Valid", "", None, [(360, 355), (445, 355)]),
    ("Flow_3", "Gw_Valid", "End_Invalid", "Nie (pusta fraza, zły rok lub zakres)", "parametry niepoprawne", [(470, 330), (470, 158)]),
    ("Flow_4", "Gw_Valid", "Task_CheckDb", "Tak", "parametry poprawne", [(495, 355), (560, 355)]),
    ("Flow_5", "Task_CheckDb", "Gw_Found", "", None, [(680, 355), (765, 355)]),
    ("Flow_6", "Gw_Found", "Task_ReadDb", "Tak — źródło: baza", "strona kompletna i niewygasła", [(790, 330), (790, 265), (1660, 265), (1660, 315)]),
    ("Flow_7", "Gw_Found", "Task_Lock", "Nie", "brak strony lub pusty wynik wygasł", [(815, 355), (880, 355)]),
    ("Flow_8", "Task_Lock", "Gw_Again", "", None, [(1000, 355), (1075, 355)]),
    ("Flow_9", "Gw_Again", "Task_ReadDb", "Tak", "inne żądanie zapisało stronę", [(1100, 330), (1100, 285), (1610, 285), (1610, 315)]),
    ("Flow_10", "Gw_Again", "Task_Fetch", "Nie — wyjście do NASA", "strony nadal brak", [(1100, 380), (1100, 545)]),
    ("Flow_11", "Task_Fetch", "Gw_ResponseOk", "", None, [(1160, 585), (1255, 585)]),
    ("Flow_12", "Gw_ResponseOk", "Task_Store", "Tak (200, poprawny JSON)", "odpowiedź poprawna", [(1305, 585), (1460, 585), (1460, 395)]),
    ("Flow_13", "Gw_ResponseOk", "Task_ShowError", "Nie (transport, 429, 5xx, zły JSON) — bez zapisu", "błąd NASA", [(1280, 560), (1280, 180)]),
    ("Flow_14", "Task_ShowError", "End_Error", "", None, [(1340, 140), (1402, 140)]),
    ("Flow_15", "Task_Store", "Task_Show", "source=nasa", None, [(1520, 355), (1545, 355), (1545, 205), (1820, 205), (1820, 180)]),
    ("Flow_16", "Task_ReadDb", "Task_Show", "source=database", None, [(1700, 355), (1790, 355), (1790, 180)]),
    ("Flow_17", "Task_Show", "Task_Thumbs", "", None, [(1880, 140), (1930, 140)]),
    ("Flow_18", "Task_Thumbs", "End_Ok", "", None, [(2050, 140), (2122, 140)]),
]

incoming = {n[1]: [] for n in NODES}
outgoing = {n[1]: [] for n in NODES}
for f in FLOWS:
    outgoing[f[1]].append(f[0])
    incoming[f[2]].append(f[0])

proc = []
proc.append('<laneSet id="LaneSet_1">')
for lid, lname, *_ in LANES:
    proc.append(f'<lane id="{lid}" name={quoteattr(lname)}>')
    proc += [f"<flowNodeRef>{n[1]}</flowNodeRef>" for n in NODES if n[3] == lid]
    proc.append("</lane>")
proc.append("</laneSet>")
TAG = {"start": "startEvent", "task": "task", "gateway": "exclusiveGateway", "end": "endEvent", "enderror": "endEvent"}
for typ, nid, name, lane, cx, cy, doc in NODES:
    tag = TAG[typ]
    inner = f"<documentation>{escape(doc)}</documentation>" if doc else ""
    inner += "".join(f"<incoming>{i}</incoming>" for i in incoming[nid])
    inner += "".join(f"<outgoing>{o}</outgoing>" for o in outgoing[nid])
    if typ == "enderror":
        inner += '<errorEventDefinition id="ErrDef_1" errorRef="Error_Nasa"/>'
    proc.append(f"<{tag} id={quoteattr(nid)} name={quoteattr(name)}>{inner}</{tag}>")
for fid, s, t, name, cond, _ in FLOWS:
    c = f'<conditionExpression xsi:type="tFormalExpression">{escape(cond)}</conditionExpression>' if cond else ""
    proc.append(f"<sequenceFlow id={quoteattr(fid)} name={quoteattr(name)} sourceRef={quoteattr(s)} targetRef={quoteattr(t)}>{c}</sequenceFlow>")

di = []
pool_h = LANES[-1][2] + LANES[-1][3] - LANES[0][2]
di.append(f'<bpmndi:BPMNShape id="Participant_1_di" bpmnElement="Participant_1" isHorizontal="true"><dc:Bounds x="{POOL_X}" y="{LANES[0][2]}" width="{POOL_W}" height="{pool_h}"/></bpmndi:BPMNShape>')
for lid, _, y, h in LANES:
    di.append(f'<bpmndi:BPMNShape id="{lid}_di" bpmnElement="{lid}" isHorizontal="true"><dc:Bounds x="{POOL_X + 30}" y="{y}" width="{POOL_W - 30}" height="{h}"/></bpmndi:BPMNShape>')
for typ, nid, name, lane, cx, cy, doc in NODES:
    w, h = {"task": (TASK_W, TASK_H), "gateway": (GW, GW)}.get(typ, (EV, EV))
    extra = ' isMarkerVisible="true"' if typ == "gateway" else ""
    label = ""
    if typ != "task":
        lx, ly, lw, lh = LABEL_AT.get(nid, (cx - 60, cy + h / 2 + 4, 120, 40))
        label = f'<bpmndi:BPMNLabel><dc:Bounds x="{lx:g}" y="{ly:g}" width="{lw}" height="{lh}"/></bpmndi:BPMNLabel>'
    di.append(f'<bpmndi:BPMNShape id="{nid}_di" bpmnElement="{nid}"{extra}><dc:Bounds x="{cx - w / 2:g}" y="{cy - h / 2:g}" width="{w}" height="{h}"/>{label}</bpmndi:BPMNShape>')
for fid, s, t, name, cond, pts in FLOWS:
    wp = "".join(f'<di:waypoint x="{x}" y="{y}"/>' for x, y in pts)
    lbl = ""
    if name:
        # Etykieta nad środkiem najdłuższego odcinka (nie nachodzi na zadania).
        segs = list(zip(pts, pts[1:]))
        (x1, y1), (x2, y2) = max(segs, key=lambda s: abs(s[0][0] - s[1][0]) + abs(s[0][1] - s[1][1]))
        mx, my = (x1 + x2) / 2, (y1 + y2) / 2
        w = min(180, 7 * len(name) + 10)
        h = 14 * (1 + (7 * len(name) + 10) // 180)
        if y1 == y2:
            bx, by = mx - w / 2, my - h - 4
        else:
            bx, by = mx + 6, my - h / 2
        bx, by, w, h = LABEL_AT.get(fid, (bx, by, w, h))
        lbl = f'<bpmndi:BPMNLabel><dc:Bounds x="{bx:g}" y="{by:g}" width="{w}" height="{h}"/></bpmndi:BPMNLabel>'
    di.append(f'<bpmndi:BPMNEdge id="{fid}_di" bpmnElement="{fid}">{wp}{lbl}</bpmndi:BPMNEdge>')

xml = f'''<?xml version="1.0" encoding="UTF-8"?>
<definitions xmlns="http://www.omg.org/spec/BPMN/20100524/MODEL"
  xmlns:bpmndi="http://www.omg.org/spec/BPMN/20100524/DI"
  xmlns:dc="http://www.omg.org/spec/DD/20100524/DC"
  xmlns:di="http://www.omg.org/spec/DD/20100524/DI"
  xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
  id="Definitions_ScienceNet" targetNamespace="https://sciencenet.local/bpmn"
  exporter="ScienceNet (generator projektu)" exporterVersion="1.0">
<error id="Error_Nasa" name="NASA niedostępna lub błędna odpowiedź" errorCode="NASA_ERROR"/>
<collaboration id="Collaboration_1">
<participant id="Participant_1" name="ScienceNet — wyszukiwanie zdjęć NASA" processRef="Process_Search"/>
</collaboration>
<process id="Process_Search" name="Wyszukiwanie: najpierw SQLite, potem NASA" isExecutable="false">
{chr(10).join(proc)}
</process>
<bpmndi:BPMNDiagram id="BPMNDiagram_1" name="Proces wyszukiwania">
<bpmndi:BPMNPlane id="BPMNPlane_1" bpmnElement="Collaboration_1">
{chr(10).join(di)}
</bpmndi:BPMNPlane>
</bpmndi:BPMNDiagram>
</definitions>
'''
open(OUT, "w", encoding="utf-8").write(xml)
print("zapisano", OUT, len(NODES), "węzłów", len(FLOWS), "przepływów")
