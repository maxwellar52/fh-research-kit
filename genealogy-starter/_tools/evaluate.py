"""evaluate.py — build a Family Evaluation (.docx, plus .pdf with --pdf and .md with --md;
--pdf-only makes the PDF and then deletes the .docx, keeping it only if no PDF is made)
from evaldata_<Father>.json, using the Ancestor Research Log template's styles.

Usage:  python3 evaluate.py evaldata.json "<out folder>/<file base name>" [--pdf] [--md]

The JSON holds:
  header_line, summary, footer                       strings
  couple:    [[Person, PID, Verdict, Evidence / problems], ...]
  children:  [[#, Child, PID, Verdict, Evidence / problems], ...]
  mixed:     [paragraph, ...]                        (other families / wrong attachments)
  checks:    [{"heading": str, "paras": [str], "table": {"head": [..], "rows": [[..]]}}, ...]
             a table may add "groups": [[key, label], ...] (A = the target, B, C …); each row then ends with
             its key (or "?"), the rows are sorted by group, and each group gets a heading row
  searches:  [[Site / collection, Search terms, Result], ...]
  tree_intro: str
  tree_actions: [[title, [step, ...]], ...]
  unresolved: [str, ...]
Text may use **bold**. Every http(s) URL becomes a clickable link in Word and PDF.

Same-Name Study: when the JSON holds "matrix", a Same-Name Study is built instead (landscape),
from studydata_<Full Name>.json. It tells apart people of the same name who are mixed in the tree:
  header_line, summary, footer                       strings
  people:      [[key, label], ...]                   one column per person, e.g. ["A", "MY JOHN – son of William"]
  matrix:      [[row label, cell for A, cell for B, ...], ...]   (Parents, Baptism, 1841 … Death, Profiles)
  tell_apart:  [paragraph, ...]                      the clues that decide which person a record belongs to
  assignments: [[Record (with URL), Belongs to, Deciding clue, Now on (PID), Action, key], ...]
  profiles:    [[PID, Name in tree, Is person, Action, key], ...]
               key (optional) = a key from people, or "?": rows are listed by person, A (the target) first,
               and each person gets a heading row; in A's assignments, Keep rows come before Move rows
  checks, searches, tree_intro, tree_actions, unresolved   as for an evaluation (checks optional)
"""
import sys, json, re, copy, subprocess
from pathlib import Path
from docx import Document
from docx.oxml.ns import qn
from docx.oxml import OxmlElement
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.shared import Pt, Inches

TOOLS = Path(__file__).resolve().parent
TEMPLATE = TOOLS / 'base' / 'Ancestor_Research_Log_TEMPLATE.docx'
TOKEN_RE = re.compile(r'(https?://[^\s<>|]+[^\s<>|.,;:)\]])|\*\*(.+?)\*\*')
HEAD_FILL = 'D9E2F3'
GROUP_FILL = 'FFF2CC'   # heading row for one person's group in a table
CELL_SZ = '19'  # half-points, as in the log tables

data_path, out_base = sys.argv[1], sys.argv[2]
pdf_only = '--pdf-only' in sys.argv   # make the PDF, then delete the .docx (kept if no PDF is made)
want_pdf = '--pdf' in sys.argv or pdf_only
want_md = '--md' in sys.argv     # a Markdown copy only when asked for
D = json.load(open(data_path, encoding='utf-8'))
STUDY = 'matrix' in D            # a Same-Name Study, not a Family Evaluation
doc = Document(str(TEMPLATE))
body = doc.element.body
sectPr = body.find(qn('w:sectPr'))
for el in list(body):
    if el is not sectPr:
        body.remove(el)
part = doc.part
PAGE_W = 7.3                     # usable width in inches (portrait, 0.6 in margins)
if STUDY:                        # the matrix needs a landscape page
    from docx.enum.section import WD_ORIENT
    for sec in doc.sections:
        w, h = sec.page_width, sec.page_height
        sec.orientation = WD_ORIENT.LANDSCAPE
        sec.page_width, sec.page_height = h, w
    PAGE_W = 9.8


def _run(text, bold=False, size=None, link=False):
    r = OxmlElement('w:r')
    rpr = OxmlElement('w:rPr')
    if bold:
        rpr.append(OxmlElement('w:b'))
    if link:
        c = OxmlElement('w:color'); c.set(qn('w:val'), '0563C1'); rpr.append(c)
        u = OxmlElement('w:u'); u.set(qn('w:val'), 'single'); rpr.append(u)
    if size:
        s = OxmlElement('w:sz'); s.set(qn('w:val'), size); rpr.append(s)
    r.append(rpr)
    t = OxmlElement('w:t'); t.text = text; t.set(qn('xml:space'), 'preserve')
    r.append(t)
    return r


def write(p_el, text, bold=False, size=None, the_part=None):
    """Append text to a w:p, turning URLs into hyperlinks and **x** into bold."""
    the_part = the_part or part
    pos = 0
    for m in TOKEN_RE.finditer(text):
        if m.start() > pos:
            p_el.append(_run(text[pos:m.start()], bold, size))
        if m.group(1):
            rid = the_part.relate_to(m.group(1), RT.HYPERLINK, is_external=True)
            h = OxmlElement('w:hyperlink'); h.set(qn('r:id'), rid)
            h.append(_run(m.group(1), bold, size, link=True))
            p_el.append(h)
        else:
            p_el.append(_run(m.group(2), True, size))
        pos = m.end()
    if pos < len(text):
        p_el.append(_run(text[pos:], bold, size))


def para(text, style='Normal', bold=False):
    p = doc.add_paragraph(style=style)
    write(p._p, text, bold)
    return p


def shade(cell, fill):
    tcPr = cell._tc.get_or_add_tcPr()
    sh = OxmlElement('w:shd'); sh.set(qn('w:val'), 'clear'); sh.set(qn('w:color'), 'auto'); sh.set(qn('w:fill'), fill)
    tcPr.append(sh)


def group_heads(groups):
    """[[key, label], ...] -> {key: 'key – label'}, with '?' for rows not sorted."""
    if not groups:
        return None
    g = {k: f'{k} – {v}' for k, v in groups}
    g.setdefault('?', '? – Not sorted: could belong to more than one of them, or to none')
    return g


def table(head, rows, widths=None, groups=None):
    """groups: [[key, label], ...]: a row's extra last item (after the columns) is its key, and a shaded
    heading row starts each group. Sort the rows by group in the data file."""
    g = group_heads(groups)
    t = doc.add_table(rows=1, cols=len(head))
    t.style = doc.styles['Table Grid']
    t.autofit = False
    for i, h in enumerate(head):
        c = t.rows[0].cells[i]; shade(c, HEAD_FILL)
        write(c.paragraphs[0]._p, h, bold=True, size=CELL_SZ)
    last, merged = object(), []
    for r in rows:
        if g and len(r) > len(head) and r[len(head)] != last:
            last = r[len(head)]
            cells = t.add_row().cells
            m = cells[0].merge(cells[-1]); shade(m, GROUP_FILL); merged.append(m)
            write(m.paragraphs[0]._p, g.get(last, str(last)), bold=True, size=CELL_SZ)
        cells = t.add_row().cells
        for i in range(len(head)):
            write(cells[i].paragraphs[0]._p, str(r[i]) if i < len(r) else '', size=CELL_SZ)
    if not widths:  # share the page width, giving the last column the rest
        n = len(head); widths = [1.3] * (n - 1) + [PAGE_W - 1.3 * (n - 1)]
    elif STUDY:     # widths are given for portrait; stretch them to the landscape page
        k = PAGE_W / sum(widths); widths = [w * k for w in widths]
    for row in t.rows:
        for i, c in enumerate(row.cells):
            c.width = Inches(widths[i])
    for m in merged:                            # a heading row spans the whole table
        m.width = Inches(sum(widths))
    doc.add_paragraph()
    return t


RATINGS = 'Proven = direct record evidence; Probable = strong indirect evidence; Possible = some evidence, not yet tested.'
if STUDY:
    # Same-Name Study: one column per person, then which record and profile belongs to whom
    keys = [k for k, _ in D['people']]
    para('Same-Name Study', 'Title')
    para('Telling apart people of the same name — FamilySearch Family Tree')
    para(D['header_line'], bold=True)
    para(D['summary'])
    para(RATINGS)
    para('The People Side by Side', 'Heading 1')
    para('   •   '.join(f'**{k}** = {lab}' for k, lab in D['people']))
    n = len(keys)
    table([''] + [f'{k}. {lab}' for k, lab in D['people']], D['matrix'], [1.2] + [(PAGE_W - 1.2) / n] * n)
    para('How to Tell Them Apart', 'Heading 1')
    for tx in D.get('tell_apart', []):
        para('• ' + tx)
    para('Record Assignments', 'Heading 1')
    table(['Record', 'Belongs to', 'Deciding clue', 'Now on', 'Action'], D['assignments'],
          [2.9, 0.75, 2.6, 0.95, 2.6], groups=D['people'])
    para('Tree Profiles', 'Heading 1')
    table(['PID', 'Name in tree', 'Is person', 'Action'], D['profiles'], [1.0, 2.4, 1.3, 5.1], groups=D['people'])
else:
    # Header block (same look as the research log)
    para('Family Evaluation', 'Title')
    para('Parents and Children Check — FamilySearch Family Tree')
    para(D['header_line'], bold=True)
    para(D['summary'])
    para(RATINGS)

    para('The Couple', 'Heading 1')
    table(['Person', 'PID', 'Verdict', 'Evidence / problems'], D['couple'], [1.3, 0.9, 1.1, 4.0])

    para('Children', 'Heading 1')
    table(['#', 'Child', 'PID', 'Verdict', 'Evidence / problems'], D['children'], [0.35, 1.3, 0.9, 1.05, 3.7])

    para('Mixed-in Families and Wrong Attachments', 'Heading 1')
    for tx in D['mixed']:
        para(tx)

if D.get('checks'):
    para('Extra Checks', 'Heading 1')
for ch in D.get('checks', []):
    para(ch['heading'], 'Heading 2')
    for tx in ch.get('paras', []):
        para(tx)
    if ch.get('table'):
        table(ch['table']['head'], ch['table']['rows'], groups=ch['table'].get('groups'))

para('Searches Performed', 'Heading 1')
table(['Site / collection', 'Search terms', 'Result'], D['searches'], [1.8, 2.5, 3.0])

para('Tree Actions Suggested', 'Heading 1')
para(D['tree_intro'])
for i, (title, steps) in enumerate(D['tree_actions'], 1):
    para(f'{i} {title}', 'Heading 2')
    for s in steps:
        para(s)

para('Unresolved Questions', 'Heading 1')
for tx in D['unresolved']:
    para('• ' + tx)

# Footer
for sec in doc.sections:
    for fp in sec.footer.paragraphs:
        if fp.text.strip():
            for ch in list(fp._p):
                if ch.tag != qn('w:pPr'):
                    fp._p.remove(ch)
            write(fp._p, D['footer'], the_part=sec.footer.part)

def prune_links(p):
    """Drop link records the text no longer uses (left over from the template)."""
    used = set(re.findall(r'r:id="(rId\d+)"', p._element.xml))
    for rid in [k for k, r in p.rels.items() if r.reltype == RT.HYPERLINK and k not in used]:
        p.rels.pop(rid)


prune_links(part)
for sec in doc.sections:
    prune_links(sec.footer.part)
out_docx = Path(out_base + '.docx')
doc.save(str(out_docx))
print('saved', out_docx)

# Markdown copy (written only with --md)
cell = lambda s: str(s).replace('|', '\\|').replace('\n', ' ')
link = lambda s: re.sub(r'(?<!<)(https?://[^\s<>|]+[^\s<>|.,;:)\]])', r'<\1>', s)
def mdt(head, rows, groups=None):
    g = group_heads(groups)
    L.append('| ' + ' | '.join(head) + ' |'); L.append('|' + '---|' * len(head))
    last = object()
    for r in rows:
        if g and len(r) > len(head) and r[len(head)] != last:
            last = r[len(head)]
            L.append(f'| **{g.get(last, last)}** |' + ' |' * (len(head) - 1))
        L.append('| ' + ' | '.join(link(cell(c)) for c in r[:len(head)]) + ' |')
    L.append('')
if STUDY:
    L = ['# Same-Name Study', '', '*Telling apart people of the same name — FamilySearch Family Tree*', '',
         f"**{D['header_line']}**", '', link(D['summary']), '']
    L += ['## 1. The People Side by Side', '']
    mdt([''] + [f'{k}. {lab}' for k, lab in D['people']], D['matrix'])
    L += ['## 2. How to Tell Them Apart', ''] + [f'- {link(t)}' for t in D.get('tell_apart', [])] + ['']
    L += ['## 3. Record Assignments', '']
    mdt(['Record', 'Belongs to', 'Deciding clue', 'Now on', 'Action'], D['assignments'], D['people'])
    L += ['## 4. Tree Profiles', '']; mdt(['PID', 'Name in tree', 'Is person', 'Action'], D['profiles'], D['people'])
else:
    L = ['# Family Evaluation', '', '*Parents and Children Check — FamilySearch Family Tree*', '',
         f"**{D['header_line']}**", '', link(D['summary']), '']
    L += ['## 1. The Couple', '']; mdt(['Person', 'PID', 'Verdict', 'Evidence / problems'], D['couple'])
    L += ['## 2. Children', '']; mdt(['#', 'Child', 'PID', 'Verdict', 'Evidence / problems'], D['children'])
    L += ['## 3. Mixed-in Families and Wrong Attachments', ''] + [link(t) + '\n' for t in D['mixed']]
L += ['## Extra Checks', '']
for ch in D.get('checks', []):
    L += [f"### {ch['heading']}", ''] + [link(t) + '\n' for t in ch.get('paras', [])]
    if ch.get('table'):
        mdt(ch['table']['head'], ch['table']['rows'], ch['table'].get('groups'))
L += ['## Searches Performed', '']; mdt(['Site / collection', 'Search terms', 'Result'], D['searches'])
L += ['## Tree Actions Suggested', '', link(D['tree_intro']), '']
for i, (t, steps) in enumerate(D['tree_actions'], 1):
    L += [f'### {i}. {t}', ''] + [f'- {link(s)}' for s in steps] + ['']
L += ['## Unresolved Questions', ''] + [f'- {link(t)}' for t in D['unresolved']]
if want_md:
    out_md = Path(out_base + '.md')
    out_md.write_text('\n'.join(L) + '\n', encoding='utf-8')
    print('saved', out_md)

if want_pdf:
    out_pdf = out_docx.with_suffix('.pdf')
    script = f'''
tell application "Microsoft Word"
    set d to open file name (POSIX file "{out_docx.resolve()}" as text)
    save as d file name (POSIX file "{out_pdf.resolve()}" as text) file format format PDF
    close d saving no
end tell'''
    try:
        subprocess.run(['osascript', '-e', script], check=True, capture_output=True, text=True, timeout=180)
        print('saved', out_pdf)
    except Exception as e:  # Windows or no Word: fall back to LibreOffice
        try:
            subprocess.run(['soffice', '--headless', '--convert-to', 'pdf', '--outdir', str(out_docx.parent), str(out_docx)],
                           check=True, timeout=180)
            print('saved', out_pdf)
        except Exception as e2:
            print('PDF NOT MADE — open the .docx in Word and Save as PDF.', e, e2)
    if pdf_only and out_pdf.is_file() and out_pdf.stat().st_size > 0:
        out_docx.unlink()
        print('removed', out_docx.name, '(PDF only)')
