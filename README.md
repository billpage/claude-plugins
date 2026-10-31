# claude-plugins

Bill Page's Claude skills, kept under version control. One marketplace
(`billpage-plugins`) with one plugin (`research`) holding six skills.

```
.claude-plugin/marketplace.json     the catalogue
plugins/research/
  .claude-plugin/plugin.json        plugin manifest
  skills/<name>/SKILL.md            one folder per skill (+ scripts/, references/)
```

| Skill | Purpose |
|---|---|
| `physics-research-methodology` | How the research is done: derive, verify against something exact, record. Tiers of repo infrastructure. |
| `research-repo-scaffold` | Create a new research repository modelled on `billpage/wpmw`. |
| `git-patch-bundle-workflow` | Delivering changes to a repository with a human gatekeeper. |
| `github-md-to-pdf` | Typeset GitHub-flavoured markdown with LaTeX math as PDF. |
| `notebook-companion` | Executed Jupyter notebook that pairs with a tutorial and its code. |
| `pptx-voiceover` | Narrate a slide deck from its speaker notes. |

## Using it

```bash
claude plugin marketplace add billpage/claude-plugins   # the repository is private
claude plugin install research@billpage-plugins
claude plugin validate .                                 # after every edit
```

## Rules

- `main` is **not** protected by GitHub settings: the repository is private,
  and branch protection on private repositories needs a paid GitHub plan. The
  rule is a convention. Claude never pushes to `main`; it pushes a
  `claude/<topic>` branch, and Bill reviews and merges the pull request. Nothing
  technical stops a direct push, so the guarantee is only as strong as that
  instruction. If the plan changes, protect `main` ("Require a pull request
  before merging") and edit this line.
- Bump `version` in `plugins/research/.claude-plugin/plugin.json` with each
  merged change. I have not verified whether Claude Code needs the bump to
  deliver an update.
- Skill text that restates something from another repository (for example the
  tools copied from `billpage/wpmw`) names its source commit, so drift can be
  found by diffing.

## Provenance and known drift

Exported on 2026-10-31 from the copies of the skills that claude.ai synced,
byte for byte; `marketplace.json`, `plugin.json` and this README are new. Two
bundled scripts had fallen behind their originals in `billpage/wpmw`:

- `pptx-voiceover` shipped an older, PowerPoint-only `pptx_voiceover.py` that its
  own text says `voiceover.py` replaced. Resolved in version 0.1.1: the bundled
  copy is removed, the skill downloads wpmw's `src/narration/voiceover.py`
  (checked at wpmw commit `4128ad9`, 2026-10-29), and its documentation covers
  that script's later options.
- `github-md-to-pdf/scripts/md_to_pdf.py` was older than `wpmw/src/md_to_pdf.py`
  (no `--latex-fences`, no handling of escaped brackets, fewer glyph mappings),
  although the skill's text already described those features. Resolved in
  version 0.1.2: the bundled copy is now byte-identical to wpmw commit
  `4128ad9`. Preprocessing was compared old against new on the 62 markdown files
  of wpmw (no differences) and on a sample using the new features. The xelatex
  stage was not run, because the sandbox lacks `ulem.sty`; run a real conversion
  before relying on the new copy.
