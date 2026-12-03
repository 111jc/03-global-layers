# IEEEtran sources for both editions

`en.tex` and `zh.tex` use `\documentclass[conference]{IEEEtran}`. The shared body is
`article.tex`, with one pair of language variants per paragraph. Equations, labels,
reference keys and all evidence-derived values, tables and color-coded rank data are
shared. The bibliography is `refs.bib`, processed with `IEEEtran.bst`.

From the repository root, run `python scripts/build_ieee.py` to rebuild the PDFs.
It invokes Tectonic and installs both PDFs after checking the compilation logs.
`python scripts/ieee_data.py` regenerates inputs under `generated/` from the released
statistics. Version 1.0.0 was built with Tectonic 0.17.0 and IEEEtran 1.8b. The
editions use Times New Roman or TeX Gyre Termes. The Chinese build also uses
xeCJK with SimSun and Microsoft YaHei if available, then Noto
CJK SC or Fandol. An alternate XeLaTeX build with full TeX Live can use
`latexmk -xelatex en.tex` and `latexmk -xelatex zh.tex` from this directory. Font
choices and build timestamps can change the PDF bytes. The SHA-256 manifest
identifies the shipped files.

Both editions describe one independent research report. The initial December 2
manuscript is preserved at Git commit `1068fbb`. See the root AUDIT.md for the
final review.
