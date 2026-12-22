---
name: book-mindmap
description: Turns a book (PDF or EPUB) into colourful Polish mind maps for learning, saved as one PDF - an overview map of the whole book plus detailed maps per chapter, each preceded by a chapter summary, with icons and memory aids (acronym, rhyme, story, associations, self-check questions). Use when the user wants mind maps, a visual summary or study notes from a book or e-book file, in any source language.
---

# Książka → mapy myśli (PDF)

Cel: użytkownik uczy się szybciej z map myśli w stylu Tony'ego Buzana. Mapy są **zawsze po polsku**,
nawet gdy książka jest w innym języku. Wynik to jeden plik PDF:
1. **mapa całej książki** (jak spis treści),
2. **mapy szczegółowe**: co najmniej jedna na rozdział (dłuższe rozdziały dzielisz sam).

Skrypty są w `scripts/` obok tego pliku (`SKILL_DIR` poniżej). Wymagają tylko `pypdf`, `lxml`, `reportlab`.

## Krok 0. Poziom wiedzy użytkownika

Od poziomu zależy słowniczek pojęć pod każdą mapą. Ustal go z wiadomości użytkownika:
- **laik**: np. „jestem laikiem”, „nie znam tematu”, „dopiero zaczynam”, „dla początkującego”;
- **średni** (domyślny, gdy użytkownik nic nie napisał): „coś tam wiem”, „średnio”;
- **zaawansowany**: np. „znam temat”, „jestem w tym dobry”, „pracuję w tej branży”, „bez słowniczka”.
Nie dopytuj; jeśli nic nie wiadomo, przyjmij **średni** i powiedz w jednym zdaniu, jak to zmienić.
**Streszczenia rozdziałów** (strona ze streszczeniem w PDF tuż przed mapą rozdziału):
- **krótkie** (domyślne): ok. 150–250 słów + 3–5 najważniejszych wniosków;
- **długie**: gdy użytkownik prosi o „dłuższe / szczegółowe / pełne streszczenia”: ok. 400–700 słów + 5–8 wniosków;
- **brak**: „bez streszczeń”, „tylko mapy”.

Zapisz wybory w `WORK/settings.json` (`{"level": "laik|średni|zaawansowany", "summary": "krótkie|długie|brak"}`),
żeby przy wznowieniu pracy nad tą samą książką użyć tych samych ustawień (chyba że użytkownik poda nowe).

## Krok 1. Wyciągnij treść

```bash
python SKILL_DIR/scripts/extract_book.py "<książka.pdf|.epub>" <WORK>
```
- `<WORK>`: w aplikacji Claude np. `/home/claude/work`, w Claude Code folder `<nazwa książki>_mapy` obok książki.
- Powstaje `WORK/book.json` (tytuł, autor, spis treści, lista rozdziałów z liczbą słów) i `WORK/units/NN.txt`.
- Skrypt sam naprawia zepsute polskie znaki w starszych PDF-ach. Jeśli w tekście zostaną znaki `�`,
  odczytuj słowa z kontekstu.
- Jeśli PDF nie ma tekstu (skan), powiedz o tym użytkownikowi: ten skill nie robi OCR.

Pokaż użytkownikowi krótko listę rozdziałów i plan map (ile map, które rozdziały pomijasz), potem działaj
bez czekania, chyba że książka jest bardzo długa i trzeba ustalić, ile rozdziałów zrobić w tej rozmowie.

## Krok 2. Zaplanuj mapy

- Pomiń jednostki z `suggest_skip` (okładka, podziękowania, indeks, przypisy), chyba że mają sens merytoryczny.
  Wstęp, słowniczek czy dodatki z checklistami zwykle warto ująć (choćby jako jedną mapę).
- Jedna mapa na rozdział. **Podziel rozdział** na kilka map (`Rozdział 4 (1/3)` …), gdy ma > ok. 8 000 słów
  albo gdy jedna mapa wymagałaby > 7 głównych gałęzi lub > 45 węzłów. Dziel wg podrozdziałów (`sections` w book.json).
- Bardzo krótkie, powiązane fragmenty (< 800 słów) możesz połączyć w jedną mapę.

## Krok 3. Zbuduj każdą mapę (najważniejsza część)

Czytaj rozdział **w całości** (`units/NN.txt`, długie pliki fragmentami) i dopiero potem buduj mapę.
**Pracuj rozdział po rozdziale i zapisuj każdą mapę od razu do pliku** `WORK/maps/NN.json`
(np. `05.json`, `05b.json`). Dzięki temu długa książka nie przepełni kontekstu, a pracę można wznowić
w nowej rozmowie (sprawdź, które pliki w `maps/` już istnieją).

Zasady treści (Buzan):
- Środek: krótki temat mapy + ikona.
- **4–7 głównych gałęzi**, ułożonych w kolejności logicznej (czytane zgodnie z ruchem wskazówek zegara od „godziny 1”).
- Etykiety to **słowa kluczowe, 1–4 słowa**, nie zdania. Maks. ok. 30 znaków.
- Głębokość 2–4 poziomy, łącznie ok. 20–45 węzłów. Ważne: nazwy własne, liczby, definicje, kroki procesów, przykłady.
- Szczegół, który ma się utrwalić, daj jako osobny liść, nie dopisuj go do etykiety.
- Książka obcojęzyczna: tłumacz na polski; oryginalny termin dodaj w nawiasie, gdy jest standardem w branży.
- Ikony (emoji): w środku, przy każdej głównej gałęzi i przy ok. 1/3 ważnych podgałęzi. Wybieraj ikony
  **konkretne i obrazowe** (rzecz, zwierzę, akcja), które kojarzą się z treścią. Dostępne są tylko emoji z
  `SKILL_DIR/assets/icons.tsv` (szukaj po angielskiej nazwie: `grep -i "lock" SKILL_DIR/assets/icons.tsv`).

Ramka „Zapamiętaj” (`mnemonic`) na dole mapy angażuje inne kanały pamięci:
- `acronym`: pierwsze litery głównych gałęzi ułożone w zabawne zdanie lub słowo.
- `rhyme`: 2–4 wersowa rymowanka po polsku z kluczowymi pojęciami (`\n` między wersami).
- `story`: 3–5 zdań barwnej, absurdalnej historyjki, która prowadzi przez główne gałęzie po kolei
  (metoda łańcuchowa / pałac pamięci). Pojęcie z mapy w nawiasie przy obrazie.
- `associations`: 2–4 skojarzenia „pojęcie = obraz”.
- `questions`: 2–3 pytania do samosprawdzenia (aktywne przypominanie).

### Słowniczek pojęć (`glossary`) wg poziomu

Pole `glossary` to lista `{"term": "...", "def": "..."}`; renderer rysuje ją pod mapą w kolumnach.
Pojęcia wybieraj z mapy i z rozdziału, w kolejności pojawiania się na mapie. Definicje po polsku,
własnymi słowami (nie cytuj książki); przy książce obcojęzycznej podaj oryginalny termin w nawiasie.
- **laik**: 10–20 pojęć na mapę: każdy termin fachowy, skrót i nazwa własna z mapy. Definicja w 1–2
  prostych zdaniach, bez żargonu, najlepiej z analogią z życia albo przykładem z książki.
  Na samej mapie możesz dodać po jednym liściu-wyjaśnieniu przy najtrudniejszych pojęciach.
- **średni**: 4–8 kluczowych albo mniej oczywistych pojęć, definicja w jednym zdaniu.
- **zaawansowany**: bez słowniczka (pomiń pole `glossary`).
Mapa całej książki dostaje słowniczek najważniejszych pojęć całej książki: laik 8–12, średni ok. 5.

### Streszczenie (`summary`, `key_points`)

Gdy streszczenia są włączone, każda mapa rozdziału dostaje pole `summary` (tekst po polsku, akapity
oddzielone `\n\n`) i `key_points` (lista krótkich zdań). Renderer stawia je na osobnej stronie przed mapą.
- Pisz własnymi słowami, w czasie teraźniejszym, prozą (nie listą): o czym jest rozdział, główna teza,
  najważniejsze argumenty/kroki i przykłady z książki, wniosek. Bez cytowania dłuższych fragmentów.
- Streszczenie ma prowadzić do mapy: używaj tych samych pojęć co gałęzie główne, w tej samej kolejności.
- Poziom wiedzy dotyczy też streszczenia: dla laika objaśniaj pojęcia w biegu, dla zaawansowanego pisz zwięźlej.
- Mapa podzielona na kilka części: streszczenie tylko tej części. Mapa całej książki: streszczenie całej
  książki (krótkie ok. 250 słów, długie ok. 600).

### Różnorodność — każda mapa ma wyglądać inaczej

Mapy nie mogą być do siebie podobne jak spod sztancy: różnorodność pomaga pamięci (każdą mapę
zapamiętuje się jako osobny „obraz”). Dla każdej mapy świadomie dobierz:
- `style`:
  - `organic` — styl Buzana/iMindMap: falujące, zwężające się kolorowe gałęzie promieniście wokół
    dużego obrazka, nazwy gałęzi głównych pisane WZDŁUŻ gałęzi, duże ikony przy gałęziach. Domyślny.
  - `boxes` — styl „IQ Matrix”: ciemne pnie, nazwy w kolorowych ramkach. Dobry dla treści technicznych,
    klasyfikacji, list i procesów z wieloma szczegółami.
  - `classic` — spokojne drzewo lewo/prawo. Do bardzo gęstych map, rzadko.
  Nie używaj tego samego stylu w więcej niż 2 kolejnych mapach.
- `font`: `hand` (odręczne, domyślne dla organic), `marker` (flamaster), `comic` (domyślne dla boxes), `sans`.
- `icon` w środku: duży, charakterystyczny obraz-symbol tematu mapy (to „centralny obraz” Buzana).
- `decor`: 2–3 duże obrazki-skojarzenia rozmieszczane w wolnych miejscach mapy (np. ⏰ przy temacie czasu,
  🕷️ przy botnecie). Mają przypominać o kluczowych motywach albo o historyjce z ramki „Zapamiętaj”.
- `links`: 1–3 strzałki między powiązanymi węzłami z różnych gałęzi, z krótkim podpisem
  (`"label": "="`, `"skutek"`, `"broni przed"`). Pokazują związki przyczynowe, kontrasty, odpowiedniki.
  `from`/`to` to dokładne etykiety węzłów. Dodaj `"both": false` dla strzałki w jedną stronę.
- `highlight: true` na 1–2 najważniejszych węzłach (żółta „gwiazda” jak „NEW!” w mapach Buzana).
- Ikony przy węzłach: różne, konkretne, czasem zabawne; nie powtarzaj tej samej ikony na jednej mapie.

### Format pliku mapy (`maps/NN.json`)

```json
{"title": "Rozdział 1. Czym jest rootkit: TDL3",
 "subtitle": "Część I: Rootkity · str. 36–57",
 "style": "organic", "font": "hand",
 "center": "Rootkit TDL3", "icon": "🕳️",
 "decor": ["🎣", "💾"],
 "branches": [
   {"label": "Infekcja", "icon": "💉", "children": [
     {"label": "loader w sekcji .rsrc", "children": [{"label": "oryginał → rsrc.dat"}]},
     {"label": "tylko 32 bity", "icon": "⚠️", "highlight": true}
   ]}
 ],
 "links": [{"from": "tylko 32 bity", "to": "Wnioski", "label": "lekcja"}],
 "mnemonic": {"acronym": "…", "rhyme": "…\n…", "story": "…", "associations": ["…"], "questions": ["…"]},
 "glossary": [{"term": "Rootkit", "def": "złośliwy program, który ukrywa swoją obecność w systemie."}],
 "summary": "Pierwszy akapit…\n\nDrugi akapit…",
 "key_points": ["…", "…"]}
```
Opcjonalnie gałąź główna może mieć `"color": "#RRGGBB"`, a mapa `"palette": [...]`; domyślnie kolory
są dobierane z kilku żywych palet. Emoji złożone (z łącznikiem ZWJ, np. 🧑‍💻) i flagi nie są dostępne.

### Mapa całej książki (`maps/00_overview.json`)

Rób ją **na końcu**, gdy znasz już rozdziały. Środek: tytuł książki. Gałęzie główne: części książki
(lub 4–7 logicznych grup rozdziałów, gdy części brak). Podgałęzie: rozdziały skrótem po polsku, z ikoną,
ewentualnie z jednym liściem „główna myśl”. Ramka „Zapamiętaj” streszcza całą książkę.

## Krok 4. Narysuj PDF

```bash
python SKILL_DIR/scripts/render_mindmaps.py WORK/maps "<WORK>/<Tytuł> - mapy myśli.pdf"
```
- Pliki są czytane w kolejności nazw, więc `00_overview.json` trafia na pierwszą stronę.
- Jeśli skrypt wypisze „Brak ikon dla”, zamień te emoji na dostępne i uruchom ponownie.
- Sprawdź wzrokowo kilka stron (np. `pypdfium2` → PNG), czy nic na siebie nie nachodzi i czy mapy różnią się
  wyglądem; za długie etykiety skróć, nachodzące powiązania usuń.

## Krok 5. Oddaj wynik

- Aplikacja Claude: skopiuj PDF do `/mnt/user-data/outputs/` i podaj link.
- Claude Code: zostaw PDF obok książki (lub tam, gdzie wskaże użytkownik) i podaj ścieżkę.
Podsumuj krótko: jaki poziom wiedzy i rodzaj streszczeń przyjęto, ile map, które rozdziały pominięto i dlaczego, czy coś wymaga uwagi.

Ikony: OpenMoji (CC BY-SA 4.0). Czcionki: DejaVu Sans, Kalam, Architects Daughter, Comic Neue (OFL). Informacja o licencji ikon jest w stopce każdej strony.
