---
name: lean
description: Check Lean 4 proofs and build Lean projects with Mathlib in the Docker container on the user's server (Lean 4.36.0, Mathlib v4.36.0). In claude.ai chats started from the Claude desktop app use the run_lean and lean_build tools; in Claude Code sessions use the runner scripts in ~/maple-connector. Use when the user mentions Lean, Mathlib, lake, .lean files or formal proofs, when a statement in a research repository should be machine-checked, or when a repository has a lean/ folder. Covers the pinned versions, how repositories are registered and built from pushed branches, reading results (sorry is not a proof), tactics that need Mathlib, and what counts as a recorded, checked theorem.
---

# Lean 4 and Mathlib

Lean 4.36.0 with Mathlib tag `v4.36.0` (commit `fc4f59e5`) runs in its own Docker
container `lean` on the server, next to the Maple, Sage and FriCAS containers, as the user
`lean`. The container is shared by all of the user's repositories: each keeps its Lean project
in a `lean/` folder. The route is the one the `maple`, `sage` and `fricas` skills
describe: in a chat, a local MCP server that the Claude desktop app starts reaches the
container. Lean and Mathlib are free software (Apache 2.0), so anyone can rerun a check
with their own installation (`lake build` in the project).

| Where you are | How to run Lean |
|---|---|
| claude.ai chat started from the Claude desktop app on the server or the workstation | the tools `run_lean(code, name, timeout, project)` and `lean_build(repo, ref, target, timeout)`, listed as `mcp__remote-devices__lean__run_lean` and `mcp__remote-devices__lean__lean_build` |
| Claude Code session on the server | `LEAN_PROJECT=<project> ~/maple-connector/run_lean_container.sh DIR/STEM.lean [timeout]` and `~/maple-connector/lean_build.sh REPO [REF [TARGET [timeout]]]` |
| Claude Code session on another LAN machine (e.g. the workstation) | the same with `run_lean_ssh.sh` and `lean_build_ssh.sh` (ssh with key login to the server, as set in the runners) |

The runners exit with the statuses below and write `STEM.out` (cleaned) and `STEM.log`
(raw) beside the file. The chat tools are a local stdio MCP server,
`~/maple-connector/lean_mcp.py`, that the desktop app starts from
`~/.config/Claude/claude_desktop_config.json`, with `LEAN_RUNNER` and `LEAN_BUILDER` set
to the container scripts on the server and to the ssh scripts on the workstation.

The setup (Dockerfile, Makefile, `lean-init`, `lean-check`, the tools and their
installer) is in `billpage/lean-docker`; the plan and test record are in the Compute
project, `claude/strix-lean-container-plan.md`. The Lean files live on the server's NVMe disk
under `/var/lib/lean` (`~/lean-home`, `~/lean-work`).

**Tool not available?** Search for `run_lean` by name first (it may be deferred). If it is
not there, tell the user; do not claim a proof checks without running it. The likely causes
are those in the `maple` skill: the chat was not started from the desktop app on the server or the
workstation (web and phone chats never get the tool); the app is not running, or its
configuration changed without a restart (`killall -9 claude-desktop`, then reopen); or the
local server failed to start (`~/.config/Claude/logs/main.log`). A Claude Code session in
the cloud cannot reach the server at all; there, Lean can be installed in the workspace instead
(elan, then `lake +leanprover/lean4:v4.36.0 new <name> math` downloads the Mathlib cache:
about 2.5 minutes and 11 GB of disk per session).

## What a call returns

| Status | Meaning |
|---|---|
| `ok` (0) | no errors, no `sorry` |
| `compiles, but uses sorry (NOT a finished proof)` (4) | Lean itself accepts the file (exit 0) but some declaration uses `sorry`; the output lists the lines |
| `Lean reported errors` (1) | messages as `line:col: error: …`; a failed proof shows its remaining goals |
| `timed out after Ns` (124) | |
| `usage error` (2) | bad name, or (`lean_build`) a ref that is neither a branch on origin nor a known commit |
| `not available …` (3) | the output says which: container not running, project not found or not built yet, repository not registered, git fetch failed, or the build started compiling Mathlib |

Every call also returns the saved file on the calling machine,
`~/lean-work/host-runs/<YYYYMMDD-HHMMSS>-<name>/<same>.lean` (`lean_build` saves
`build.out` in `…-build-<repo>/`). Output of `#eval`, `#check` and `#print axioms` comes
back as plain lines; a `Try this:` line comes from `exact?`, `apply?` or `simp?`.

## run_lean: one file

Each call checks one complete file with `lake env lean` in a fresh process: there is no
REPL state, so the file needs its own imports and definitions.

- `project="scratch"` (default): Mathlib only.
- `project="<repo>"`: inside that repository's `lean/` project, so the file can also
  `import` the project's own modules. It sees them **as of the last `lean_build`**, not
  your unpushed edits; to try a changed definition before pushing, put it in the file
  itself. Before the first build the status is 3, "has not been built yet".

**Imports decide the time.** Measured on the server: `import Mathlib` takes about 17–28 s;
narrow imports (`Mathlib.Tactic.Ring`, `Mathlib.Tactic.FieldSimp`,
`Mathlib.Algebra.Field.Rat`, …) take 5–8 s. Import what the file needs. If a lemma is not
found, `import Mathlib` once to locate it (`#check`, `exact?`), then narrow the import.

## lean_build: a repository at a pushed branch

`lean_build(repo, ref="main", target="", timeout=1800)`:

1. fetches `origin` on the server with the user's credentials, checks out `ref` (a branch on
   GitHub or a commit SHA) **detached and forced**, and reports the commit;
2. runs `lake exe cache get` if `lean/lean-toolchain` or `lean/lake-manifest.json` changed
   since the last build, or the packages are missing (the first build of a project
   unpacks about 7 GB and takes a few minutes);
3. runs `lake build [target]` and returns the warnings and errors (successful modules are
   only counted). Warnings of modules that were already built are replayed, so `sorry`
   is reported on every build until it is gone.

**The guard.** If the build starts compiling a `Mathlib.*` module, the Mathlib cache does
not match the project's pins; compiling Mathlib would take hours, so the build is stopped
and the status is 3. Fix the pins (below) and build again.

So the cycle for a repository is: edit in your own clone, commit, push a `claude/<topic>`
branch, `lean_build(repo, ref="claude/<topic>")`, read the messages, repeat. Use
`run_lean(project=repo)` between builds to probe goals with the project's modules
imported. Push before building: `lean_build` cannot see anything that is not on GitHub.

**Registered repositories.** The tools never clone. The user registers a repository once, on
the server: `git clone git@github.com:billpage/<repo>.git /var/lib/lean/work/repos/<repo>`.
An unknown name gives status 3 with the list of registered ones. That clone belongs to
the tool; nobody edits in it.

## Pins: Lean v4.36.0 with Mathlib v4.36.0

The Mathlib cache only matches when Lean and Mathlib match exactly. A project's pins are
three files, all committed:

- `lean/lean-toolchain`: `leanprover/lean4:v4.36.0`
- `lean/lakefile.toml`: `[[require]] name = "mathlib"`, `scope = "leanprover-community"`,
  `rev = "v4.36.0"`
- `lean/lake-manifest.json`: the exact commits of Mathlib and its dependencies

**Never run `lake update`** in a project, and never edit these files except to move Lean
and Mathlib to a new release together, on purpose, with the user's agreement. A new release
also needs the scratch project and the container's toolchain updated (see
`billpage/lean-docker`).

**Starting a Lean project in a repository.** Copy the scratch project's three files,
which `run_lean` (project `scratch`, whose directory is the working directory) can print:

```lean
#eval do IO.println (← IO.FS.readFile "lean-toolchain")
#eval do IO.println (← IO.FS.readFile "lakefile.toml")
#eval do IO.println (← IO.FS.readFile "lake-manifest.json")
```

Put them in `lean/` and rename: in `lakefile.toml`, `name = "scratch"` and the library
`Scratch` (in `defaultTargets` and `[[lean_lib]]`); in `lake-manifest.json`, the final
`"name": "scratch"`. This route was tested on 2026-11-26: the first `lean_build` ran
`lake exe cache get` and built against Mathlib without compiling it. With elan at hand,
`lake +leanprover/lean4:v4.36.0 new lean math` in the repository's root writes the same
files (and downloads the Mathlib cache there). Commit the manifest: `lean_build` decides
whether to fetch the Mathlib cache from it, so without one the cache step is skipped and
the build would start compiling Mathlib (not tested; the guard should stop it). Then:

- **delete `weak.linter.mathlibStandardSet = true`** from `lakefile.toml`, unless the
  project should follow Mathlib's style: those linters ask every file for a copyright
  header and a module doc-string;
- add `.lake/` to `lean/.gitignore` (the template does);
- name the library after the project (`[[lean_lib]] name = "…"`), never `Mathlib`.

Lean also warns that Mathlib "is designed for use with the module system; consider adding
`module`". That warning is harmless; leave the files as plain modules unless the project
decides otherwise.

## Writing Lean

- Messages use 1-based lines and 0-based columns of the file sent.
- A proof that fails prints the remaining goal: read it, it is usually the fastest
  route to the fix.
- Tactics checked on this installation: `ring`, `field_simp` (needs the `≠ 0` facts as
  hypotheses), `norm_num`, `linarith`, `positivity`, `omega` (ℕ and ℤ linear arithmetic),
  `decide`, `simp`, `grind`, and `exact?` (library search; slow but works offline).
- Replace `exact?`, `apply?` and `simp?` with the term or call they suggest before the
  proof counts as done.
- Long proofs may need `set_option maxHeartbeats 400000 in` before the declaration; say
  so in a comment.

## Recorded results

A theorem that supports a statement in a repository is a **recorded result** only when:

1. It lives in the repository's `lean/` project, not only in a chat.
2. `lean_build` of the commit cited returns status `ok` (0): no errors and no `sorry`
   anywhere in the build. Status 4 is not a proof.
3. `#print axioms` of each cited theorem lists at most `propext`, `Classical.choice` and
   `Quot.sound`. Anything else means the proof rests on something unproved: `sorryAx`,
   an `axiom` declared in the project, or `native_decide` (which adds an axiom such as
   `<name>._native.native_decide.ax_1_1`; use `decide` instead). A file of
   `#print axioms` lines for the cited theorems belongs in the repository, so the check
   can be rerun with `run_lean(project=repo)`.
4. The note or pull request that cites it gives the commit, the Lean and Mathlib versions,
   the date, the `lean_build` log name and the axioms lines.
5. CI does not build Lean unless the repository's workflow installs it. Say so in the
   note.

A statement checked in Lean is only as good as its formalisation: say in words what the
Lean statement says and how it maps to the claim in the paper or note.

## Lean in a research repository

The setup is not tied to one project: any of the user's repositories can have a `lean/`
project (fricas-symbolic was the first; the `billpage/oziewicz` and algebra-of-observers work and
others may follow). One Lean project per repository, in `lean/`, with the same pins;
The user registers the repository on the server when it first needs `lean_build`.

What is worth formalising is what the repository's argument rests on: algebraic
identities, lemmas a derivation uses, properties of an algorithm. Mathlib areas checked
on this installation (`#check` in run `20261126-151648-mathlib-areas`):

| Topic | Mathlib | Import |
|---|---|---|
| Clifford algebra of a quadratic form; `ι Q v * ι Q v = algebraMap R _ (Q v)` | `CliffordAlgebra`, `CliffordAlgebra.ι`, `CliffordAlgebra.ι_sq_scalar` | `Mathlib.LinearAlgebra.CliffordAlgebra.Basic` (grading: `…CliffordAlgebra.Grading`) |
| Exterior algebra; `ι R m * ι R m = 0` | `ExteriorAlgebra`, `ExteriorAlgebra.ι_sq_zero` | `Mathlib.LinearAlgebra.ExteriorAlgebra.Basic` |
| Quadratic forms | `QuadraticForm` | `Mathlib.LinearAlgebra.QuadraticForm.Basic` |
| Matrices, trace | `Matrix`, `Matrix.trace_mul_comm` | `Mathlib.LinearAlgebra.Matrix.Trace` |
| Inner product spaces | `InnerProductSpace`, `inner_self_eq_norm_sq_to_K` | `Mathlib.Analysis.InnerProductSpace.Basic` |
| Derivatives, `exp` | `deriv`, `Real.exp_add` | `Mathlib.Analysis.Calculus.Deriv.Basic`, `Mathlib.Analysis.SpecialFunctions.Exp` |
| Integrals | `MeasureTheory.integral_add` (Bochner integral, `∫ a, f a ∂μ`) | `Mathlib.MeasureTheory.Integral.Bochner.Basic` |
| ℚ, ℝ, ℂ as fields | `ring`, `field_simp`, `norm_num` work in all three | e.g. `Mathlib.Algebra.Field.Rat` |

Module names move between Mathlib releases; a deprecated import still works but warns
and names its replacement (for example `Mathlib.Data.Complex.Basic` →
`Mathlib.Basic.Complex.Basic` at v4.36.0). Follow the hint.

Mathlib's Clifford algebra has the same convention as Sage's (skill `sage`): `v² = Q(v)`,
so the anticommutator is the polar form, `ι a * ι b + ι b * ι a = polar Q a b`
(`CliffordAlgebra.ι_mul_ι_add_swap`), where `polar Q a b = Q(a+b) − Q(a) − Q(b) = 2 g(a,b)`
for the symmetric bilinear form `g` with `Q(v) = g(v,v)`. Check that factor of 2 when
translating a statement written in terms of `g`.

## Verification across systems

A Lean proof says the Lean statement is true; it does not say the statement matches what
another system computes or what a paper claims. When the same object exists elsewhere,
compare them on the same inputs and report any difference:

- an algorithm implemented in a CAS (for example a FriCAS normaliser mirrored in Lean):
  `#eval` the Lean function in `run_lean` and run the same inputs through `run_fricas`
  (skill `fricas`), Maple or Sage;
- an identity checked symbolically elsewhere (SymPy, Maple, Sage): state the Lean
  version with the same conventions, prove it, and say in the note which checks share no
  code;
- a numerical code: `#eval` exact rational cases in Lean against the code's output.

## Care with the server

A Lean file can run `IO` actions (`#eval`), including files and processes, with the rights
of the container's `lean` user, which has the user's own user ID on `/var/lib/lean`. Read freely
for checks, as with the `#eval … readFile` lines above. Do not write, delete or run
anything outside the run's own directory, and never modify the registered clones in
`/var/lib/lean/work/repos` or the scratch project, unless the user asks for that specific
change.
