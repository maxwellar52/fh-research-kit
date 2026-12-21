"""regroup_sources.py — sort a research log's sources by person when people of the same name are mixed.

Usage (from Genealogy/_tools):
  python3 regroup_sources.py "<data_<Full Name>.json>"                          # dry run: show the new order
  python3 regroup_sources.py "<data_<Full Name>.json>" --apply                  # write it
  python3 regroup_sources.py "<data.json>" --also "<studydata_<Name>.json>" --apply   # fix its S numbers too

Each source row is [#, citation, URL, Attached in FS?, accessed, findings, group]: the 7th item is the
person the record belongs to, a key from same_name_check.people ([["A", "My John – son of William
Smith"], ["B", "John, son of James Smith"], …]) or "?" for a record not sorted (it could belong to more than one of them, or to none).

The sources are put in the order of same_name_check.people, then "?" last, keeping their order inside each
group, and renumbered S1, S2 … Every S reference in the data file (vital events, notes, tree actions, the
"D (duplicate of S5)" marks…) and in each --also file is changed to the new number. A range such as
"S21–S23" becomes the new numbers, written as ranges where they run on ("S4–S5, S9").
Before writing, each changed file is copied to the person folder's Superseded/ with the date added.
refill.py then shows a heading row for each person in the Sources table.
"""
import datetime
import json
import re
import shutil
import sys
from pathlib import Path

# S12, or a range S21–S23 / S21-23. Not part of a PID ("MDHC-S18") or a longer word.
REF = re.compile(r'(?<![\w/-])S(\d+)(?:\s*[–-]\s*S?(\d+))?(?!\w)')


def fmt(nums):
    """[4, 5, 9] -> 'S4–S5, S9'"""
    nums = sorted(set(nums))
    out, i = [], 0
    while i < len(nums):
        j = i
        while j + 1 < len(nums) and nums[j + 1] == nums[j] + 1:
            j += 1
        out.append(f"S{nums[i]}" if i == j else f"S{nums[i]}–S{nums[j]}")
        i = j + 1
    return ", ".join(out)


ONE = r'S\d+(?:\s*[–-]\s*S?\d+)?'
LIST = re.compile(r'(?<![\w/-])' + ONE + r'(?:, ' + ONE + r')+(?!\w)')   # "S9, S5, S12–S13"


def renumber_text(s, new):
    def sub_list(m):                            # a comma list: renumber every item, then sort it
        nums = []
        for x in REF.finditer(m.group(0)):
            a = int(x.group(1)); b = int(x.group(2)) if x.group(2) else a
            if b < a or any(n not in new for n in range(a, b + 1)):
                return '\x00' + renumber_text_one(m.group(0), new) + '\x00'
            nums += [new[n] for n in range(a, b + 1)]
        return '\x00' + fmt(nums) + '\x00'
    return renumber_text_one(LIST.sub(sub_list, s), new, skip=True)


def renumber_text_one(s, new, skip=False):
    """Renumber single references and ranges. skip=True: leave the ones sub_list already wrote."""
    if skip:
        parts = re.split(r'(\x00[^\x00]*\x00)', s)
        return ''.join(x[1:-1] if x.startswith('\x00') else renumber_text_one(x, new) for x in parts)

    def sub(m):
        a = int(m.group(1)); b = int(m.group(2)) if m.group(2) else a
        if b < a or any(n not in new for n in range(a, b + 1)):
            return m.group(0)                   # not a source reference we know: leave it
        olds = list(range(a, b + 1))
        if m.group(2) is None:
            return f"S{new[a]}"
        return fmt(new[n] for n in olds)
    return REF.sub(sub, s)


def walk(x, new):
    if isinstance(x, str):
        return renumber_text(x, new)
    if isinstance(x, list):
        return [walk(v, new) for v in x]
    if isinstance(x, dict):
        return {k: walk(v, new) for k, v in x.items()}
    return x


def backup(path):
    sup = path.parent.parent / "Superseded" if path.parent.name == "json_data" else path.parent / "Superseded"
    sup.mkdir(exist_ok=True)
    stamp = datetime.date.today().isoformat()
    dest = sup / f"{path.stem} ({stamp}){path.suffix}"
    k = 0
    while dest.exists():
        k += 1
        dest = sup / f"{path.stem} ({stamp}{chr(97 + k)}){path.suffix}"
    shutil.copy2(path, dest)
    return dest


def main():
    a = sys.argv[1:]
    apply = "--apply" in a
    also = [Path(a[i + 1]) for i, v in enumerate(a) if v == "--also"]
    rest = [v for i, v in enumerate(a) if v not in ("--apply", "--also") and (i == 0 or a[i - 1] != "--also")]
    if len(rest) != 1:
        raise SystemExit(__doc__)
    path = Path(rest[0])
    D = json.loads(path.read_text(encoding="utf-8"))
    people = [p[0] for p in (D.get("same_name_check") or {}).get("people") or []]
    if not people:
        raise SystemExit("No same_name_check.people in the data file: nothing to group by.")
    order = {k: i for i, k in enumerate(people + ["?"])}
    rows = D["sources"]
    bad = [r[0] for r in rows if len(r) < 7 or r[6] not in order]
    if bad:
        raise SystemExit("These sources have no group, or one not in same_name_check.people: "
                         + ", ".join(f"S{n}" for n in bad) + '. Give each a group (or "?") first.')
    ranked = sorted(rows, key=lambda r: (order[r[6]], rows.index(r)))
    new = {int(r[0]): i for i, r in enumerate(ranked, 1)}
    labels = dict((p[0], p[1]) for p in D["same_name_check"]["people"])
    labels["?"] = "Not yet sorted"
    last = None
    for r in ranked:
        if r[6] != last:
            print(f"\n{r[6]} – {labels[r[6]]}")
            last = r[6]
        old, nw = int(r[0]), new[int(r[0])]
        print(f"  S{old:<3} -> S{nw:<3} {str(r[1])[:70]}")
    if all(o == n for o, n in new.items()):
        print("\nAlready in order: nothing to change.")
        return
    if not apply:
        print("\nDry run: nothing written. Add --apply to write.")
        return
    D2 = {k: v for k, v in D.items() if k != "sources"}
    D2 = walk(D2, new)
    srcs = []
    for r in ranked:
        r2 = [new[int(r[0])]] + walk(r[1:], new)
        srcs.append(r2)
    out = {}
    for k in D:                                 # keep the key order
        out[k] = srcs if k == "sources" else D2[k]
    print(f"\nbacked up {backup(path).name}")
    path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"wrote {path.name}")
    for f in also:
        X = json.loads(f.read_text(encoding="utf-8"))
        X2 = walk(X, new)
        if X2 != X:
            print(f"backed up {backup(f).name}")
            f.write_text(json.dumps(X2, ensure_ascii=False, indent=1), encoding="utf-8")
            print(f"wrote {f.name} (S numbers changed: rebuild it)")
        else:
            print(f"{f.name}: no S numbers to change")


if __name__ == "__main__":
    main()
