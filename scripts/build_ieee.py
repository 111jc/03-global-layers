"""Build both IEEEtran editions from the same evidence, TeX body, and bibliography."""
import argparse
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAPER = ROOT / "paper/ieee"
BUILD = ROOT / ".cache/ieee-build"


def build(tex_binary):
    tectonic = tex_binary or shutil.which("tectonic")
    if not tectonic:
        raise SystemExit("Install Tectonic with the TeX Live bundle or pass --tectonic PATH.")
    subprocess.run([sys.executable, str(ROOT / "scripts/ieee_data.py")], check=True)
    outputs = {}
    for lang in ("en", "zh"):
        output = BUILD / lang
        output.mkdir(parents=True, exist_ok=True)
        cmd = [tectonic, "-X", "compile", "--keep-logs", "--keep-intermediates",
               "--outdir", str(output), f"{lang}.tex"]
        subprocess.run(cmd, cwd=PAPER, check=True)
        log = (output / f"{lang}.log").read_text(encoding="utf-8", errors="replace")
        failures = [line for line in log.splitlines() if re.search(
            r"undefined (?:references|citations)|(?:Citation|Reference).*undefined|"
            r"Overfull \\[hv]box|Missing character|^! ", line, re.IGNORECASE
        )]
        if failures:
            raise RuntimeError(f"{lang}.tex has unresolved output errors:\n" + "\n".join(failures))
        if "Document Class: IEEEtran" not in log or not (output / f"{lang}.bbl").is_file():
            raise RuntimeError(f"{lang}.tex did not produce IEEEtran output with a bibliography")
        outputs[lang] = output / f"{lang}.pdf"
    for lang, pdf in outputs.items():
        tmp = PAPER / f".{lang}.pdf.tmp"
        shutil.copyfile(pdf, tmp)
        os.replace(tmp, PAPER / f"{lang}.pdf")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tectonic", help="Path to Tectonic; defaults to the executable on PATH")
    build(parser.parse_args().tectonic)
