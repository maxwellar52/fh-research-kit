"""refill.py — rebuild an Ancestor Research Log by refilling an existing log .docx
(7 sections, 6-column Sources table) from data_<Name>.json.
Usage: python3 refill.py [base.docx] data.json out.docx
With only two names, it starts from the blank base/Ancestor_Research_Log_TEMPLATE.docx.
An optional "same_name_check" ({"checked", "signs": [...], "people": [[key, label], ...], "study"}) is shown
just after the summary; with "people", each source row's 7th item (a key, or "?") groups the Sources table.
"""
import sys, json, re, copy
from docx import Document
from docx.oxml.ns import qn
from docx.oxml import OxmlElement
from docx.opc.constants import RELATIONSHIP_TYPE as RT

# A URL ends before spaces and before a final . , ; : ) or ] so that punctuation stays outside the link.
URL_RE = re.compile(r'(https?://[^\s<>]+[^\s<>.,;:)\]])')
if len(sys.argv) == 3:   # no base given: use the blank template next to this script
    from pathlib import Path
    base = str(Path(__file__).resolve().parent / 'base' / 'Ancestor_Research_Log_TEMPLATE.docx')
    data_path, out = sys.argv[1:3]
else:
    base, data_path, out = sys.argv[1:4]
D = json.load(open(data_path, encoding='utf-8'))
doc = Document(base)
body = doc.element.body
LINK_RPR = None


def run_xml(text, rpr):
    r = OxmlElement('w:r')
    if rpr is not None:
        r.append(copy.deepcopy(rpr))
    t = OxmlElement('w:t'); t.text = text; t.set(qn('xml:space'), 'preserve')
    r.append(t)
    return r


def link_xml(part, url):
    rid = part.relate_to(url, RT.HYPERLINK, is_external=True)
    h = OxmlElement('w:hyperlink'); h.set(qn('r:id'), rid)
    h.append(run_xml(url, LINK_RPR))
    return h


def fill_p(p_el, text, part, rpr):
    """Clear paragraph content (keep pPr) and write text with clickable URLs."""
    for ch in list(p_el):
        if ch.tag != qn('w:pPr'):
            p_el.remove(ch)
    pos = 0
    for m in URL_RE.finditer(text):
        if m.start() > pos:
            p_el.append(run_xml(text[pos:m.start()], rpr))
        p_el.append(link_xml(part, m.group(1)))
        pos = m.end()
    if pos < len(text):
        p_el.append(run_xml(text[pos:], rpr))


def first_rpr(p_el, idx=0):
    rs = [r for r in p_el.findall(qn('w:r')) if r.find(qn('w:t')) is not None]
    if not rs:
        return None
    rp = rs[min(idx, len(rs) - 1)].find(qn('w:rPr'))
    return copy.deepcopy(rp) if rp is not None else None


# capture hyperlink run format
for h in body.iter(qn('w:hyperlink')):
    LINK_RPR = copy.deepcopy(h.find(qn('w:r')).find(qn('w:rPr')))
    break

# Show links blue and underlined so they read as clickable in Word and PDF.
if LINK_RPR is None or len(LINK_RPR) == 0:
    LINK_RPR = OxmlElement('w:rPr')
    for tag, val in (('w:color', '0563C1'), ('w:u', 'single')):
        el = OxmlElement(tag); el.set(qn('w:val'), val); LINK_RPR.append(el)

part = doc.part
paras = doc.paragraphs
# Header block: paragraphs 2 and 3
fill_p(paras[2]._p, D['header_line'], part, first_rpr(paras[2]._p))
fill_p(paras[3]._p, D['summary'], part, first_rpr(paras[3]._p))


def bold(rpr):
    """A copy of rpr with bold on, put where Word expects it (after w:rStyle and w:rFonts)."""
    b = copy.deepcopy(rpr) if rpr is not None else OxmlElement('w:rPr')
    if b.find(qn('w:b')) is None:
        pos = sum(1 for c in b if c.tag in (qn('w:rStyle'), qn('w:rFonts')))
        b.insert(pos, OxmlElement('w:b'))
    return b


def study_there(study):
    """False when the study named in the data file is no longer in the person's folder (it was deleted once
    the mix-up was resolved), so the log doesn't point to a file that isn't there."""
    import unicodedata
    from pathlib import Path
    jd = Path(data_path).resolve().parent
    if jd.name != 'json_data':     # not a data file in a person's folder: nothing to check against
        return True
    nfc = lambda s: unicodedata.normalize('NFC', s)
    return any(nfc(f.stem) == nfc(study) for f in jd.parent.iterdir() if f.suffix.lower() in ('.pdf', '.docx'))


def study_deleted():
    """True when a study was made and has since been moved to the person's Superseded folder, so the log
    doesn't ask for a new one."""
    from pathlib import Path
    jd = Path(data_path).resolve().parent
    return jd.name == 'json_data' and any((jd.parent / 'Superseded').glob('Same-Name Study_*'))


def same_name_check(after, chk):
    """The Same-Name Check, straight after the summary: signs that another person of the same name
    is mixed in (a shaded box), or one plain line when none were found. chk = {"checked": date,
    "signs": [str, ...], "study": "Same-Name Study_..." (once a study exists)}."""
    signs, study = chk.get('signs') or [], chk.get('study')
    if study and not study_there(study):
        study = None
    when = f" (checked {chk['checked']})" if chk.get('checked') else ''
    if not signs:
        lines = [('Same-Name Check: ', f'no signs of another person of the same name{when}.')]
        if study:  # a study was made and its tree actions are done: say the mix-up is resolved
            lines[0] = ('Same-Name Check: ', f'no signs of another person of the same name are left{when}. '
                        f'The people once mixed in were separated as set out in {study} in this folder.')
    else:
        lines = [('⚠ Same-Name Check: ', f'signs that another person of the same name is mixed in{when}:')]
        lines += [('', '•  ' + x) for x in signs]
        if chk.get('people'):
            lines.append(('People of this name, as grouped in the Sources table: ',
                          '; '.join(f'{k} – {v}' for k, v in chk['people']) + '.'))
        lines.append(('', f'See {study} in this folder.' if study else
                      'A Same-Name Study has already been made; the Tree Actions say what is left to fix.'
                      if study_deleted() else
                      'Consider a Same-Name Study (the app\'s Same-Name Study button).'))
    rpr = first_rpr(after)
    for bold_part, text in lines:
        p = copy.deepcopy(after)
        fill_p(p, text, part, rpr)
        if bold_part:
            b = bold(rpr)
            pPr = p.find(qn('w:pPr'))
            (pPr.addnext if pPr is not None else (lambda r: p.insert(0, r)))(run_xml(bold_part, b))
        if signs:  # light yellow shading so the warning stands out
            pPr = p.find(qn('w:pPr'))
            if pPr is None:
                pPr = OxmlElement('w:pPr'); p.insert(0, pPr)
            sh = OxmlElement('w:shd'); sh.set(qn('w:val'), 'clear'); sh.set(qn('w:color'), 'auto'); sh.set(qn('w:fill'), 'FFF2CC')
            later = ('tabs', 'suppressAutoHyphens', 'kinsoku', 'wordWrap', 'overflowPunct', 'topLinePunct',
                     'autoSpaceDE', 'autoSpaceDN', 'bidi', 'adjustRightInd', 'snapToGrid', 'spacing', 'ind',
                     'contextualSpacing', 'mirrorIndents', 'suppressOverlap', 'jc', 'textDirection',
                     'textAlignment', 'textboxTightWrap', 'outlineLvl', 'divId', 'cnfStyle', 'rPr',
                     'sectPr', 'pPrChange')   # w:shd must come before these in w:pPr
            nxt = next((c for c in pPr if c.tag in {qn('w:' + t) for t in later}), None)
            (nxt.addprevious if nxt is not None else pPr.append)(sh)
        after.addnext(p)
        after = p


if D.get('same_name_check'):
    same_name_check(paras[3]._p, D['same_name_check'])

# Footer
for sec in doc.sections:
    for fp in sec.footer.paragraphs:
        if fp.text.strip():
            fill_p(fp._p, D['footer'], sec.footer.part, first_rpr(fp._p))


def shade(pr, fill):
    sh = OxmlElement('w:shd'); sh.set(qn('w:val'), 'clear'); sh.set(qn('w:color'), 'auto'); sh.set(qn('w:fill'), fill)
    pr.append(sh)


def group_row(tmpl, text):
    """One shaded, bold row across the whole table: the heading for one person's sources."""
    tr = copy.deepcopy(tmpl)
    tcs = tr.findall(qn('w:tc'))
    for tc in tcs[1:]:
        tr.remove(tc)
    tc = tcs[0]
    tcPr = tc.find(qn('w:tcPr'))
    if tcPr is None:
        tcPr = OxmlElement('w:tcPr'); tc.insert(0, tcPr)
    for old in tcPr.findall(qn('w:tcW')) + tcPr.findall(qn('w:gridSpan')) + tcPr.findall(qn('w:shd')):
        tcPr.remove(old)
    gs = OxmlElement('w:gridSpan'); gs.set(qn('w:val'), str(len(tcs)))
    tcPr.insert(0, gs)
    shade(tcPr, 'D9E2F3')
    later = {qn('w:noWrap'), qn('w:tcMar'), qn('w:textDirection'), qn('w:tcFitText'), qn('w:vAlign'), qn('w:hideMark')}
    sh = tcPr.find(qn('w:shd'))                 # w:shd must come before these in w:tcPr
    nxt = next((c for c in tcPr if c.tag in later), None)
    if nxt is not None:
        tcPr.remove(sh); nxt.addprevious(sh)
    ps = tc.findall(qn('w:p'))
    for extra in ps[1:]:
        tc.remove(extra)
    # the citation column's font: the # column's is smaller
    rpr = first_rpr(tcs[1].find(qn('w:p'))) if len(tcs) > 1 else first_rpr(ps[0])
    fill_p(ps[0], text, part, bold(rpr))
    return tr


def fill_table(tbl, rows, link_cols=(), groups=None):
    """groups: {key: heading} — a source row's 7th item names its group; a heading row starts each."""
    trs = tbl._tbl.findall(qn('w:tr'))
    tmpl = copy.deepcopy(trs[1])
    for tr in trs[1:]:
        tbl._tbl.remove(tr)
    last = object()
    for row in rows:
        if groups and len(row) > 6 and row[6] != last:
            tbl._tbl.append(group_row(tmpl, groups.get(row[6], str(row[6]))))
            last = row[6]
        tr = copy.deepcopy(tmpl)
        for ci, tc in enumerate(tr.findall(qn('w:tc'))):
            ps = tc.findall(qn('w:p'))
            for extra in ps[1:]:
                tc.remove(extra)
            p = ps[0]
            rpr = first_rpr(p) if ci not in link_cols else first_rpr(trs[1].findall(qn('w:tc'))[0].find(qn('w:p')))
            val = str(row[ci]) if ci < len(row) else ''
            fill_p(p, val, part, rpr)
        tbl._tbl.append(tr)


t = doc.tables
fill_table(t[0], D['identification'])
fill_table(t[1], D['vital_events'])
fill_table(t[2], D['spouses'])
fill_table(t[3], D['children'])
# Same-name groups: when the check names the people (A = the target, B, C …), each person's sources
# start with a heading row. regroup_sources.py puts the rows in group order first.
chk = D.get('same_name_check') or {}
groups = None
if chk.get('people') and any(len(r) > 6 for r in D['sources']):
    groups = {k: f'{k} – {v}' for k, v in chk['people']}
    groups['?'] = '? – Not sorted: could belong to more than one of them, or to none'
fill_table(t[4], D['sources'], link_cols=(2,), groups=groups)

# Sources note (paragraph just before Sources table)
prev = t[4]._tbl.getprevious()
fill_p(prev, D['sources_note'], part, first_rpr(prev))

# Rebuild everything after the Sources table
els = list(body.iterchildren())
start = els.index(t[4]._tbl) + 1
tail = [e for e in els[start:] if e.tag == qn('w:p')]
sectPr = body.find(qn('w:sectPr'))
from docx.text.paragraph import Paragraph
P = [Paragraph(e, doc) for e in tail]
def find(pred):
    return next(p._p for p in P if pred(p))
H1 = find(lambda p: p.style.name == 'Heading 1')
H2 = find(lambda p: p.style.name == 'Heading 2')
NORMAL = find(lambda p: p.style.name == 'Normal' and p.text.startswith('Proven ='))
SITE = find(lambda p: p.style.name == 'Normal' and p.runs and p.runs[0].bold and not p.text.startswith('Search terms'))
TERMS = find(lambda p: p.text.startswith('Search terms:'))
STEP = find(lambda p: p.text.startswith('Step 1.'))
INTRO = find(lambda p: p.text.startswith('Suggestions for you'))
protos = {k: copy.deepcopy(v) for k, v in dict(H1=H1, H2=H2, N=NORMAL, SITE=SITE, TERMS=TERMS, STEP=STEP, INTRO=INTRO).items()}
for e in tail:
    body.remove(e)


def add(kind, text, rpr_idx=0):
    p = copy.deepcopy(protos[kind])
    fill_p(p, text, part, first_rpr(protos[kind], rpr_idx))
    sectPr.addprevious(p)
    return p


add('H1', 'Research Notes')
for head, paras_ in D['notes']:
    add('H2', head)
    for tx in paras_:
        add('N', tx)
add('H2', 'Searches performed')
for site, terms, result in D['searches']:
    add('SITE', site)
    p = copy.deepcopy(protos['TERMS'])
    for ch in list(p):
        if ch.tag != qn('w:pPr'):
            p.remove(ch)
    p.append(run_xml('Search terms: ', first_rpr(protos['TERMS'], 0)))
    rest = f'{terms}. {result}' if terms != '—' else f'—. {result}'
    tmp = OxmlElement('w:p'); fill_p(tmp, rest, part, first_rpr(protos['TERMS'], 1))
    for ch in list(tmp):
        p.append(ch)
    sectPr.addprevious(p)
add('H1', 'Tree Actions Suggested')
add('INTRO', D['tree_intro'])
for i, (title, steps) in enumerate(D['tree_actions'], 1):
    add('H2', f'{i} {title}')
    for s in steps:
        add('STEP', s)

def prune_links(p):
    """Drop link records the text no longer uses (left over from the base file)."""
    used = set(re.findall(r'r:id="(rId\d+)"', p._element.xml))
    for rid in [k for k, r in p.rels.items() if r.reltype == RT.HYPERLINK and k not in used]:
        p.rels.pop(rid)


prune_links(doc.part)
for sec in doc.sections:
    prune_links(sec.footer.part)
doc.save(out)
print('saved', out)
