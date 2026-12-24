---
name: "physics-research-methodology"
description: "How the user approaches independent, single-investigator theoretical/computational physics research (trajectory-based and particle-based approaches to quantum foundations, and adjacent numerical-physics projects) across Claude Projects -- pairing rigorous derivation with numerical verification against exact solutions, a documentation record that substitutes for peer review, and repo/tooling conventions that scale up as a project matures. Use this whenever working in one of the user's physics research projects, including: proposing or reviewing a derivation, debugging or extending a numerical implementation, running long numerical sweeps (Kaggle batch kernels), deciding how to document a new result, setting up or growing a project's GitHub repo conventions, or judging what a project's documentation or tooling is missing relative to the user's more mature projects."
---

# Physics Research Methodology

Applies to the user's independent theoretical/computational physics
projects. There is no peer-reviewed venue or department checking this
work as it happens; the habits below exist to stand in for that -- a
versioned, dated record of what was claimed, what was verified, and
what's still open, checkable against what actually justified it rather
than against memory. Whatever gets added to a project should serve
that purpose, not just look rigorous.

This skill was written by comparing several of the user's projects at
different ages (wpmw, M5, and others still Claude-Project-only) rather
than generalizing from one. The differences between them are treated
as maturity, not inconsistency -- see "Growing a project's
infrastructure" below.

## The core research loop (applies from day one, no repo required)

1. **Theory before code.** Derive the mathematical constraints or
   claims first; implement second.
2. **Verify against something exact.** Every non-trivial numerical
   result gets compared against an analytical solution or a known
   limit. Recurring benchmark problems across the user's projects include
   colliding Gaussian wave packets, particle-in-a-box, double-slit
   configurations, and barrier transmission (Eckart, inverted-pair).
   Energy/norm conservation is an acceptable near-term target when
   exact agreement with QM isn't expected yet (e.g. results that only
   hold in a large-N limit).
3. **Debug to root cause, not symptom.** When a fundamental
   instability shows up, prefer redesigning the piece that's actually
   wrong over patching around it -- e.g. rejecting a clipped quantum
   potential in favour of a log-density reformulation that removes the
   singularity honestly.
4. **Proved, then exact, then numerical.** Weigh a check by what it
   establishes, and use each tool for what it does best.
   - **Lean for what the notes rely on.** A statement that a note's
     argument rests on and that follows from definitions -- an
     algebraic identity, a lemma, a property of an algorithm -- is
     proved in Lean 4 with Mathlib (skill `lean`), in the repository's
     `lean/` project, and counts as a recorded result under that
     skill's rules. State it as generally as it holds (any module,
     any commutative ring) rather than in a chosen rank or basis, and
     say in words what the Lean statement says and how it maps to the
     claim in the paper or note: a true theorem can still be the wrong
     reading.
   - **Computer algebra for quick checks and exploration.** Before
     spending effort on a proof, filter conjectures with a check that
     can fail quickly, and use computer algebra for what Lean does
     badly: computing examples, finding side conditions, solving for
     unknown coefficients, large expansions, integrals. SymPy is
     convenient inside Python demos but is not a requirement; Maxima,
     FriCAS (strong on symbolic integration; skill `fricas`), PARI/GP
     (exact series and number theory), REDUCE (gamma-matrix traces,
     exterior calculus, noncommuting operators; skill `reduce`, which
     installs it in any chat) and FORM (very large expansions) may suit
     a problem better. Maple 2022, with packages such as
     DifferentialGeometry, and SageMath (exterior and Clifford algebras
     over any ring, ideals, finite fields) run on the user's server (skills
     `maple`, `sage`); a check from any of them that a note cites is a
     recorded run (the script in the repository, the version and date
     with the result). Build such checks into the companion demo so
     they run with every verification and print the residual (`= 0`)
     or the exact coefficients.
   - **Numerics for what cannot be done exactly**: sampling, dynamics,
     finite reach, discretisation.
   - **Reasoning proposes; it does not verify.** A derivation by
     Claude, or a review by another conversation, is a proposal until
     one of the checks above confirms it; independent reviews are
     worth having because each catches errors the other makes.
   The note says which statements are proved in Lean, which are
   checked exactly and with which system, and which numerically.
   Practical point: represent a generic potential by symbolic Taylor
   coefficients, $V(x+z) = \sum_k a_k z^k/k!$, rather than an
   undefined function; in SymPy (and likewise Maxima) the latter
   leaves unevaluated derivative objects (`Subs`/`Derivative`,
   `at`/`diff`) that won't simplify.
5. **Say explicitly what a new result inherits and what it retracts**
   from earlier work, rather than leaving a correction implicit.

## Working with the user

- Push back on imprecise claims -- the user's own habit is to correct
  imprecise framing when it is caught ("explores branches
  automatically" became a more careful claim about what's actually
  estimated), and wants the same scrutiny applied to that framing,
  not just Claude's.
- Prefer mathematical formalization over qualitative analogy when a
  claim can be formalized.
- Engage substantively with unexpected or negative results instead of
  smoothing over them. A no-go lemma or a withdrawn conjecture is as
  valuable a note as a positive result, and gets documented the same
  way.
- The user decides ontological and design questions; Claude runs probes,
  proposes results, drafts the note and demo, and prepares delivery
  (a patch, a file, a plain summary -- whatever the project's current
  stage calls for).

## Growing a project's infrastructure

Not every project needs all of this from message one. Comparing a
newer repo (M5) against an older one (wpmw) that started from the same
place shows real, identifiable tiers rather than arbitrary variation --
add each layer when the project is mature enough to want it, not
before, and expect most of the user's threads to currently sit below
tier 1.

### Tier 0 -- exploratory, no repo yet
Just the core loop above. Numerical work as Python scripts or
notebooks in the Claude Project; no fixed documentation structure.

### Tier 1 -- a GitHub repo exists
- Document directories, under `docs/` or at the repository root:
  `analysis/` (derivations and review notes), `supplement/` (background,
  worked test cases, source-memo reviews), `notebooks/`, and
  `algorithm/` (canonical specs precise enough to re-implement) only if
  the project has something to implement. The split appears
  independently in wpmw and M5, so treat it as the default rather than
  inventing a new layout per project. To create one, use the
  `research-repo-scaffold` skill.
- One `output_path(filename)` helper per project, driven by a
  project-specific env var (`WPMW_OUTPUT`, `M5_OUTPUT`, `OZ_OUTPUT`, ...) that falls
  back to `./output` when unset. Never hardcode `/home/claude/`,
  `/mnt/user-data/outputs/`, or `/kaggle/working/` in a script. Never
  `shutil.copy2` a second copy of an output to a different location --
  if a figure also needs to land in the repo's own citable record
  (e.g. an orphan `output` branch), write it through a second helper
  call (`docs_path`), not a filesystem copy.
- Delivery workflow: see the `git-patch-bundle-workflow` skill (Mode A,
  patch bundle, or Mode B, branch and pull request when push access is
  attached). The essential shape, confirmed in wpmw and M5: Claude
  always re-fetches before branching (never stacks on local state the user
  may already have merged past), the user is the only one who changes the
  main branch, and in Mode A every patch is verified with `git am`
  against a second, fresh clone before it's handed over.
- Drop version suffixes from filenames (`_v2`, `_v3`, `_second_half`)
  -- git already tracks revisions, and a stray version suffix in a
  filename is a sign this convention hasn't been adopted yet.
- Long runs go to the user's server (skill `server-compute`) when the
  chat can reach it, otherwise to Kaggle batch kernels driven from the
  sandbox (next section), once the repo is public and scripts write through
  `output_path`.

### Long numerical runs: Kaggle batch kernels via the API

First choice, when the chat has the `run_python` and `submit_job` tools:
the user's server, with 6 cores and a GPU (skill `server-compute`). Use
Kaggle when the server cannot be reached or is busy, or for a stronger GPU.

Use for anything longer than about ten minutes in the sandbox, and for
sweeps over seeds or parameters. The sandbox has few cores; a Kaggle
CPU kernel had 4 (wpmw, October 2026), so a parallel sweep runs about
twice as fast, costs nothing within Kaggle's free quota, and keeps
running without the session. Choose a GPU only when the code uses one
(CuPy); pure NumPy gains nothing from it. Quick checks stay in the
sandbox.

**Make the script sweep-ready first.** A sweep mode that runs seeds
in parallel (`multiprocessing`, one worker per CPU), writes one CSV row
per run through `output_path`, prints progress as each run finishes,
and prints a mean-plus-standard-error summary at the end. Calibrate one
seed of the heaviest setting in the sandbox to estimate the run time.

**Credentials.** The user generates an API token (kaggle.com -> Settings ->
API -> Generate New Token). The current `kaggle` client (2.x, `pip
install kaggle`) accepts it on its own, as `~/.kaggle/access_token`
(mode 600) or `KAGGLE_API_TOKEN`; the legacy username-plus-key
`kaggle.json` also works but is not needed. Never echo the token, and
remind the user to revoke it when the work is done. `kaggle kernels list
--mine` checks it.

**One private script kernel per job**: a directory holding `run.py`
and `kernel-metadata.json`. `run.py` clones the public repo, checks
out a **pinned commit**, optionally applies an embedded patch for
changes not yet on `main` (so a test can run before the user applies
anything), sets the project's output variable to `/kaggle/working`,
runs the script and tees a log:

```python
import os, subprocess, sys
COMMIT, ARGS, PATCH = "<sha>", ["--parts", "D", "--seeds", "8"], ""   # PATCH: `git diff` text or ""
os.environ["<PREFIX>_OUTPUT"] = "/kaggle/working"; os.environ.pop("<PREFIX>_DOCS", None)   # e.g. WPMW_, OZ_
repo = "/tmp/repo"
subprocess.run(["git", "clone", "-q", "https://github.com/<owner>/<repo>.git", repo], check=True)
subprocess.run(["git", "checkout", "-q", COMMIT], cwd=repo, check=True)
if PATCH:
    open("/tmp/p.patch", "w").write(PATCH)
    subprocess.run(["git", "apply", "/tmp/p.patch"], cwd=repo, check=True)
src = os.path.join(repo, "src")
env = dict(os.environ, PYTHONPATH=src)
with open("/kaggle/working/run.log", "w") as log:
    p = subprocess.Popen([sys.executable, "-u", os.path.join(src, "<script>.py")] + ARGS,
                         cwd=src, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                         text=True, bufsize=1)
    for line in p.stdout:
        print(line, end="", flush=True); log.write(line); log.flush()
sys.exit(p.wait())
```

```json
{"id": "<user>/<slug>", "title": "<title whose slug is <slug>>", "code_file": "run.py",
 "language": "python", "kernel_type": "script", "is_private": true,
 "enable_gpu": false, "enable_tpu": false, "enable_internet": true,
 "dataset_sources": [], "competition_sources": [], "kernel_sources": []}
```

In Mode B (a pushed branch), `COMMIT` is the pushed branch head and `PATCH` stays empty; the embedded patch is for Mode A only.

Clone into `/tmp`, not `/kaggle/working`, so the outputs folder holds
only results. Check `git apply --check` against the pinned commit in
the sandbox before pushing. Internet must be on for the clone.

**Run and collect.** `kaggle kernels push -p <dir>` starts it;
`kaggle kernels status <user>/<slug>` polls it (logs are not streamed
while it runs); `kaggle kernels output <user>/<slug> -p <dir>` fetches
the CSVs, PNGs and log once it is complete. Split a sweep across two
or three kernels to run them concurrently (three at once worked).
Rather than polling in a loop, schedule a self check-in (30-45
minutes); on each check-in download what has finished, analyse it,
report, and re-schedule for the rest.

**Record provenance.** Every number reported from a Kaggle run names
the commit, and the patch if one was applied. Figures produced there
can go into the figures patch like locally made ones.

### Tier 2 -- durable, citable record (wpmw's current state)
- Each `<document directory>/README.md` indexes its documents with a
  description of what each one claims. That description is repeated
  verbatim under the document's own title and checked by a small
  linter (parse the README, compare word-for-word against the file,
  fail on drift or on a link to a file that doesn't exist) -- so a
  reader who lands on the file directly (a raw link, a search hit) has
  the same orientation a README reader would, without trusting two
  copies of the same text to stay in sync by discipline. Generalizes
  past abstracts: any time a project states the same fact in two
  places, prefer a small script that checks they still agree over
  hoping they do.
- Lint format-specific conventions (math delimiters, notebook cells,
  link targets) before every commit, and keep unrelated checks in
  separate scripts -- a text-equality check and a math-escaping check
  are different failure modes, not variations on one rule, and a
  shared script just makes failures harder to triage.
- A short AI-authorship disclosure (who does what, what "verified"
  means in this repo, why AI is credited at the commit level but not
  as a research author) and a citation file, once a repo is meant to
  be pointed to from outside the collaboration.

## What not to copy wholesale

The tier-2 specifics above (exact linter shape, ladder numbering,
abstract length) came out of iteration specific to wpmw. A project
earning its way to tier 2 should reinvent its own version of "verify
duplicated text instead of trusting it," not inherit wpmw's literal
choices unmodified. Use this skill to decide *when* to add structure
and *what kind*, not as a template to apply as-is -- and if a project's
own conventions push back against something here, that's a reason to
update this skill, not to force the project into line with it.