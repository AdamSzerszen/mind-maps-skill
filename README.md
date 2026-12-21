# mind-maps-skill — książka → kolorowe mapy myśli

Skill dla **Claude** (aplikacja claude.ai / desktop oraz **Claude Code**), który z książki w formacie
**PDF lub EPUB** tworzy kolorowe **mapy myśli po polsku** do szybszej nauki — w stylu Tony'ego Buzana,
iMindMap i IQ Matrix. Wynikiem jest jeden plik PDF:

1. **mapa całej książki** (jak spis treści),
2. **mapy szczegółowe** — co najmniej jedna na rozdział (długie rozdziały Claude sam dzieli),
3. pod każdą mapą ramka **„Zapamiętaj”**: akronim, rymowanka, historyjka, skojarzenia, pytania kontrolne,
4. **słowniczek pojęć** dopasowany do Twojego poziomu wiedzy.

Książka może być w dowolnym języku — mapy zawsze są po polsku.

![Przykładowa mapa — styl organiczny](examples/preview-1.jpg)
![Przykładowa mapa — styl „ramki”](examples/preview-2.jpg)

## Co potrafi

- **Trzy style map**, zmieniane między mapami, żeby każda zapadała w pamięć jako osobny obraz:
  - `organic` — falujące, zwężające się gałęzie, napisy wzdłuż gałęzi, duży obraz w centrum (Buzan/iMindMap),
  - `boxes` — ciemne pnie i kolorowe ramki (IQ Matrix), dobre do treści technicznych,
  - `classic` — spokojne drzewo lewo/prawo, do bardzo gęstych map.
- Duże kolorowe ikony, obrazki-skojarzenia w wolnych miejscach, strzałki-powiązania między gałęziami,
  wyróżnienia „gwiazdką”, cztery czcionki (odręczna, flamaster, komiksowa, zwykła).
- **Poziom wiedzy** decyduje o słowniczku pojęć:
  - *laik* — 10–20 pojęć na mapę, prosto, z analogiami,
  - *średni* (domyślnie) — 4–8 kluczowych pojęć,
  - *zaawansowany* — bez słowniczka.
- Naprawia zepsute polskie znaki w starszych e-bookach PDF (czcionki bez mapy Unicode).
- Długie książki: każda mapa zapisuje się od razu do pliku, więc pracę można wznowić w nowej rozmowie
  („dokończ mapy”).

## Instalacja

### Aplikacja Claude (claude.ai / desktop)
1. Pobierz [`dist/book-mindmap.zip`](dist/book-mindmap.zip).
2. Ustawienia → *Capabilities* → włącz *Code execution and file creation*.
3. Ustawienia → *Capabilities* → *Skills* → **Upload skill** → wybierz `book-mindmap.zip`.

### Claude Code (CLI)
1. Skopiuj folder [`book-mindmap`](book-mindmap) do folderu skilli:
   - Windows: `%USERPROFILE%\.claude\skills\book-mindmap`
   - macOS / Linux: `~/.claude/skills/book-mindmap`

   ```bash
   git clone https://github.com/AdamSzerszen/mind-maps-skill.git
   cp -r mind-maps-skill/book-mindmap ~/.claude/skills/
   ```
2. Zainstaluj biblioteki Pythona: `pip install pypdf lxml reportlab pillow`

## Użycie

Wrzuć książkę (lub podaj ścieżkę w Claude Code) i napisz np.:

> Zrób mapy myśli z tej książki. Jestem laikiem w tym temacie.

> Zrób mapy myśli z `C:\Książki\algorytmy.epub`, znam temat dobrze — bez słowniczka.

> Zrób mapy tylko z rozdziałów 1–5.

Claude wyciągnie treść, przeczyta rozdział po rozdziale, zbuduje mapy i odda jeden PDF z zakładkami.

## Jak to działa

| Plik | Rola |
|---|---|
| [`book-mindmap/SKILL.md`](book-mindmap/SKILL.md) | instrukcje dla Claude: proces, zasady Buzana, różnorodność, mnemotechniki, słowniczek |
| [`book-mindmap/scripts/extract_book.py`](book-mindmap/scripts/extract_book.py) | PDF/EPUB → spis treści + tekst rozdziałów (`book.json`, `units/NN.txt`) |
| [`book-mindmap/scripts/render_mindmaps.py`](book-mindmap/scripts/render_mindmaps.py) | mapy w JSON → PDF (układ promienisty, style, ikony, ramki) |
| [`examples/example-maps.json`](examples/example-maps.json) | przykład formatu mapy → [`example.pdf`](examples/example.pdf) |

Skrypty można też uruchomić ręcznie:

```bash
python book-mindmap/scripts/extract_book.py ksiazka.pdf work/
python book-mindmap/scripts/render_mindmaps.py examples/example-maps.json mapy.pdf
```

Ograniczenia: brak OCR (skany bez warstwy tekstu nie są obsługiwane); emoji złożone (ZWJ) i flagi nie mają ikon.

## Licencje

- Kod (skrypty, SKILL.md): **MIT** — zob. [LICENSE](LICENSE).
- Ikony: [OpenMoji](https://openmoji.org) — **CC BY-SA 4.0** ([licencja](book-mindmap/assets/icons/LICENSE-OpenMoji.txt)).
  Każda strona wygenerowanego PDF zawiera informację o autorstwie ikon.
- Czcionki: DejaVu Sans (licencja Bitstream Vera/DejaVu), Kalam, Architects Daughter, Comic Neue
  (**SIL Open Font License**) — pliki licencji w [`book-mindmap/assets/fonts`](book-mindmap/assets/fonts).

---

*English summary:* a Claude skill that turns a PDF/EPUB book into colourful Polish mind maps (overview +
per-chapter maps) with icons, memory aids and a level-dependent glossary, rendered to a single PDF.
Install by uploading `dist/book-mindmap.zip` in Claude settings, or copy `book-mindmap/` into
`~/.claude/skills/` for Claude Code.
