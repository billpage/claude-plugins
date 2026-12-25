# claude-plugins

Bill Page's Claude skills, kept under version control. One marketplace
(`billpage-plugins`) with one plugin (`research`) holding thirteen skills.
The skills were written with Claude and reviewed by Bill Page (see
[AI collaboration and authorship](#ai-collaboration-and-authorship)); code and
skills are MIT-licensed, this README and `AI-USE.md` CC BY-SA 4.0 (see
[License](#license)).

```
.claude-plugin/marketplace.json     the catalogue
plugins/research/
  .claude-plugin/plugin.json        plugin manifest
  skills/<name>/SKILL.md            one folder per skill (+ scripts/, references/, templates/)
tools/check_catalogue.py            checks this README and the manifests against the skill folders
.github/workflows/catalogue.yml     runs that check on every pull request and push to main
```

| Skill | Purpose |
|---|---|
| `physics-research-methodology` | How the research is done: derive, verify (proved in Lean, then exact, then numerical), record. Tiers of repo infrastructure. |
| `research-repo-scaffold` | Create a new research repository modelled on `billpage/wpmw`. |
| `git-patch-bundle-workflow` | Delivering changes to a repository with a human gatekeeper. |
| `github-md-to-pdf` | Typeset GitHub-flavoured markdown with LaTeX math as PDF. |
| `notebook-companion` | Executed Jupyter notebook that pairs with a tutorial and its code. |
| `pptx-voiceover` | Narrate a slide deck from its speaker notes. |
| `maple` | Run Maple 2022 in the container on the server (local `run_maple` tool in desktop-app chats, or the runner scripts); show a run as a typeset worksheet page. |
| `sage` | Run SageMath 10.10 in its container on the server (local `run_sage` tool in desktop-app chats, or the runner scripts, as for Maple); conventions of its exterior and Clifford algebras; record-keeping for a recorded run. |
| `fricas` | Run FriCAS 1.4.0 (SBCL 2.6.10) in its container on the server (local `run_fricas` tool in desktop-app chats, or the runner scripts); release and dev builds; Spad and Aldor compilation; error and output semantics; record-keeping with FriCAS's unit-test package. |
| `reduce` | Install and run REDUCE (2026-03-08 snapshot) in the current workspace with the bundled runner, no container; errors that REDUCE hides made visible; EXCALC, gamma-matrix and noncommuting-operator notes; record-keeping. |
| `lean` | Check Lean 4.36.0 proofs with Mathlib v4.36.0 in its container on the server (local `run_lean` and `lean_build` tools in desktop-app chats, or the runner scripts); repositories with a `lean/` project built from pushed branches; pins; `sorry` and `#print axioms` rules for recorded results. |
| `server-compute` | Run plain Python, C and CUDA on the server (local `run_python` and job tools in desktop-app chats, or the runner scripts), including background jobs of many hours; choosing between vectorised C and the GPU; recording a run. |
| `meeting-screen-review` | Review a recorded meeting from its video and transcript: recover the scrolled document or the slides on the shared screen, align them with who said what, check the math, write the review as markdown and PDF. |

## Where things are

Files that a skill bundles, so they are found without opening every skill:

| File | In skill | What it is |
|---|---|---|
| `scripts/md_to_pdf.py` | `github-md-to-pdf` | Markdown with LaTeX to PDF. Copy of wpmw's `src/md_to_pdf.py` (AGPL there, MIT here; see `AI-USE.md`). |
| `references/pronunciations-physics.json` | `pptx-voiceover` | Example pronunciation map for physics terms. |
| `templates/worksheet.html` | `maple` | Page template for a Maple run shown as a typeset worksheet. |
| `scripts/run_reduce.py` | `reduce` | Installs the official REDUCE build (checked by SHA-256) and runs a script with a meaningful exit status; `--selftest` after changing it. |
| `scripts/screen_doc.py` | `meeting-screen-review` | Shared-screen pipeline: contact sheet, sharing sessions, scroll tracking and stitching, slide states, transcript alignment, timeline figure. |
| `references/review-template.md` | `meeting-screen-review` | Outline of a meeting review. |
| `scripts/selftest_slides.py` | `meeting-screen-review` | Self-test of slides mode on a synthetic recording with known answers; run after changing `screen_doc.py`. |

Run `python3 tools/check_catalogue.py` after adding, renaming or removing a skill
or a bundled file. It fails if a skill folder is missing from the table above, or
the table names one that does not exist, if a bundled file is missing from the
file table, or if the two manifest descriptions differ.
CI runs the same check (job `catalogue`), and `main` accepts a pull request only
when it passes.

## Using it

```bash
claude plugin marketplace add billpage/claude-plugins
claude plugin install research@billpage-plugins
claude plugin validate .                                 # after every edit
```

## Updating the server copies

The server and the workstation keep their own copies of some skills under `~/.claude/skills/<name>/`
(currently `maple`, `sage`, `fricas`, `lean` and `server-compute`). After merging a change to one of those skills,
run this on each machine, with `SKILL` set to the skill's name:

```bash
SKILL=fricas
cd /tmp && rm -rf cp-skill && git clone -q --depth 1 git@github.com:billpage/claude-plugins.git cp-skill
cp ~/.claude/skills/$SKILL/SKILL.md ~/.claude/skills/$SKILL/SKILL.md.bak-$(date +%Y%m%d)
cp cp-skill/plugins/research/skills/$SKILL/SKILL.md ~/.claude/skills/$SKILL/SKILL.md
sha256sum cp-skill/plugins/research/skills/$SKILL/SKILL.md ~/.claude/skills/$SKILL/SKILL.md
rm -rf cp-skill
```

The two checksums must be the same. Delete the `.bak` file once they are.

The repository has been public since 13 December 2026, but the clone still goes over
ssh, which works on both machines. Wrapper scripts that are not
tracked here (such as `run_maple.sh`) are not touched.

## Rules

- `main` is protected by the repository ruleset "protect main": no deletion, no
  force-push, changes only through a pull request, and the `catalogue` check must
  pass. No approving review is required, because Bill is the only reviewer.
  Claude pushes a `claude/<topic>` branch, and Bill reviews and merges the pull
  request. Merged branches are deleted automatically.
- Run `python3 tools/check_catalogue.py` and `claude plugin validate .` after every edit.
- Bump `version` in `plugins/research/.claude-plugin/plugin.json` with each
  merged change. I have not verified whether Claude Code needs the bump to
  deliver an update.
- Skill text that restates something from another repository (for example the
  tools copied from `billpage/wpmw`) names its source commit, so drift can be
  found by diffing.

## AI collaboration and authorship

The skills and their scripts are drafted by Claude (Anthropic) and reviewed and
merged by Bill Page, who decides what they say. Claude is credited as commit
author, not as an author of the work. [`AI-USE.md`](AI-USE.md) gives the details,
what a skill's claims rest on, and how this bears on copyright.

## License

- **Skills, scripts, manifests and tools** (everything under `plugins/`, `tools/`
  and `.github/`): [MIT](LICENSE). A skill is a program for an agent, and its
  `SKILL.md` and bundled files are reused together, so one permissive licence
  covers the whole skill folder.
- **Documents about the repository** (`README.md`, `AI-USE.md`): [Creative Commons
  Attribution-ShareAlike 4.0 International](LICENSE-DOCS) (`CC-BY-SA-4.0`).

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
- `maple` was imported on 2026-10-31 from the copy claude.ai synced, then extended
  (protected names, worksheet view, `templates/worksheet.html`). The server also
  holds its own copy under `~/.claude/skills/maple/` together with `run_maple.sh`,
  which is not in this repository. After merging a change to this skill, update the
  server copy of `SKILL.md` to match (see "Updating the server copies"); the
  wrapper script is not tracked here.
  Version 0.3.7 (2026-11-23): the claude.ai route is now a local stdio MCP server
  started by the desktop app (`~/maple-connector/maple_mcp.py --stdio`), not the
  retired tunnel connector; the runners are `run_maple_container.sh` (the server) and
  `run_maple_ssh.sh` (other LAN machines) in `~/maple-connector`, also not tracked
  here. Scripts must not start with `restart;`.
- `sage` was written on 2026-11-24 (version 0.4.0) from the SageMath cross-checks in
  `billpage/oziewicz` (`supplement/cartan_calculus_in_sympy.md` §§13.5–13.6) and from
  probes of the `run_sage` tool: container user `sage`, working directory
  `/home/sage/work/runs` (persists between runs), saved copies in
  `~/sage-work/host-runs/` on the calling machine, a run stops at the first error.
  The container runs on the server next to Maple's and is reached by the same kind of route
  (B. Page). Version 0.4.1 (2026-11-24): the routes are recorded. The chat tool is a
  local stdio MCP server started by the desktop app (`~/maple-connector/sage_mcp.py`);
  the runners for Claude Code sessions are `run_sage_container.sh` (the server, `docker
  exec`) and `run_sage_ssh.sh` (other LAN machines, ssh to the server), both in
  `~/maple-connector` and not tracked here (copies are kept in the claude.ai project
  "Compute"). As for `maple`, the server and the workstation hold copies of the skill under
  `~/.claude/skills/sage/`; after merging a change to this skill, update them to match
  (see "Updating the server copies").
- `fricas` was written on 2026-11-24 (version 0.5.0) in the claude.ai project "Compute",
  together with the `fricas` container and `run_fricas` tool (`billpage/fricas-docker`).
  Version 0.5.1 (2026-11-24, FriCAS project): a section on Spad add-on libraries
  compiled from a git branch (fetch at a commit with `curl`, `)compile` in one run,
  `)lib` twice and test in a second run, because of a COSIG load-order problem in
  1.4.0's `)lib`), checked on `billpage/fricas-dev` commit `74b375b8` (runs
  `<HOST>-20261124-221331-addon-compile`, `<HOST>-20261124-221344-addon-test`: 47 tests,
  0 unexpected failures); and the `fricas-dev` branch layout (`master` mirrors
  upstream, `dev` is Bill's experimental FriCAS, PRs from `claude/<topic>` into `dev`).
  Version 0.5.2 (2026-11-25, FriCAS project): `testsuite`/`testcase` clear macros as
  well as variables (found when a recorded run silently fell back to `Expression`;
  run `<HOST>-20261125-112833-sympair-recorded`; `<HOST>` is the workstation's hostname).
  The server and the workstation hold copies under `~/.claude/skills/fricas/`; after merging a
  change to this skill, update them to match (see "Updating the server copies"; last
  recorded 2026-11-25 for `f57cc86`, sha256 `032b077f…`).
  Version 0.8.1 (2026-12-16, "Compute" project): a section on Aldor, after the compiler and
  FriCAS's Aldor interface were added to the container (`billpage/fricas-docker` PR #3). Its
  examples and notes were run that day with FriCAS 1.4.0 and Aldor `7814859a`: on the server
  in runs `20261216-202216-dual-aldor` (a domain used from Spad), `-202218-aldor-bad`
  (compile error stops the run), `-202234-aldor-dev-variant` (dev build without Aldor),
  `-202235-aldor-noret` (missing return type), `-202252-aldor-unqualified` (`)show` on an
  Aldor package) and `-202441-skill-aldor-section` (the section's example, and `sq 3` not
  found); the rest (a Spad package's
  operations found unqualified, Spad code not visible to Aldor, when `import from` is
  needed) in the same versions in Claude's workspace.
  Version 0.8.2 (2026-12-18, "Compute" project): the Aldor section rewritten after a survey
  of Aldor in FriCAS (release and dev build, Aldor `7814859a`), and the
  `aldor_uses_spad` parameter of `run_fricas` (`billpage/fricas-docker` branch
  `claude/aldor-spad-bridge`). New examples run on the server: `20261218-123024-skill-aldor-types`
  (unions, records, `apply`, conditional exports; release), `-123031-skill-aldor-rep-trap`
  (`import from Rep` must fail; dev) and `-123114-skill-aldor-two-files` (`#library` of a
  second file; release; it also showed that a plain `)system aldor` line fails and does not
  stop the run). The survey runs behind the other notes, all on 2026-12-18: rings must
  define `Integer *` (`-120507-aldor-full-C-field`, `-120523-aldor-full-C2-field`),
  `)show` on an instantiated domain (`-120735-aldor-full-D2-categories`), `extend`
  (`-120750-aldor-full-E-extend`), Spad and Aldor categories (`-120816`), Spad from Aldor
  (`-120817`, and the bridge by hand in `-120957-aldor-full-G3-spad-bridge`), and `Matrix`
  indexing (`-120414-aldor-matrix-index`, `-120243-lsmp-aldor-first`). The bridge example
  and the categories through it were run in Claude's workspace through the MCP server,
  since the server copy of the tool predates the parameter. The numbered problems are
  those of `billpage/fricas-symbolic` `docs/upstream/README.md`.
  Version 0.8.3 (2026-12-21, FriCAS project): problems 4, 8, 9, 10 and 12 are fixed
  upstream (fricas/fricas #255–#259) and in the dev build of fricas-dev `dev` at
  `43d0d8e`, so the Aldor notes now say which behaviour is the release's and which the dev
  build's: unqualified Aldor operations, `)what op` and `)show` work on the dev build
  (`)show` of a category still lists nothing), categories need no qualification, `Matrix`
  indexing works, `)lib` of a `.ao` alone works, and a library compiled and loaded by the
  dev build needs one `)lib`. Spad still cannot use an Aldor category. Also: pull the
  server's clone before `fricas-dev-build`, and use `--clean` after merging upstream or
  changing algebra. Runs on the server with `variant="dev"`, all 2026-12-21:
  `20261221-125325-skill-aldor-dev-recheck`, `-125330-skill-spad-uses-aldor-cat-dev`,
  `-125336-skill-libdir-compile-dev`, `-125339-skill-libdir-once-dev`,
  `-125052-devel-verify-pr14`.
- `lean` was written on 2026-11-26 (version 0.6.0) in the claude.ai project "Compute",
  together with the `lean` container and the `run_lean`/`lean_build` tools
  (`billpage/lean-docker`, PRs #1–#3). Its statements about the tools come from that
  day's tests: the workspace tests with a stand-in `docker` (PR #3) and the acceptance
  tests from a chat (statuses 0, 4, 1, 124 and 3; `lean_build` fetching
  `fricas-symbolic` over ssh), plus a probe of the tactics it names (run
  `20261126-151140-skill-probe`: `omega`, `linarith`, `positivity`, `field_simp`,
  `grind`, `decide`, `exact?`; `native_decide` adds an axiom). As for `fricas`, the server
  and the workstation should hold copies under `~/.claude/skills/lean/` (see "Updating the
  server copies").
  Version 0.6.1 (2026-11-26): made explicit that the container serves any repository
  with a `lean/` project, not only fricas-symbolic; a table of Mathlib areas for the
  other projects (Clifford and exterior algebras, quadratic forms, matrices, inner
  products, derivatives, integrals), checked in run `20261126-151648-mathlib-areas`;
  cross-system verification generalised beyond FriCAS; the Clifford convention (`v² = Q(v)`, anticommutator = `polar Q` = 2g, as in Sage), checked in run `20261126-151720-clifford-polar`.
- `meeting-screen-review` was written on 2026-12-12 (version 0.7.0) in the claude.ai project
  "How to use Claude", from the review of the 9 December 2026 session of a weekly physics seminar
  (Zoom recording reduced to 5 fps, VTT transcript).
  Scroll mode reproduces that review's numbers when rerun from the skill's script: one
  sharing session 13:36–66:22, 256 settled views, 237 of 248 shifts verified at full
  resolution to within 6 px, 96.5 % of a 15-page document, page pitch constant to 2.4 px;
  a 4-minute part processed with `--offset` gave the same page assignments. Slides mode is
  tested only on a synthetic recording with known answers (9 slides, a three-step build, an
  annotation, a moving pointer, a 2-second slide, a return, 25 s of embedded video,
  speaker thumbnails, compression): all 12 still states found with correct boundaries and
  labels, the video reported as unsettled (`scripts/selftest_slides.py` repeats this test).
  Not yet run on a real slide talk.
  Version 0.7.1 (2026-12-12): setup notes in `SKILL.md` (where the script is; ffmpeg,
  NumPy, OpenCV, matplotlib) and `scripts/selftest_slides.py`, which passes in about 30 s
  and fails, as it should, on a copy of the script with `--removed 0.5`.
- `physics-research-methodology`, version 0.7.2 (2026-12-13; written 2026-12-03 as 0.6.2 in PR #22,
  rebased): step 4 "Exact before numerical" became "Proved, then exact, then numerical",
  after Bill's decision in the `billpage/oziewicz` project on 2026-12-03: Lean with Mathlib for what the
  notes rely on, computer algebra for quick checks and exploration, numerics for what cannot
  be done exactly, and reasoning (Claude's or a reviewer's) as a proposal until one of these
  confirms it.
- Version 0.7.3 (2026-12-14), after the repository became public: `LICENSE` (MIT),
  `LICENSE-DOCS` (CC BY-SA 4.0), `AI-USE.md`, and `license` and `repository` in
  `plugin.json`. The skills now say "the user", "the server" and "the workstation"
  instead of names, and leave hostnames, addresses and logins to the runner scripts;
  `maple`'s host path for the container's working directory is replaced by how to
  find it (`docker inspect maple`). Kept because the skills use them: repository
  names, the citation of Oziewicz (1986) in `sage`, "the Oziewicz seminar" as a
  trigger phrase in `meeting-screen-review`'s description, and the names of the
  "Compute" project documents (`claude/strix-*-container-plan.md`).
- `reduce` was written on 2026-12-16 (version 0.8.0) in the claude.ai project "Compute".
  Unlike the other computer algebra skills it describes no container: REDUCE installs in
  a few seconds in a chat's workspace, and a container on the server is on hold (plan in that
  project's `claude/strix-reduce-container-plan.md`). Every statement about REDUCE's
  behaviour, and each code example, was run that day with the PSL build of snapshot
  2026-03-08, revision 7335, on Ubuntu 24.04 (x86_64). `run_reduce.py --selftest` passes
  for both builds (24 checks: known answers, error cases, a timeout, and the tests of excalc,
  cali, physop, odesolve, eds and atensor against their reference logs). The int, linalg
  and specfn tests also match, but only against the logs in the Debian package, because
  the logs in the freestanding build were made at another line width. Not tested: the
  aarch64 build (checksum recorded only) and a CI run. The package list is from the
  manual's table of contents; apart from the packages named above, groebner, defint and
  rlfi were used in a small example, and the others were only loaded.
- `server-compute` was written on 2026-12-24 (version 0.9.0) in the claude.ai project "Compute",
  together with the GPU version of the `sage` container and the `run_python` and job tools
  (that project's `claude/sage-docker/`). The timings are from the server that day: the GPU
  column from the container's own test program (`make trial`), the CPU columns from run
  `20261224-111336-cpu-simd-vs-gpu`, the NumPy scaling from `20261224-102412-cpu-scaling-probe`;
  single short runs. The tools' behaviour (states, limits, queue, restart, out of memory) was tested in
  Claude's workspace with the real image, locally and over ssh, 41 checks each, without a GPU;
  then from a chat on the workstation the same evening, with the GPU (runs `20261224-222853-accept-env` to
  `-223037-accept-after`; out of memory and a container restart were not repeated on the server). The same version points to the skill from `sage` and
  `physics-research-methodology`.
  Version 0.9.1 (2026-12-25): the skill names `billpage/sage-docker` (PR #1, `b30dc2e`) as the
  source of the image and the tools, and this entry records the test from a chat.
