---
name: "research-repo-scaffold"
description: "Use when creating a new research GitHub repository modelled on billpage/wpmw (layout, output-path helpers, markdown-math linter with CI, notebook linting, PDF release, GitHub Pages), or when checking a derived repository against wpmw. Not for the derivation-ladder tools; add those with the first ladder."
---

# Research repo scaffold

billpage/wpmw is the source of truth. Copy its tools from a clone at a recorded commit and change only names. Never rewrite them from memory. First run: billpage/oziewicz, 2026-10-31. Revise this skill from whatever breaks.

## Parameters (ask once, record in SCAFFOLD.md)

| Name | Meaning | Example |
|---|---|---|
| REPO | owner/name | billpage/oziewicz |
| PKG | Python package under src/ | ozlib |
| PREFIX | environment-variable prefix | OZ (gives OZ_OUTPUT and OZ_DOCS) |
| DOCS_ROOT | docs, or . for the repository root | . |
| SECTIONS | document directories | analysis supplement notebooks |

## Procedure

1. Clone wpmw with `git clone --depth 1` and note the commit SHA.
2. Copy these files (write a new `src/PKG/__init__.py`, a short docstring listing the modules; wpmw's lists modules that are not copied): src/wpmwlib/wpmw_utils.py (rename to utils.py), src/wpmwlib/check_md_math.py, src/wpmwlib/check_notebook_math.py (all into src/PKG/); src/md_to_pdf.py; .github/workflows/check_md_math.yml, docs-release.yml and pages.yml; .gitignore; LICENSE; LICENSE-DOCS. In pages.yml delete the steps that check out and copy narrated pages from the output branch, unless the project narrates slide decks: that step publishes the output branch to the public site without review.
3. Substitute identifiers only: billpage/wpmw to REPO, wpmwlib to PKG, WPMW_ to PREFIX_, wpmw to the repo name. Leave provenance comments that cite wpmw documents. Then grep -rniE wpmw and judge each remaining hit: the `.gitignore` comment, the usage lines in docstrings and the AGPL notice name wpmw and need changing; comments citing wpmw documents stay, marked as wpmw's.
4. If DOCS_ROOT is the root: change the paths defaults in the argparse blocks of check_md_math.py and check_notebook_math.py; replace docs/ in the three workflows by SECTIONS; set source to . in pages.yml and add a _config.yml whose exclude list covers src, references, the licences, output and node_modules; make docs-release.yml loop over SECTIONS. Name only paths that exist in the command line of check_md_math.yml (the linter exits on a missing path), and add GLOSSARY.md or INDEX.md to it when they are created. Release PDF links are flat (`releases/latest/download/<stem>.pdf`), so document filename stems must be unique across SECTIONS.
5. Write by hand, not by copying: README.md (shorter, same section order); ORIENTATION.md (status and provenance, central idea, vocabulary, established / open / retracted); AI-USE.md (state the delivery mode, who may push to which branch, and that anything pushed to the output branch is not individually reviewed); CITATION.cff; one README.md per section; AGENTS.md (short: lint command, output-path rule, delivery rule, never push to main, what is never committed) plus a CLAUDE.md containing only an import of AGENTS.md, since Claude Code reads AGENTS.md only as a fallback and only when its feature flags are available.
6. Do not copy: demos, wpmw physics modules, narration tools, kaggle_runner.ipynb, any wpmw document. Copy kaggle_batch.py only when the first long run needs it. check_abstracts, check_index, where_used, GLOSSARY.md and INDEX.md belong to the first derivation ladder; they have docs/analysis defaults that need the same change as step 4.
7. Create the orphan output branch: git checkout --orphan output, git rm -rf ., empty commit, push. pages.yml checks it out.
8. Write SCAFFOLD.md with the parameters, the wpmw commit SHA and the date, so drift from wpmw can be found by diffing the copied files against that commit.

## Verify before handing over

- Run python -m PKG.check_md_math on the sections and README.md, with PYTHONPATH=src. It must pass on a seed note and fail on a deliberately broken one; a linter that cannot fail proves nothing. It needs npm install katex mathjax-full.
- from PKG.utils import output_path, docs_path must work, and output must land under the PREFIX_OUTPUT directory.
- PDF rendering needs the TeX package ulem.sty (texlive-plain-generic); if the sandbox lacks it, md_to_pdf.py fails exactly as wpmw's copy does, so say that the render is untested.
- Workflows cannot be run locally. The first pull request's CI run is their test.

## Owner-only steps (Claude cannot do these)

Settings, then Pages, then Source: GitHub Actions. Branch protection on main. Actions workflow permissions. The Claude GitHub app may need the workflow permission before it can push .github/workflows files; if a push is refused, hand those files to the owner to commit.