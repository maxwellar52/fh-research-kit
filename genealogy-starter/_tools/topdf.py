"""topdf.py — make a PDF next to each Word file.

Usage:  python3 topdf.py "<file>.docx" ["<another>.docx" ...]

On a Mac it uses Microsoft Word. Otherwise, or if Word fails, it uses LibreOffice
(soffice, found on the PATH or in its usual install folder). If neither works it
says so: open the .docx in Word and choose File › Save As › PDF.
"""
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

SOFFICE_PLACES = ["/Applications/LibreOffice.app/Contents/MacOS/soffice",
                  r"C:\Program Files\LibreOffice\program\soffice.exe",
                  r"C:\Program Files (x86)\LibreOffice\program\soffice.exe"]


# Word on a Mac is sandboxed: opening or saving a file in a folder it has not been
# granted shows a "Grant File Access" window that opens on the last folder Word used.
# To avoid it, Word works on a copy inside its own sandbox folder (which needs no
# grant), and the PDF is then moved next to the .docx.
WORD_TMP = Path.home() / "Library/Containers/com.microsoft.Word/Data/tmp/fh_topdf"


def _word_convert(src: Path, out: Path) -> bool:
    script = f'''
tell application "Microsoft Word"
    set d to open file name (POSIX file "{src}" as text)
    save as d file name (POSIX file "{out}" as text) file format format PDF
    close d saving no
end tell'''
    try:
        subprocess.run(["osascript", "-e", script], check=True, capture_output=True, text=True, timeout=180)
        return out.exists()
    except Exception:
        return False


def with_word(docx: Path, pdf: Path) -> bool:
    if sys.platform != "darwin":
        return False
    if WORD_TMP.parent.is_dir():
        work = WORD_TMP / f"{os.getpid()}"
        try:
            work.mkdir(parents=True, exist_ok=True)
            src, out = work / docx.name, work / pdf.name
            shutil.copy2(docx, src)
            if _word_convert(src, out):
                if pdf.exists():
                    pdf.unlink()
                shutil.move(str(out), str(pdf))
                return pdf.exists()
        except Exception:
            pass
        finally:
            shutil.rmtree(work, ignore_errors=True)
    # Fallback: convert in place (Word may ask for file access).
    start = time.time() - 2
    return _word_convert(docx, pdf) and pdf.stat().st_mtime >= start


def with_libreoffice(docx: Path) -> bool:
    exe = shutil.which("soffice") or next((p for p in SOFFICE_PLACES if os.path.exists(p)), None)
    if not exe:
        return False
    try:
        subprocess.run([exe, "--headless", "--convert-to", "pdf", "--outdir", str(docx.parent), str(docx)],
                       check=True, capture_output=True, timeout=180)
        return docx.with_suffix(".pdf").exists()
    except Exception:
        return False


def main() -> None:
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    failed = False
    for arg in sys.argv[1:]:
        docx = Path(arg).expanduser().resolve()
        if not docx.is_file():
            print(f"NOT FOUND: {docx}"); failed = True; continue
        pdf = docx.with_suffix(".pdf")
        if with_word(docx, pdf) or with_libreoffice(docx):
            print("saved", pdf)
        else:
            print(f"PDF NOT MADE for {docx.name}: open it in Word and choose File › Save As › PDF."); failed = True
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
