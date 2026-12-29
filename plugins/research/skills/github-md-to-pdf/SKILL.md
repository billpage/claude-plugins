---
name: "github-md-to-pdf"
description: Converts a GitHub-flavored markdown document with embedded LaTeX math into a PDF with the math correctly typeset — content-equivalent to the GitHub web preview. Works for any GitHub repository, not just one specific project. Use this any time the user wants a markdown doc turned into a PDF, wants to "print", "export", "download as PDF", or share/review a repo doc's math rendering outside GitHub. Trigger this whenever the source markdown uses any GitHub math form — inline $...$, display $$...$$, \(...\), \[...\], backtick-guarded $`...`$, or fenced ```math blocks — since plain Pandoc or generic markdown-to-PDF tools silently mis-render at least the backtick-guarded and fenced-block forms (shown as literal backticks/code instead of typeset equations) and the \(...\)/\[...\] forms (shown as literal text) unless specifically configured. Don't attempt a naive conversion; use this skill's preprocessing step instead.
---

# GitHub markdown → PDF (with math)

Converts any markdown document written in GitHub's conventions into a PDF
with all LaTeX correctly typeset. It works on markdown from any GitHub
repository and is not tied to one project. The source file is never
modified; every repair below is made on a temporary copy.

The script is `scripts/md_to_pdf.py` in this skill, and the same file is
`src/md_to_pdf.py` in `billpage/wpmw`. The repository copy is the source of
truth: when either is improved, port the change to the other.

The bundled copy is byte-identical to wpmw's `src/md_to_pdf.py` at commit
`f202fd7` (2026-12-29), compared the same day. Repositories scaffolded from
wpmw (for example `billpage/oziewicz`) carry their own copy, with a different
import line for their output-path helper. It is only as new as the day it was
copied or last updated, so check it as in step 2 below.

## Why this needs its own approach

Markdown math comes in six forms. GitHub's
[docs](https://docs.github.com/en/get-started/writing-on-github/working-with-advanced-formatting/writing-mathematical-expressions)
document four of them (`$...$`, `` $`...`$ ``, `$$...$$` and ```` ```math ````);
the backslash forms are LaTeX's own and are accepted too. Plain Pandoc
mis-renders four of the six:

| Form | Example | Plain Pandoc |
|---|---|---|
| inline dollar | `$x^2$` | renders natively |
| display double-dollar | `$$x^2$$` | renders natively |
| inline backslash-paren | `\(x^2\)` | **mis-renders** (needs an extension) |
| display backslash-bracket | `\[x^2\]` | **mis-renders** (needs an extension) |
| backtick-guarded inline | `` $`x^2`$ `` | **mis-renders** (not recognised at all) |
| fenced display block | ```` ```math\nx^2\n``` ```` | **mis-renders** (not recognised at all) |

The last two exist so that authors can write LaTeX containing `_`, `*` or
`\` without CommonMark's emphasis and escaping rules mangling it.

`\[` is also CommonMark's escape for a literal `[`, and markdown exporters
use it in prose (`d\[X, α\]`, a citation `\[6\]`). The script reads
`\[...\]` as display math only when the `\[` opens a line; every other
`\[` / `\]` outside code and math stays a bracket. Without that rule Pandoc
tears the bracket out of the sentence and sets it as a display equation.

GitHub and Pandoc also differ outside the math. Each of the following has
broken a real render in `billpage/wpmw`:

- **Prefixed math fences.** A ```` ```math ```` fence indented under a list
  item, or inside a blockquote (`> ```math`), is common in theorem-style
  docs. A regex anchored at a bare ```` ``` ```` misses the closing fence and
  can swallow the rest of the document. The symptom is
  `! Missing $ inserted` or `\mathrm allowed only in math mode`.
- **Wrapped backtick spans.** A `` $`...`$ `` span may be hand-wrapped across
  a source line. A content class that excludes newlines leaves it
  untypeset. The script allows newlines but refuses to cross a blank line,
  since that can only be an unclosed span. (A 2026-09-30 version of this
  skill regressed on exactly this; the repository copy had it right.)
- **Strikethrough containing math.** Pandoc's template loads `soul`, whose
  `\st` crashes on math. The script aliases `\st` to `ulem`'s `\sout`.
- **Lists with no blank line before them.** GitHub renders a bullet list (or
  a list starting at 1.) directly under a paragraph line; Pandoc merges it
  into the paragraph as "text: - item - item".
- **Mermaid diagrams.** Pandoc has no renderer for them, so they come out as
  code blocks.
- **Links to other files.** A relative link such as `../analysis/x.md#s` works
  on GitHub and is dead in a PDF. When the source is in a clone of a GitHub
  repository, the script writes such links out as links to the file on GitHub,
  on the default branch, and reports links to files that do not exist. For a
  file outside a clone it can only warn, so render from the clone.
- **Long lines of code.** GitHub scrolls a wide code block; on a page the line
  runs off the edge, without any warning. The script breaks lines over 88
  characters and continues them with an indent.
- **Images.** Relative paths must resolve against the document's own folder,
  not the working directory. Figures may also live on a branch that is not
  pushed yet, or the sandbox may have no network. In both cases Pandoc only
  warns and drops the figure.
- **Glyphs missing from DejaVu Serif** (✓ ✗ ✔ ✘ ≅ ⋆ ∎ 𝓗). These are
  silently omitted unless mapped; the script maps these eight to math
  symbols when `newunicodechar` is installed. Watch Pandoc's
  `Missing character` warnings for others.
- **Markdown exported from an editor** (e.g. Claude Docs). Display formulas
  arrive as ```` ```latex ```` fences, which GitHub shows as code; pass
  `--latex-fences` to typeset them. Prose brackets arrive as `\[ \]`
  (handled above). Embedded diagrams are dropped to a placeholder line, so
  re-insert them as images before rendering.
- **Control characters in the source.** When the markdown was generated
  from a non-raw Python string, `\a`, `\b`, `\f`, `\v` or `\t` get eaten:
  `\approx` becomes BEL + `pprox`, and `\thinspace` becomes TAB +
  `hinspace`. GitHub shows garbage and LaTeX stops with
  `Text line contains an invalid character`. This is a defect in the
  **source**, so fix it there and tell the user. Don't paper over it in the
  PDF.
- **Missing TeX packages** in a fresh container: `lmodern.sty`, and
  `soul.sty`/`ulem.sty`.

## How to do the conversion

1. **Check prerequisites** on `PATH`: `pandoc` and `xelatex`, plus the TeX
   packages. Install anything missing in one go:

   ```bash
   which pandoc xelatex
   kpsewhich lmodern.sty soul.sty ulem.sty hyphenat.sty newunicodechar.sty
   apt-get install -y pandoc texlive-xetex lmodern texlive-plain-generic texlive-latex-extra
   ```

   `newunicodechar` (in `texlive-latex-extra`) is optional; without it the
   check marks and crosses are dropped, as before.

2. **Get a current copy of the script.** Candidates, in order:
   - inside `billpage/wpmw`: `src/md_to_pdf.py`;
   - this skill's bundled `scripts/md_to_pdf.py`;
   - a fresh clone: `git clone --depth 1 https://github.com/billpage/wpmw.git`,
     then `src/md_to_pdf.py`.

   Check before using one:

   ```bash
   grep -c 'def wrap_code' md_to_pdf.py               # 1 = current version
   grep -c '_BACKTICK_DOLLAR = .*re.DOTALL' md_to_pdf.py  # must be 1
   ```

   Never use a copy without the `re.DOTALL` backtick pattern: it leaves
   wrapped `` $`...`$ `` spans untypeset. A copy without `separate_lists`
   is older but safe; it just lacks the list, mermaid, image-map, glyph and
   control-character repairs. A copy without `has_contents` always generates a
   table of contents, and links between sections are dead in its PDFs. A copy without
   `link_to_repository` leaves relative links to other files dead, and one
   without `wrap_code` lets long lines of code run off the page. If two
   copies differ, use the newer and tell the user they have drifted.

3. **Run it:**

   ```bash
   python3 md_to_pdf.py path/to/doc.md -o output.pdf
   # figures referenced by URL but available locally:
   python3 md_to_pdf.py doc.md -o out.pdf \
       --image-map https://raw.githubusercontent.com/OWNER/REPO/BRANCH/figures/=./local_figures
   ```

   Options:
   - `--image-map PREFIX=DIR` (repeatable) rewrites image URLs.
   - By default a table of contents is generated only if the document has no
     list of contents of its own (a list of links to its sections, as notes
     in wpmw have). `--toc` generates one in any case, `--no-toc` never does.
   - `--no-mermaid` leaves ```` ```mermaid ```` blocks as code.
   - `--allow-control-chars` renders despite the pre-flight report.
     Only use this when the user has said so.
   - `--latex-fences` typesets ```` ```latex ```` fences as display math
     (exported markdown; off by default because GitHub shows them as code).

   With no `-o`, inside wpmw the PDF goes through `output_path()`; a
   standalone copy writes `<stem>.pdf` beside the input. If another project
   has its own output-location convention, pass `-o` accordingly. Don't use
   a path tied to the current environment.

   The script does the following, in order:
   - refuses to render if the source contains control characters or eaten
     escapes, and lists the line numbers;
   - draws ```` ```mermaid ```` blocks to PNG with mermaid-cli (`mmdc`, or
     `npx -p @mermaid-js/mermaid-cli`), pointing Puppeteer at a local
     Chromium (`$PLAYWRIGHT_BROWSERS_PATH/chromium`, or `chromium`/
     `google-chrome` on `PATH`), and leaves them as code with a warning if
     that fails;
   - applies the image maps;
   - separates lists from the paragraphs above them;
   - converts all math forms, keeping each fence's prefix and allowing
     wrapped backtick spans;
   - renders with xelatex, resolving relative images against the document's
     folder, with `ulem` strikethrough and the glyph mapping;
   - scans the PDF text for leftover math markup, ignoring syntax that the
     document itself quotes in code (so a style guide is not flagged).

4. **Sanity-check the result.** Don't trust a zero exit code, because LaTeX
   can "succeed" with mangled output. The script's post-flight warnings are
   the first check. Then rasterize a few pages, especially ones with
   theorem blockquotes, tables, lists and figures, and look at them:

   ```bash
   pdftoppm -r 70 -png -f 2 -l 5 output.pdf /tmp/page
   ```

   Confirm that every math form present in the source rendered as a typeset
   equation, not as literal backticks, a code block or raw `\(...\)` text.
   Also confirm that lists are lists and figures are present. To know what to
   look for, count the forms the source uses:

   ```bash
   grep -c '```math' doc.md; grep -c '\$`' doc.md; grep -c '\\(' doc.md
   grep -c '^[ >]\+```math' doc.md    # prefixed fences
   ```

5. **Report source defects separately.** If the pre-flight found control
   characters, fix them in the source file (and in any commit or patch
   carrying it). Then say so in the reply, because the file on GitHub is
   broken too.

6. **When changing the script,** re-render every markdown file in a real
   repository with the old and new versions and compare: every file should
   still render, and `pdftotext` output should differ only where a fix was
   intended. The 2026-10-01 sweep over all 50 wpmw markdown files found
   exactly two intended differences (a mermaid diagram now drawn, four
   relative-path figures now found).

## Doubled-backslash escapes

The script reduces GitHub's doubled-backslash workaround (`\\{`, `\\}`,
`\\,` ...) back to single-backslash form, but only within genuine
`$...$`/`$$...$$` spans as originally written. It never touches content
that came from a ```` ```math ```` block or a `` $`...`$ `` span. Those
already use natural single-backslash LaTeX and may contain a deliberate
`\\` line break, for example inside `\begin{cases}`.

Skipping this distinction produces a document that looks fine structurally
but has stray line breaks wherever the workaround was used: each doubled escape turns into a spurious line break followed by
the bare punctuation character.

## Fidelity to the GitHub preview

The result is **content-equivalent**, not pixel-identical. It uses LaTeX's
own typesetting (fonts, line-breaking, no syntax highlighting) rather than
GitHub's MathJax/KaTeX, so the equations and structure are the same and the
look is different.

Pixel fidelity would mean driving a headless browser against the live
`github.com/.../blob/...` page, which is slower, more fragile, and requires
the file to be pushed already. Flag this tradeoff to the user rather than
silently picking one.

## Adapting to a specific project

If this is done repeatedly for one repository, respect that repo's own
conventions:

- an output-path helper;
- its markdown/math linter, which should pass on the source before
  rendering (the wpmw linter did not catch a BEL character, so keep the
  pre-flight here);
- figure locations to pass to `--image-map`;
- its patch-bundle workflow, if a source fix has to be handed to a
  maintainer.
