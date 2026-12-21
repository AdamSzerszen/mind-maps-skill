#!/usr/bin/env python3
"""Extract a book (PDF or EPUB) into chapter text files + a JSON index.

Usage:  python extract_book.py BOOK.(pdf|epub) OUT_DIR

Writes:
  OUT_DIR/book.json        metadata, TOC tree and the list of units (chapters)
  OUT_DIR/units/NN.txt     plain text of each unit
Prints a short human-readable summary.
Dependencies: pypdf (PDF), lxml (EPUB) - both preinstalled in Claude's sandbox.
"""
import json, os, re, sys, zipfile, posixpath
from urllib.parse import unquote

PART_RE = re.compile(r'^\s*(część|czesc|part|tom|księga|ksiega|book|section|teil|partie)\b', re.I)
SKIP_RE = re.compile(
    r'(okładka|strona tytułowa|strona redakcyjna|spis treści|skorowidz|indeks|przypisy|podziękowania|'
    r'o autorach?|o autorze|bibliografia|literatura|dedykacja|'
    r'^cover|title page|copyright|contents|^index|acknowledg|about the authors?|bibliography|^notes$|dedication)', re.I)
MIN_WORDS = 150


def clean(txt):
    txt = txt.replace('\u00ad', '')                       # soft hyphens
    txt = re.sub(r'(\w)-\n(\w)', r'\1\2', txt)            # hyphenated line breaks
    txt = re.sub(r'[ \t]+', ' ', txt)
    txt = re.sub(r'\n{3,}', '\n\n', txt)
    return txt.strip()


# ---------------------------------------------------------------- broken-font repair
# Some PDFs (e.g. older Helion e-books) embed fonts without a Unicode map, so Polish
# letters come out as glyph ids like "si/g218". We learn id -> letter from a list of
# common Polish words. Ids standing alone are bullets/symbols.
GLYPH_RE = re.compile(r'/g(\d+)')
PL_LEXICON = set('''
się że już może można będzie będą są także też więc między ponieważ jeśli jeżeli właśnie każdy każda każde każdego
ważne ważny ważna ważnych należy mogą muszą mają chcą swoją swój swoje ją tę tą ów sposób został została zostały
firmę firmą firmie rynku produktu klientów klienta klientom możesz musisz również więcej mniej żeby gdyż dużo dużej
duże dużych całą cały ścieżka pieniądze pieniędzy część części sprzedaży sprzedaż wiedzę pracę początku później
pierwszą wartość wartości użytkownik użytkowników użytkownicy rozwiązanie rozwiązania rozwiązań rozwój właściciel
założyciel założyciele założycieli przedsiębiorstwo przedsięwzięcie osób dzięki środowisko źródło źródła źródeł
źle żaden żadnych żadne ćwiczenie ćwiczenia ściśle świat świecie łatwo łatwiej łączy łącznie wyłącznie głównie
główny główne pomóc móc mógł mówi mówią dobrą zespół zespołu iść być mieć wiedzą pytań odpowiedź kosztów rynków
ciągu ciągle dość końcu większość większy mniejszy najważniejsze najważniejszy ktoś coś wszystkich swoją twój
jakiś tworzą będziesz będziemy jesteś potrzebują decyzję decyzji hipotezę hipotez testów strategię zakończenia
działań zamówień dzień spotkań poszukiwań znaleźć wskaźniki wskaźników błąd błędy błędów wyraźnie książka książki
książce wątpliwości myśl myśli myślą średnia średnio wiadomość wiadomości łańcuch łańcucha żyjemy ostrzeżenie
powyższy powyższe możliwość możliwości jednak jednakże dopóki dotąd stąd wtedy często wciąż prawdę prawdą wiąże
związku związane zależy zależności się,
dział działa działania działalność działu zarząd zarządu zarządzanie współpraca współpracy wiedzy ważniejsze
oznacza oczywiście naprawdę wszystkie wszystkich własny własne własną własnych ciężko ciężka trzeba miejsce miejscu
również cenę ceny cenę wyniki wyników obsługę obsługi usług usługi rzecz rzeczy żadnego dostęp dostępu nowego
głęboką fazę fazą koncepcję koncepcji przedsiębiorcach przedsiębiorca przedsiębiorcy rozdział rozdziału zespołem
poznawać podzielić dość próba próby próbę zmianę zmiany zwrot pozycjonowanie hipotezą sprzedażą sprzedawców
odpowiedzi odpowiedzią źródłem cześć poziom poziomu wzrost wzrostu wcześniej wcześniejsze wciąż ludźmi ślad
'''.split())
PL_LETTERS = 'ąćęłńóśźż'
CAND = list(PL_LETTERS) + ['fi', 'fl', 'ff', 'ffi']


def _looks_polish(text):
    w = re.findall(r'\b\w+\b', text.lower()[:200000])
    hits = sum(1 for x in w if x in {'nie', 'jest', 'oraz', 'jak', 'się', 'na', 'do', 'że', 'to', 'czy', 'przez'})
    return len(w) > 0 and hits / len(w) > 0.04


def learn_glyph_map(text):
    codes = set(GLYPH_RE.findall(text))
    if not codes:
        return {}
    words = re.findall(r'(?:[^\W\d_]|/g\d+)+', text)
    words = [w for w in words if '/g' in w]
    mapping = {}
    for c in codes:   # bare ids (not glued to letters) are symbols
        if not any(re.search(rf'[^\W\d_]/g{c}\b|/g{c}[^\W\d_]', w) for w in words):
            mapping[c] = '•'
    if not _looks_polish(GLYPH_RE.sub('', text)):
        return mapping
    from collections import Counter
    initial = {}
    for _ in range(6):
        progress = False
        for c in codes - set(mapping):
            score = Counter()
            for w in words:
                if f'/g{c}' not in w:
                    continue
                for cand in CAND:
                    s = GLYPH_RE.sub(lambda m: cand if m.group(1) == c else mapping.get(m.group(1), '\0'), w)
                    if '\0' not in s and s.lower() in PL_LEXICON:
                        score[cand] += 1
            if score:
                best, n = score.most_common(1)[0]
                upper = sum(1 for w in words if f'/g{c}' in w and GLYPH_RE.sub('', w).isupper())
                lower = sum(1 for w in words if f'/g{c}' in w and GLYPH_RE.sub('', w).islower())
                mapping[c] = best.upper() if upper > lower else best
                initial[c] = (upper + sum(1 for w in words if w.startswith(f'/g{c}'))) / max(1, sum(1 for w in words if f'/g{c}' in w))
                progress = True
        if not progress:
            break
    # two ids for the same lowercase letter: the one seen mostly in capitals/at word start is uppercase
    by_letter = {}
    for c, ch in mapping.items():
        if c in initial:
            by_letter.setdefault(ch, []).append(c)
    for ch, cs in by_letter.items():
        if len(cs) > 1:
            cs.sort(key=lambda c: initial[c])
            for c in cs[1:]:
                mapping[c] = ch.upper()
    return mapping


def apply_glyph_map(text, mapping):
    return GLYPH_RE.sub(lambda m: mapping.get(m.group(1), '�'), text)


# ---------------------------------------------------------------- PDF
def pdf_book(path):
    import logging, pypdf
    logging.getLogger('pypdf').setLevel(logging.ERROR)
    r = pypdf.PdfReader(path)
    meta = r.metadata or {}
    n = len(r.pages)

    def walk(items):
        out = []
        for i, it in enumerate(items):
            if isinstance(it, list):
                if out:
                    out[-1]['children'] = walk(it)
                continue
            try:
                page = r.get_destination_page_number(it)
            except Exception:
                page = None
            out.append({'title': ' '.join(str(it.title).split()), 'pos': page, 'children': []})
        return out

    toc = walk(r.outline) if r.outline else []
    page_text = []
    for pg in r.pages:
        try:
            page_text.append(pg.extract_text() or '')
        except Exception:
            page_text.append('')
    gmap = learn_glyph_map('\n'.join(page_text))
    if gmap:
        page_text = [apply_glyph_map(t, gmap) for t in page_text]

    # drop running headers/footers: first/last lines that repeat on many pages (page numbers ignored)
    from collections import Counter
    norm = lambda l: re.sub(r'\d+', '', l).strip().lower()
    edge = Counter()
    for t in page_text:
        ls = [l for l in t.splitlines() if l.strip()]
        for l in set(ls[:1] + ls[-1:]):
            edge[norm(l)] += 1
    rep = {k for k, v in edge.items() if v >= 3 and len(k) < 120}
    def strip_edges(t):
        ls = t.splitlines()
        for idx in (0, -1):
            nonempty = [i for i, l in enumerate(ls) if l.strip()]
            if nonempty and norm(ls[nonempty[idx]]) in rep:
                ls.pop(nonempty[idx])
        return '\n'.join(ls)
    page_text = [strip_edges(t) for t in page_text]

    def text_between(a, b):
        return clean('\n'.join(page_text[a:b]))

    if not toc:   # no bookmarks: chunks of 25 pages, Claude will sort them out
        toc = [{'title': f'Strony {i+1}-{min(i+25, n)}', 'pos': i, 'children': []} for i in range(0, n, 25)]
    return {
        'title': str(meta.get('/Title') or os.path.basename(path)),
        'author': str(meta.get('/Author') or ''),
        'language': '',
        'format': 'pdf', 'pages': n,
    }, toc, (lambda a, b: text_between(a, b if b is not None else n)), 'page'


# ---------------------------------------------------------------- EPUB
BLOCK = {'p', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'li', 'pre', 'blockquote', 'td', 'th', 'dt', 'dd',
         'figcaption', 'caption', 'div', 'section', 'article', 'aside', 'table', 'ul', 'ol', 'dl', 'tr'}


def epub_book(path):
    from lxml import etree, html as lhtml
    z = zipfile.ZipFile(path)
    cont = etree.fromstring(z.read('META-INF/container.xml'))
    opf_path = cont.xpath('//*[local-name()="rootfile"]/@full-path')[0]
    opf_dir = posixpath.dirname(opf_path)
    opf = etree.fromstring(z.read(opf_path))
    x = lambda q, el=opf: el.xpath(q)
    md = lambda tag: (x(f'//*[local-name()="metadata"]/*[local-name()="{tag}"]/text()') or [''])[0].strip()
    manifest = {i.get('id'): i for i in x('//*[local-name()="item"]')}
    resolve = lambda base, href: posixpath.normpath(posixpath.join(base, unquote(href)))
    spine = [resolve(opf_dir, manifest[i].get('href'))
             for i in x('//*[local-name()="itemref"]/@idref') if i in manifest]

    # --- TOC: EPUB3 nav, else NCX
    toc = []
    nav = [i for i in manifest.values() if 'nav' in (i.get('properties') or '').split()]
    if nav:
        npath = resolve(opf_dir, nav[0].get('href'))
        ndoc = lhtml.fromstring(z.read(npath))
        navs = [n for n in ndoc.iter('nav') if 'toc' in (n.get('{http://www.idpf.org/2007/ops}type') or n.get('epub:type') or 'toc')]
        def walk_ol(ol):
            out = []
            for li in ol.findall('li'):
                a = li.find('.//a')
                if a is None:
                    a = li.find('span')
                href = a.get('href') if a is not None and a.get('href') else None
                sub = li.find('ol')
                out.append({'title': ' '.join(a.text_content().split()) if a is not None else '',
                            'pos': resolve(posixpath.dirname(npath), href) if href else None,
                            'children': walk_ol(sub) if sub is not None else []})
            return out
        if navs and navs[0].find('.//ol') is not None:
            toc = walk_ol(navs[0].find('.//ol'))
    if not toc:
        ncx_id = (x('//*[local-name()="spine"]/@toc') or [None])[0]
        ncx = manifest.get(ncx_id) if ncx_id else next((i for i in manifest.values() if 'ncx' in (i.get('media-type') or '')), None)
        if ncx is not None:
            npath = resolve(opf_dir, ncx.get('href'))
            nd = etree.fromstring(z.read(npath))
            def walk_np(el):
                out = []
                for p in el.xpath('./*[local-name()="navPoint"]'):
                    out.append({'title': ' '.join(''.join(p.xpath('./*[local-name()="navLabel"]//text()')).split()),
                                'pos': resolve(posixpath.dirname(npath), p.xpath('./*[local-name()="content"]/@src')[0]),
                                'children': walk_np(p)})
                return out
            toc = walk_np(nd.xpath('//*[local-name()="navMap"]')[0])

    # --- linear text stream with anchor markers
    stream, marks = [], {}
    for doc in spine:
        try:
            tree = lhtml.fromstring(z.read(doc))
        except Exception:
            continue
        marks.setdefault(doc, len(stream))
        body = tree.find('.//body')
        for el in (body if body is not None else tree).iter():
            if not isinstance(el.tag, str):
                continue
            if el.get('id'):
                marks.setdefault(f'{doc}#{el.get("id")}', len(stream))
            if el.tag in ('script', 'style'):
                continue
            if el.tag in BLOCK and not any(isinstance(c.tag, str) and c.tag in BLOCK for c in el.iterdescendants()):
                t = ' '.join(el.text_content().split())
                if t:
                    stream.append(('#' * int(el.tag[1]) + ' ' + t) if re.fullmatch(r'h[1-6]', el.tag) else t)

    def fix(nodes):
        for nd in nodes:
            p = nd['pos']
            nd['pos'] = marks.get(p, marks.get(p.split('#')[0])) if p else None
            fix(nd['children'])
    fix(toc)
    if not toc:
        toc = [{'title': posixpath.basename(d), 'pos': marks[d], 'children': []} for d in spine if d in marks]
    return {'title': md('title') or os.path.basename(path), 'author': md('creator'),
            'language': md('language'), 'format': 'epub', 'paragraphs': len(stream)
            }, toc, (lambda a, b: clean('\n\n'.join(stream[a:b]))), 'paragraph'


# ---------------------------------------------------------------- units
def pick_units(toc):
    """Chapters = top-level entries; descend into parts (entries titled Część/Part with children).
    A childless part entry becomes the 'part' label of the units that follow it."""
    units, part = [], None
    for nd in toc:
        if PART_RE.match(nd['title']) and nd['children']:
            for ch in nd['children']:
                units.append(dict(ch, part=nd['title']))
            part = None
            continue
        if PART_RE.match(nd['title']) and not nd['children']:
            part = nd['title']
            units.append(dict(nd, part=part, is_part_header=True))
            continue
        units.append(dict(nd, part=part))
    return units


def section_titles(nd, depth=0, maxd=2):
    out = []
    for c in nd.get('children', []):
        out.append('  ' * depth + c['title'])
        if depth + 1 < maxd:
            out += section_titles(c, depth + 1, maxd)
    return out


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    src, out = sys.argv[1], sys.argv[2]
    ext = os.path.splitext(src)[1].lower()
    if ext == '.pdf':
        meta, toc, get_text, unit_kind = pdf_book(src)
    elif ext == '.epub':
        meta, toc, get_text, unit_kind = epub_book(src)
    else:
        sys.exit('Obsługiwane formaty: .pdf, .epub')

    units = [u for u in pick_units(toc) if u['pos'] is not None]
    units.sort(key=lambda u: u['pos'])
    os.makedirs(os.path.join(out, 'units'), exist_ok=True)
    index, total = [], 0
    for i, u in enumerate(units):
        end = units[i + 1]['pos'] if i + 1 < len(units) else None
        text = get_text(u['pos'], end)
        words = len(text.split())
        total += words
        fn = f'units/{i+1:02d}.txt'
        with open(os.path.join(out, fn), 'w', encoding='utf-8') as f:
            f.write(text)
        skip = None
        if SKIP_RE.search(u['title']):
            skip = 'front/back matter'
        elif u.get('is_part_header') and words < MIN_WORDS:
            skip = 'part header only'
        elif words < MIN_WORDS:
            skip = 'too short'
        index.append({'id': i + 1, 'title': u['title'], 'part': u.get('part'),
                      f'start_{unit_kind}': u['pos'] + (1 if unit_kind == 'page' else 0),
                      'words': words, 'file': fn, 'suggest_skip': skip,
                      'sections': section_titles(u)})
    def strip(nodes):
        return [{'title': n['title'], 'children': strip(n['children'])} for n in nodes]
    meta['title'] = re.sub(r'[.\s]*(e-?book|pdf|epub|mobi)([.\s]*(e-?book|pdf|epub|mobi))*[.\s]*$', '', meta['title'], flags=re.I).strip() or meta['title']
    meta.update({'total_words': total, 'toc': strip(toc), 'units': index})
    with open(os.path.join(out, 'book.json'), 'w', encoding='utf-8') as f:
        json.dump(meta, f, ensure_ascii=False, indent=1)

    print(f"{meta['title']} | {meta['author']} | {meta['format']} | {total} słów")
    for u in index:
        flag = f"  [pomiń? {u['suggest_skip']}]" if u['suggest_skip'] else ''
        print(f"{u['id']:3d}. {u['words']:7d} sł.  {u['title'][:80]}{flag}")


if __name__ == '__main__':
    main()
