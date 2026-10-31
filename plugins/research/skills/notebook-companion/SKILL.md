---
name: notebook-companion
description: Builds an executed Jupyter notebook companion for a tutorial document and its accompanying code sample — interleaving the tutorial's prose with the code in narrative order, executing it, and delivering a diff-clean (no-output) copy for version control plus, where the project wants one, a rendered copy for reading. Works across projects, not tied to any one repo. Use this any time the user asks to turn a written tutorial/walkthrough into a notebook, make an "interactive" version of a doc, or create/update a .ipynb that pairs with an existing .md/.rst/.txt tutorial and a script or module it describes. Also consult this whenever creating or editing ANY notebook meant to accompany prose documentation, even if not explicitly called a "notebook companion" — it encodes several non-obvious rendering bugs (wrong math delimiters, 404ing relative links, figures that need two computation steps' data) that a naive notebook build will reproduce regardless of which project you're in.
---

# Notebook companions for a tutorial + code sample

Turns a tutorial document (markdown, reStructuredText, or similar) and the
code it walks through (a script, module, or set of functions) into a
single executed Jupyter notebook that reads as an interactive version of
the tutorial — same prose, same code, live output and figures in place of
any static ones the tutorial quotes.

The tutorial and the code remain canonical; the notebook is a companion
rendering. Where they disagree, the tutorial and the code win, and the
notebook should be regenerated rather than hand-edited to paper over a
disagreement.

## First, learn the project's own conventions

Don't assume any particular layout, tooling, or delivery mechanism — they
vary a lot between projects. Before writing anything, check:

- **Where do generated or derived files live in this repo?** Look for a
  `CONTRIBUTING.md`, a top-level `README`, or a `docs/README.md`-style
  guide describing directory conventions. A project may keep notebooks
  next to their source tutorial, in a dedicated `notebooks/` directory, on
  a separate branch reserved for generated/binary content, or nowhere in
  particular yet (in which case you're choosing the convention — pick
  something that mirrors how the project already handles other generated
  assets, like images).
- **Does the project's markdown use a special convention to survive
  GitHub's math rendering?** Some projects escape LaTeX in `.md` files
  with tricks like backtick-guarded `` $`...`$ `` inline math or fenced
  ` ```math ` blocks specifically to dodge CommonMark's backslash-stripping
  when GitHub renders a *markdown* file. If so, the notebook must **not**
  reuse that convention (see step 4) — check whether the project already
  has a math linter for its docs and, if so, look for (or write) a
  companion linter that checks the opposite thing for notebooks.
- **How does this project accept changes?** Direct commit, a pull
  request, or patch files handed to a maintainer who doesn't accept direct
  pushes? Follow whichever applies — don't default to producing a patch
  bundle if the project just wants a PR, and don't assume there's a
  second branch for generated content unless the project already has one.
- **Is there an existing convention for diff-clean notebooks** — e.g.
  `nbstripout` configured as a git filter in `.gitattributes`? If so, use
  it instead of a manual clear-output step.

## The two-copy idea

Whatever the project's specifics, the underlying problem is the same: a
notebook with cell outputs baked in produces noisy, hard-to-review diffs
(base64 image blobs, execution-count churn) every time it's re-run, but a
notebook with no outputs isn't worth reading. Two common resolutions —
adapt to what the project already does or clearly prefers:

- **Two copies**: a stripped copy (no outputs, no execution counts) lives
  wherever the project's other source/doc files live, for reviewable
  diffs; a rendered copy (outputs and figures intact) lives somewhere
  separate for reading — a different branch reserved for generated
  content, a `docs/` subfolder that's exempted from diff review, whatever
  fits. This was the right call for a project that already kept an orphan
  branch for demo figures for exactly this reason.
- **One copy, filtered**: rely on `nbstripout` (or equivalent) as a commit
  filter so the working tree can show outputs but the git history never
  does. Simpler when the project has no existing precedent for a
  generated-content branch.

Either way, if you do keep both a stripped and a rendered copy, cross-link
them from the tutorial and make sure any link you construct points at a
URL that actually renders (see step 4's link-rewriting note about GitHub
notebook links specifically).

## Step-by-step process

**1. Read both source files in full** before writing anything — the
tutorial and the code. Note the code's function/section boundaries (you'll
slice these verbatim in step 5) and every place the tutorial quotes a
table of numbers or embeds a static figure/plot (you'll strip these in
step 3).

**2. Decide the interleaving order.** Default to the tutorial's own
narrative order (section by section), not the code's own execution
order — code of this kind commonly computes everything first and renders
all figures only at the end. Run each piece of code right where the
tutorial first discusses it instead.

Watch for a figure that combines data from two different computation
steps (e.g. one figure needs both an earlier and a later step's output).
Such a figure can only be drawn once both inputs exist, so it will
necessarily render slightly after the point the tutorial first mentions
it — split the surrounding text at that point, add a one-line note
explaining the dependency, and place the figure there rather than forcing
it earlier.

**3. Strip content the live notebook will regenerate.** Tutorial prose
commonly quotes:
- static tables of numbers that are literally captured output from a run —
  replace with a short "(executed live below)" pointer sentence
- pre-rendered figure/plot links — replace similarly, since the notebook
  regenerates the same figure live

Leave everything else in the prose untouched — this is meant to be the
*same* tutorial content, reorganised, not a rewrite. Do these edits with
exact-match, assertion-checked string replacement (the old string must
match the source exactly once) so a transcription slip fails loudly
instead of silently corrupting the tutorial's wording. Expect several
rounds of near-miss failures from apostrophes, mid-sentence line wraps,
and small wording differences you didn't notice on first read — that is
normal; narrow the anchor and retry rather than loosening the match.

**4. Convert delimiters and links that only work in the source format,
not in a notebook.** Two conversions, both applied to every markdown
cell's text right before it goes into the notebook — never to code cells:

```python
import re

def convert_math_for_notebook(text: str) -> str:
    """Convert a GitHub-.md-specific math escape into plain MathJax
    delimiters, if the source docs use one.

    Some projects write $`...`$ for inline math and fenced ```math blocks
    for display math in their .md files, specifically to dodge
    CommonMark's backslash-stripping when GitHub renders a *markdown*
    file. GitHub's notebook viewer renders markdown cells through a
    different, plain-MathJax pipeline that doesn't recognise either
    extension: the backtick-dollar form shows as a literal code span with
    visible backslashes, and a ```math fence shows as a literal code block
    with "math" as its first line. Plain $...$ / $$...$$ is correct AND
    sufficient for a notebook -- cell source is a raw JSON string with no
    CommonMark pass in between, so none of the backslash problems the
    backtick-dollar form exists to dodge apply here in the first place.

    If the source docs already use plain $...$/$$...$$ (no backtick
    escaping), this function is a no-op -- safe to run unconditionally.
    """
    text = re.sub(r"```math\n(.*?)\n```",
                   lambda m: "$$\n" + m.group(1) + "\n$$",
                   text, flags=re.DOTALL)
    text = re.sub(r"\$`([^`]*?)`\$", r"$\1$", text)
    return text


import posixpath

def rewrite_relative_links(text: str, source_dir: str, repo: str,
                            branch: str = "main") -> str:
    """Rewrite every relative markdown link to an absolute github.com blob
    URL, resolved against `source_dir` -- the *tutorial's* real directory
    -- NOT wherever the notebook itself will live.

    A notebook copies the tutorial's text into a different location, so
    the tutorial's own relative links (e.g. ../other_dir/foo.md) resolve
    to the wrong path from there and 404. GitHub's notebook renderer
    compounds this further by resolving a notebook's relative links
    against the blob's commit SHA rather than the branch name, so even a
    *correctly*-relative link would behave differently in a notebook than
    in the original file. Absolute links sidestep both problems. Only the
    link target changes; labels are left exactly as the tutorial wrote
    them.

    `repo` (e.g. "owner/name") and `branch` must be supplied explicitly
    for the actual project you're working in -- don't hardcode a default.
    """
    pat = re.compile(r'\[([^\]]*)\]\(([^)\s]+)\)')

    def repl(m):
        label, target = m.group(1), m.group(2)
        if target.startswith(("http://", "https://", "#")):
            return m.group(0)
        resolved = posixpath.normpath(posixpath.join(source_dir, target))
        return f"[{label}](https://github.com/{repo}/blob/{branch}/{resolved})"

    return pat.sub(repl, text)
```

Wire both into whatever helper builds your markdown cells, e.g.:

```python
def md(text):
    text = rewrite_relative_links(text, source_dir=TUTORIAL_DIR,
                                   repo=REPO, branch=BRANCH)
    text = convert_math_for_notebook(text)
    cells.append(nbf.v4.new_markdown_cell(text))
```

**5. Assemble the notebook** with `nbformat`. Practical pattern that has
worked well:
- One "setup" code cell up front: imports, constants, and (if the
  original code writes figures to disk) a notebook-local `save_fig`
  override that does `plt.show(); plt.close(fig)` instead — the executed
  notebook itself, once saved, *is* the persisted artifact, so there's
  nothing left to write to disk. Say so in a short markdown note near the
  setup cell so a future reader isn't confused by the divergence from the
  original code's own file-writing behaviour.
- Reuse the source code's function/class bodies **verbatim**, sliced by
  exact line number (confirm each range's start/end by viewing the file
  first — don't retype or paraphrase the code by hand).
- A short "structure" note near the top explaining what the main
  functions/classes do and how each embodies a claim the tutorial makes;
  a short "provenance" note at the end linking back to both canonical
  source files.

**6. Execute the notebook.**
- Make sure `nbformat`, `nbconvert`, `jupyter_client`, `ipykernel`, and
  (if you'll want it) `nbstripout` are installed, and that a kernel is
  registered (`python3 -m ipykernel install --user --name python3`).
- Time the underlying code standalone first, the same way the project
  normally runs it, to get a realistic per-cell timeout budget — anything
  simulation- or data-heavy commonly runs several minutes, past the
  ~300-second hard limit most tool-call environments impose on a single
  command.
- Run execution fully detached so it survives across tool calls, then
  poll rather than blocking on one long call:

  ```bash
  setsid nohup jupyter nbconvert --to notebook --execute --inplace \
    <name>.ipynb --ExecutePreprocessor.timeout=<budget_seconds> \
    --ExecutePreprocessor.kernel_name=python3 \
    > nbexec.log 2>&1 < /dev/null &
  ```

  `setsid` is what matters here — plain `nohup ... &` alone can still be
  killed when the invoking shell session ends between tool calls. `disown`
  is a bash builtin and unavailable if the environment's `/bin/sh` is
  dash; skip it, `setsid` alone is sufficient. Poll with
  `pgrep -af nbconvert` and `tail nbexec.log` every couple of minutes.
- After it finishes, scan every code cell's outputs for
  `output_type == "error"` before trusting the run.
- If keeping a stripped companion: `jupyter nbconvert --to notebook
  --clear-output --output <name>.stripped.ipynb <name>.ipynb`. Confirm no
  code cell retains `outputs` or a non-null `execution_count`.
- If a live value differs from a number the tutorial's prose quotes
  elsewhere (e.g. a bug fix landed in the code since the tutorial was
  written), don't silently reconcile them — flag the discrepancy plainly
  (commit message, PR description, or directly to the person) and let the
  live value stand as current ground truth.

**7. Lint before committing, if the project has (or should have) a
convention to check.**
- If the source docs use a GitHub-specific math escape (see "First, learn
  the project's own conventions"), the project likely already lints for
  it — check for a leftover instance of that convention in the notebook's
  markdown cells (it should never appear there) plus a basic sanity check
  that `$`/`$$` delimiters are balanced per cell. Mirror the project's
  existing linter's reporting style if one exists, as a small,
  clearly-separate tool — the two conventions being checked are opposites,
  not variations on the same rule, so don't try to merge them into one
  tool.
- Re-run whatever the project's existing documentation linter is against
  any `.md` file you touched.

**8. Deliver however this project actually takes changes** (see "First,
learn the project's own conventions"): commit and push directly, open a
pull request, or produce a patch bundle for a maintainer to apply by hand.
If it's a patch bundle, verify every patch with `git am` against a
**fresh clone** of the current upstream before presenting it — not just
against your own working copy, which can silently diverge (see the
diverging-branches gotcha below).

## Known gotchas (all previously hit — check for every one, every time)

- **Wrong math delimiters** (step 4). Symptom: the rendered notebook shows
  literal backslashes and backticks around what should be math, or a code
  block whose first line is literally the word "math". This is a GitHub
  notebook-rendering behaviour, not specific to any one repo — it will
  recur in any project whose docs use the backtick-dollar/fenced-`math`
  escape.
- **Relative links that 404** (step 4). Symptom: an error naming a
  40-character hex string as if it were a branch, with the file's actual
  leading directory missing from the reported path. That hex string is a
  commit SHA, not a branch, even though GitHub's error message calls it
  one — this is also a general GitHub notebook-rendering behaviour.
- **Figures needing two computation steps' data can't render early**
  (step 2). Don't force one to appear exactly where the tutorial first
  mentions it if its inputs aren't both ready yet.
- **Off-by-one indexing** when splitting a tutorial into numbered sections
  programmatically — if section markers include a title/preamble before
  the first numbered section, the loop index and the section number are
  not the same number; double-check against the actual heading text,
  don't assume.
- **Local branches silently diverging from a remote a previous session
  already pushed to.** If you built a local commit in an earlier session
  and the project owner has since applied a *different* patch derived
  from the same content, your next `git pull --ff-only` will refuse with
  "Diverging branches." Fix: `git fetch origin`, then
  `git reset --hard origin/<branch>` to match upstream exactly before
  building the next fix on top — don't merge or rebase the stale local
  commit into the history.

## Worked example

This pattern was developed against a real project, WPMW
(`billpage/wpmw`): `docs/supplement/emission_and_absorption.md` +
`src/demo_emission_and_absorption.py` → `docs/notebooks/emission_and_absorption.ipynb`
(stripped, on `main`) + `notebooks/emission_and_absorption.ipynb`
(rendered, on an orphan `output` branch reserved for generated content,
delivered via a patch-bundle workflow to a maintainer who doesn't accept
direct pushes). Its three-round git history — initial build, math-delimiter
fix, relative-link fix — is a concrete example of every gotcha above; the
specific paths, branch name, and delivery mechanism are that project's own
choices, not requirements for using this skill elsewhere.
