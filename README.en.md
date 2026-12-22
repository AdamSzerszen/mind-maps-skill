# mind-maps-skill — book → colourful mind maps

🇵🇱 [Polska wersja](README.md) · 🇬🇧 English

A skill for **Claude** (claude.ai web/desktop app and **Claude Code**) that turns a book in **PDF or EPUB**
format into colourful **mind maps** for faster learning — in the style of Tony Buzan, iMindMap and
IQ Matrix. The result is a single PDF file:

1. an **overview map of the whole book** (like a table of contents),
2. **detailed maps** — at least one per chapter (Claude splits long chapters on its own),
3. under every map a **“Remember”** panel: acronym, rhyme, short story, associations, self-check questions,
4. a **glossary of terms** matched to your level of knowledge,
5. a **chapter summary** on the page before each map (short by default; ask for longer ones or turn them off: “no summaries”).

The book can be in any language. **Maps are written in Polish** (the skill was built for Polish readers);
to get maps in another language, change the “always in Polish” rule at the top of
[`book-mindmap/SKILL.md`](book-mindmap/SKILL.md) — the renderer itself is language-independent.

![Example map — organic style](examples/preview-1.jpg)
![Example map — “boxes” style](examples/preview-2.jpg)
![Example chapter summary page](examples/preview-summary.jpg)

## Features

- **Three map styles**, varied from map to map so each one is remembered as a separate picture:
  - `organic` — wavy, tapering branches, branch names written along the branches, a big central image (Buzan/iMindMap),
  - `boxes` — dark trunks and coloured boxes (IQ Matrix), good for technical content,
  - `classic` — a calm left/right tree for very dense maps.
- Big colourful icons, decorative association pictures in free spaces, cross-link arrows between branches,
  “starburst” highlights, four fonts (handwritten, marker, comic, plain).
- **Knowledge level** controls the glossary:
  - *beginner* (“laik”) — 10–20 terms per map, plain language, with analogies,
  - *intermediate* (“średni”, default) — 4–8 key terms,
  - *advanced* (“zaawansowany”) — no glossary.
- Repairs broken Polish characters in older PDF e-books (fonts without a Unicode map).
- Long books: every map is saved to a file right away, so work can be resumed in a new conversation
  (“finish the maps” / „dokończ mapy”).

## Getting the project onto your disk

The skill files don't land on your computer by themselves. Make a local copy in one of two ways:

- **git** (easy to update later with `git pull`):

  ```bash
  git clone https://github.com/AdamSzerszen/mind-maps-skill.git
  ```
  On Windows, e.g. into a folder of your choice: `git clone https://github.com/AdamSzerszen/mind-maps-skill.git C:\GIT\mind-maps-skill`
- **without git:** on the repository page click **Code → Download ZIP** and unpack it.

For the Claude app you only upload `dist/book-mindmap.zip`; for Claude Code you copy the `book-mindmap` folder
(see below).

## Installation

### Claude app (claude.ai / desktop)
1. Download [`dist/book-mindmap.zip`](dist/book-mindmap.zip).
2. Settings → *Capabilities* → enable *Code execution and file creation*.
3. Go to [claude.ai/customize/skills](https://claude.ai/customize/skills) → **+** → *Upload a skill* → choose `book-mindmap.zip`.

### Claude Code (CLI)
1. Copy the [`book-mindmap`](book-mindmap) folder into your skills folder:
   - Windows: `%USERPROFILE%\.claude\skills\book-mindmap`
   - macOS / Linux: `~/.claude/skills/book-mindmap`

   ```bash
   git clone https://github.com/AdamSzerszen/mind-maps-skill.git
   cp -r mind-maps-skill/book-mindmap ~/.claude/skills/
   ```
2. Install the Python libraries: `pip install pypdf lxml reportlab pillow`

## Usage

Upload a book (or give its path in Claude Code) and write, for example:

> Make mind maps from this book. I'm a complete beginner in this topic.

> Make mind maps from `C:\Books\algorithms.epub`. I know the topic well — no glossary.

> Make maps only for chapters 1–5.

Claude extracts the text, reads the book chapter by chapter, builds the maps and returns one PDF with bookmarks.

## How it works

| File | Purpose |
|---|---|
| [`book-mindmap/SKILL.md`](book-mindmap/SKILL.md) | instructions for Claude: workflow, Buzan rules, variety, mnemonics, glossary |
| [`book-mindmap/scripts/extract_book.py`](book-mindmap/scripts/extract_book.py) | PDF/EPUB → table of contents + chapter text (`book.json`, `units/NN.txt`) |
| [`book-mindmap/scripts/render_mindmaps.py`](book-mindmap/scripts/render_mindmaps.py) | maps in JSON → PDF (radial layout, styles, icons, panels) |
| [`examples/example-maps.json`](examples/example-maps.json) | example of the map format → [`example.pdf`](examples/example.pdf) |

The scripts can also be run by hand:

```bash
python book-mindmap/scripts/extract_book.py book.pdf work/
python book-mindmap/scripts/render_mindmaps.py examples/example-maps.json maps.pdf
```

Limitations: no OCR (scanned books without a text layer are not supported); composite emoji (ZWJ
sequences) and flags have no icons.

## Licenses

- Code (scripts, SKILL.md): **MIT** — see [LICENSE](LICENSE).
- Icons: [OpenMoji](https://openmoji.org) — **CC BY-SA 4.0** ([license](book-mindmap/assets/LICENSE-OpenMoji.txt)).
  Every page of a generated PDF credits the icon authors.
- Fonts: DejaVu Sans (Bitstream Vera/DejaVu license), Kalam, Architects Daughter, Comic Neue
  (**SIL Open Font License**) — license files in [`book-mindmap/assets/fonts`](book-mindmap/assets/fonts).
