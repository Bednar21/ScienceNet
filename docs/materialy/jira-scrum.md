# ScienceNet w Jira Software (Scrum)

Plik importu: [jira-scrum.csv](jira-scrum.csv) — **9 epików, 41 zgłoszeń (20 User Stories, 21 zadań), 182 SP, 7 sprintów**.
Zakres wynika wyłącznie z istniejącego kodu, historii commitów i dokumentacji. Sprint 7 zawiera
sprawdzone braki (np. zrzuty bez przycisku „Przetłumacz”, ERD bez tabeli `translations`, ZIP bez plików
tłumaczenia) oraz jedno usprawnienie oznaczone etykietą `propozycja` (CI na GitHubie).

> Sprinty 1–6 to **logiczne etapy** odtworzone z historii repozytorium (prace z 16–17.12.2026), a nie rzeczywisty
> kalendarz zespołu. Zgłoszenia z tych sprintów mają status `Done`, sprint 7 — `To Do`.

## Epiki

| Id | Epik | SP |
|---|---|---|
| E1 | Infrastruktura i uruchamianie | 21 |
| E2 | Wyszukiwanie zdjęć NASA | 29 |
| E3 | Obrazy i galeria | 18 |
| E4 | Szczegóły zdjęcia i tłumaczenie opisów | 13 |
| E5 | Moja biblioteka | 17 |
| E6 | Interfejs 2.0 i tło kosmiczne | 27 |
| E7 | Bezpieczeństwo i niezawodność | 10 |
| E8 | Jakość i testy | 27 |
| E9 | Dokumentacja i materiały projektowe | 20 |

Warstwy oznaczają etykiety: `backend`, `frontend`, `baza-danych`, `testy`, `bezpieczenstwo`, `dokumentacja`,
`infrastruktura` (+ wspólna `sciencenet`).

## Sprinty

| Sprint | Cel | Zgłoszenia | SP | Stan |
|---|---|---|---|---|
| SN Sprint 1 – Fundament i wyszukiwanie | środowisko, model danych, klient NASA, „najpierw SQLite” | SN-1…SN-6 | 26 | Done |
| SN Sprint 2 – Obrazy i API biblioteki | strumieniowanie, bezpieczeństwo adresów, CRUD API, pytest | SN-7…SN-10 | 26 | Done |
| SN Sprint 3 – Frontend SPA | wyszukiwarka, galeria, szczegóły, biblioteka, dostępność, E2E | SN-11…SN-20 | 46 | Done |
| SN Sprint 4 – Dostarczenie i dokumentacja | START/STOP/TEST/DEMO/LOGI, test na żywo, dokumentacja, ZIP, GitHub | SN-21…SN-26 | 29 | Done |
| SN Sprint 5 – Interfejs 2.0 i tło kosmiczne | motyw aerospace, pasek statusu, tło Canvas, wydajność | SN-27…SN-31 | 24 | Done |
| SN Sprint 6 – Opisy PL/EN | przycisk „Przetłumacz”, endpoint i tabela tłumaczeń, testy | SN-32…SN-35 | 16 | Done |
| SN Sprint 7 – Domknięcie dokumentacji i usprawnienia | zrzuty, ERD, Asana, STATUS, ZIP, CI (propozycja) | SN-36…SN-41 | 15 | To Do |

Średnia prędkość sprintów 1–6: ok. 28 SP.

## Import (Jira Cloud, projekt Scrum)

1. Utwórz projekt **Scrum** (np. klucz `SN`). Szablon zespołowy (team-managed) i firmowy (company-managed)
   obsługują `Parent Id` dla epików.
2. *Filtry/⋯ → Importuj zgłoszenia z CSV* (albo *⚙ → System → Import zewnętrzny → CSV*), kodowanie **UTF-8**,
   separator przecinek.
3. Mapowanie kolumn:

| Kolumna CSV | Pole Jira |
|---|---|
| `Issue Id` / `Parent Id` | Issue Id / Parent Id (powiązanie zgłoszenie → epik) |
| `Issue Type` | Issue Type (`Epic`, `Story`, `Task`) |
| `Summary`, `Description` | Summary, Description (opis w notacji wiki Jira: User Story, opis, kryteria, sprint) |
| `Acceptance Criteria` | pole „Acceptance Criteria”, jeśli istnieje — w przeciwnym razie pomiń (kryteria są już w opisie) |
| `Priority` | Priority (`Highest`, `High`, `Medium`, `Low`) |
| `Story Points` | Story Points (w projektach zespołowych: *Story point estimate*) |
| `Sprint` | Sprint |
| `Status` | Status (`Done`, `In Progress`, `To Do` → statusy przepływu projektu) |
| `Labels` (4 kolumny) | Labels |

4. Jeśli kreator nie utworzy sprintów z kolumny `Sprint`, utwórz je ręcznie w backlogu pod nazwami z tabeli
   powyżej i przeciągnij zgłoszenia według kolumny `Sprint` (nazwa jest też na końcu opisu). Sprinty 1–6 zakończ
   z zadaniami `Done`; sprint 7 zostaw jako aktywny lub przyszły.

## Bezpośrednie połączenie z Jira

Claude Code w tym projekcie nie ma integracji z Jira. Aby zgłoszenia mogły być tworzone bezpośrednio:
claude.ai → *Settings → Connectors* → **Atlassian** → autoryzacja w przeglądarce, potem ponowne uruchomienie
sesji Claude Code. Logowania nie wykonuje się za użytkownika, a token API nie jest potrzebny w plikach projektu.
