"""Kontrola materiałów w docs/materialy: składnia XML, odwołania między elementami, CSV.

Uruchomienie:  .venv\\Scripts\\python.exe scripts\\sprawdz_materialy.py
Kod wyjścia 0 = wszystko poprawne, 1 = znaleziono problemy (wypisane poniżej).
"""

from __future__ import annotations

import csv
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MAT = ROOT / "docs" / "materialy"
BPMN = "{http://www.omg.org/spec/BPMN/20100524/MODEL}"
BPMNDI = "{http://www.omg.org/spec/BPMN/20100524/DI}"
problems: list[str] = []
report: list[str] = []


def fail(msg: str) -> None:
    problems.append(msg)


def check_drawio(path: Path) -> None:
    tree = ET.parse(path)
    diagrams = tree.getroot().findall("diagram")
    if not diagrams:
        fail(f"{path.name}: brak stron <diagram>")
    total_cells = total_edges = 0
    for d in diagrams:
        cells = d.findall(".//mxCell")
        ids = [c.get("id") for c in cells]
        if len(ids) != len(set(ids)):
            fail(f"{path.name}/{d.get('name')}: zduplikowane id komórek")
        idset = set(ids)
        for c in cells:
            for attr in ("parent", "source", "target"):
                ref = c.get(attr)
                if ref is not None and ref not in idset:
                    fail(f"{path.name}/{d.get('name')}: {c.get('id')} -> nieistniejący {attr}={ref}")
            if c.get("vertex") == "1" and c.find("mxGeometry") is None:
                fail(f"{path.name}/{d.get('name')}: kształt {c.get('id')} bez geometrii")
        total_cells += len(cells)
        total_edges += sum(1 for c in cells if c.get("edge") == "1")
    report.append(f"{path.name}: {len(diagrams)} strony ({', '.join(d.get('name') for d in diagrams)}), "
                  f"{total_cells} komórek, {total_edges} połączeń — OK")


def check_bpmn(path: Path) -> None:
    root = ET.parse(path).getroot()
    all_ids = {el.get("id") for el in root.iter() if el.get("id")}
    process = root.find(f"{BPMN}process")
    if process is None:
        fail(f"{path.name}: brak <process>")
        return
    node_tags = {"startEvent", "endEvent", "task", "exclusiveGateway", "intermediateThrowEvent", "userTask", "serviceTask"}
    nodes = {el.get("id"): el for el in process if el.tag.removeprefix(BPMN) in node_tags}
    flows = {el.get("id"): el for el in process if el.tag == f"{BPMN}sequenceFlow"}
    kinds = {el.tag.removeprefix(BPMN) for el in nodes.values()}
    for needed in ("startEvent", "endEvent", "task", "exclusiveGateway"):
        if needed not in kinds:
            fail(f"{path.name}: brak elementu {needed}")
    for fid, f in flows.items():
        for attr in ("sourceRef", "targetRef"):
            if f.get(attr) not in nodes:
                fail(f"{path.name}: przepływ {fid} -> nieistniejący {attr}={f.get(attr)}")
        if nodes.get(f.get("sourceRef")) is not None:
            outs = [o.text for o in nodes[f.get("sourceRef")].findall(f"{BPMN}outgoing")]
            if fid not in outs:
                fail(f"{path.name}: {f.get('sourceRef')} nie deklaruje outgoing {fid}")
        if nodes.get(f.get("targetRef")) is not None:
            ins = [i.text for i in nodes[f.get("targetRef")].findall(f"{BPMN}incoming")]
            if fid not in ins:
                fail(f"{path.name}: {f.get('targetRef')} nie deklaruje incoming {fid}")
    for nid, n in nodes.items():
        tag = n.tag.removeprefix(BPMN)
        ins, outs = len(n.findall(f"{BPMN}incoming")), len(n.findall(f"{BPMN}outgoing"))
        if tag == "startEvent" and (ins or not outs):
            fail(f"{path.name}: zdarzenie startowe {nid} ma złe połączenia")
        if tag == "endEvent" and (outs or not ins):
            fail(f"{path.name}: zdarzenie końcowe {nid} ma złe połączenia")
        if tag == "exclusiveGateway":
            if outs < 2:
                fail(f"{path.name}: bramka {nid} ma mniej niż 2 wyjścia")
            for fid in (o.text for o in n.findall(f"{BPMN}outgoing")):
                if not (flows[fid].get("name") or "").strip():
                    fail(f"{path.name}: wyjście bramki {fid} nie jest opisane")
        if tag not in ("startEvent", "endEvent") and (not ins or not outs):
            fail(f"{path.name}: element {nid} nie jest połączony")
    lane_refs = [r.text for r in process.iter(f"{BPMN}flowNodeRef")]
    for ref in lane_refs:
        if ref not in nodes:
            fail(f"{path.name}: tor odwołuje się do nieistniejącego {ref}")
    if set(lane_refs) != set(nodes):
        fail(f"{path.name}: nie każdy element jest przypisany do toru")
    di_refs = [el.get("bpmnElement") for el in root.iter() if el.tag in (f"{BPMNDI}BPMNShape", f"{BPMNDI}BPMNEdge", f"{BPMNDI}BPMNPlane")]
    for ref in di_refs:
        if ref not in all_ids:
            fail(f"{path.name}: element graficzny DI -> nieistniejący {ref}")
    missing = (set(nodes) | set(flows)) - set(di_refs)
    if missing:
        fail(f"{path.name}: brak grafiki DI dla: {', '.join(sorted(missing))}")
    for e in root.iter(f"{BPMNDI}BPMNEdge"):
        if len(e.findall("{http://www.omg.org/spec/DD/20100524/DI}waypoint")) < 2:
            fail(f"{path.name}: krawędź {e.get('id')} ma mniej niż 2 punkty")
    report.append(f"{path.name}: {len(nodes)} elementów (zdarzenia, zadania, bramki), {len(flows)} przepływów, "
                  f"{len(di_refs)} elementów DI — OK")


def check_csv(path: Path, required: list[str]) -> None:
    raw = path.read_bytes()
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        fail(f"{path.name}: plik nie jest w UTF-8")
        return
    rows = list(csv.reader(text.splitlines()))
    header, body = rows[0], rows[1:]
    for col in required:
        if col not in header:
            fail(f"{path.name}: brak kolumny {col}")
    for n, row in enumerate(body, start=2):
        if len(row) != len(header):
            fail(f"{path.name}: wiersz {n} ma {len(row)} kolumn zamiast {len(header)}")
        for col in required:
            if col in header and not row[header.index(col)].strip() and col not in ("Parent Id", "Acceptance Criteria"):
                fail(f"{path.name}: wiersz {n} — puste pole {col}")
    report.append(f"{path.name}: {len(header)} kolumn, {len(body)} wierszy, liczba kolumn stała — OK")


def main() -> int:
    check_drawio(MAT / "ScienceNet.drawio")
    check_bpmn(MAT / "proces-wyszukiwania.bpmn")
    check_csv(MAT / "jira.csv", ["Issue Id", "Issue Type", "Summary", "Priority", "Status", "Description"])
    check_csv(MAT / "asana.csv", ["Name", "Section/Column", "Description", "Priority", "Completed"])
    check_csv(MAT / "miro-karteczki.csv", ["Etap", "Rodzaj", "Tekst karteczki"])
    ET.parse(MAT / "miro-mapa-sciezki.svg")
    report.append("miro-mapa-sciezki.svg: poprawny XML/SVG — OK")
    for line in report:
        print("OK  ", line)
    for p in problems:
        print("BŁĄD", p)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
