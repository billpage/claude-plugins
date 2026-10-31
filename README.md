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

- `main` is protected. Changes arrive through pull requests that Bill merges.
- Bump `version` in `plugins/research/.claude-plugin/plugin.json` with each
  merged change. I have not verified whether Claude Code needs the bump to
  deliver an update.
- Skill text that restates something from another repository (for example the
  tools copied from `billpage/wpmw`) names its source commit, so drift can be
  found by diffing.

## Provenance and known drift

Exported on 2026-10-31 from the copies of the skills that claude.ai synced,
byte for byte; only `marketplace.json`, `plugin.json` and this README are new.
Two bundled scripts differ from their originals in `billpage/wpmw`:

- `github-md-to-pdf/scripts/md_to_pdf.py` is older than `wpmw/src/md_to_pdf.py`.
  wpmw's version adds `--latex-fences`, handling of escaped brackets and more
  glyph mappings. The skill's text says the two are the same file and that the
  wpmw copy is the source of truth, so the fix is to refresh the skill's copy.
- `pptx-voiceover/scripts/pptx_voiceover.py` (19 KB) is a different, smaller
  program than `wpmw/src/narration/voiceover.py` (55 KB), while the skill's
  text tells the reader to download the latter.

Neither has been reconciled. Each needs a decision, then a pull request.
