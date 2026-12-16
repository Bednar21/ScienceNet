# Karteczki do tablicy Miro — ScienceNet

Każdy wiersz to jedna karteczka. Kolory: żółty — działanie użytkownika, niebieski — co widzi, zielony — co robi system.
Wklej grupę wierszy do Miro (Ctrl+V na tablicy) — każdy wiersz stanie się osobną karteczką.

## 1. Start
- **Działanie użytkownika:** Dwuklik START.cmd, otwiera się portal
- **Co widzi:** Wyszukiwarka, przykłady, wskazówka o angielskich frazach
- **Co robi system:** Strona startowa NIE wysyła zapytań do NASA

## 2. Pierwsze wyszukanie
- **Działanie użytkownika:** Wpisuje „Mars” i zatwierdza
- **Co widzi:** „Źródło wyników — NASA API” i czas pobrania
- **Co robi system:** Brak strony w SQLite → NASA /search → atomowy zapis

## 3. Powtórka
- **Działanie użytkownika:** Zatwierdza „  MARS  ” ponownie
- **Co widzi:** „Źródło wyników — lokalna baza”, ta sama kolejność
- **Co robi system:** Normalizacja → ten sam klucz → odczyt z SQLite, 0 żądań do NASA

## 4. Przewijanie galerii
- **Działanie użytkownika:** Przewija w dół (karta Network otwarta)
- **Co widzi:** Karty pojawiają się niezależnie, szkielety, Ponów przy błędzie
- **Co robi system:** IntersectionObserver + kolejka 4 (lub 1); strumień → plik na dysku

## 5. Szczegóły
- **Działanie użytkownika:** Klika kartę
- **Co widzi:** Większy podgląd, metadane, autor, link do NASA
- **Co robi system:** Wariant preview pobierany dopiero tutaj; SPA bez przeładowania

## 6. Zapis (Create)
- **Działanie użytkownika:** „Zapisz w bibliotece” → formularz
- **Co widzi:** Komunikat „Wpis zapisany w bibliotece.”
- **Co robi system:** POST /api/entries → 201, wpis w SQLite

## 7. Biblioteka (Read)
- **Działanie użytkownika:** Szuka, filtruje po tagu
- **Co widzi:** Lista z miniaturami i datami
- **Co robi system:** GET /api/entries?q=&tag=

## 8. Edycja (Update)
- **Działanie użytkownika:** Edytuj → zmienia notatkę / zdjęcie
- **Co widzi:** „Zmiany zapisane w bazie.”
- **Co robi system:** PATCH /api/entries/{id} → 200, nowa data zmiany

## 9. Usunięcie (Delete)
- **Działanie użytkownika:** Usuń → potwierdza nazwę wpisu
- **Co widzi:** Wpis znika z listy, zdjęcia NASA zostają
- **Co robi system:** DELETE → 204, potem 404; dane NASA nietknięte

## 10. Restart
- **Działanie użytkownika:** STOP.cmd, START.cmd
- **Co widzi:** Wyniki i wpisy nadal są
- **Co robi system:** Ta sama baza data/sciencenet.db; obrazy z data/images
