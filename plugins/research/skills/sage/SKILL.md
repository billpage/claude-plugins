---
name: sage
description: Run SageMath 10.10 computations in its Docker container on the user's server (exact algebra over any ring, exterior and Clifford algebras, polynomial ideals and Gröbner bases, finite fields, number theory, symbolic calculus). In claude.ai chats started from the Claude desktop app use the run_sage tool; in Claude Code sessions use the runner scripts in ~/maple-connector. Use when an identity is best checked with algebraic structures rather than SymPy expressions, for checks in several ranks or over several rings, for an independent check of a project's own code, or when the user mentions Sage or .sage files. Covers the CliffordAlgebra factor of 2 and the record-keeping rules for a recorded run.
---

# Running SageMath

SageMath 10.10 (Python 3.12) runs in its own Docker container on the server, next to the
Maple container, as the user `sage`. The route to it is the one the `maple` skill
describes for Maple: in a chat, a local MCP server that the Claude desktop app starts
reaches the container. Unlike Maple, Sage is free software with no licence tied to the
container, so anyone can rerun a Sage check with their own installation
(`sage script.sage`).

| Where you are | How to run Sage |
|---|---|
| claude.ai chat started from the Claude desktop app on the server or the workstation | the tool `run_sage(code, name, timeout)`, listed as `mcp__remote-devices__sage__run_sage` |
| Claude Code session on the server | `~/maple-connector/run_sage_container.sh script.sage [timeout_seconds]` (runs `docker exec` locally) |
| Claude Code session on another LAN machine (e.g. the workstation) | `~/maple-connector/run_sage_ssh.sh script.sage [timeout_seconds]` (ssh with key login to the server, as set in the runner, which runs `run_sage_container.sh` there) |

The chat tool is a local stdio MCP server, `~/maple-connector/sage_mcp.py`, that the desktop
app starts from `~/.config/Claude/claude_desktop_config.json`, with `SAGE_RUNNER` set to
`run_sage_container.sh` on the server and to `run_sage_ssh.sh` on the workstation. Both runners write
`script.out` beside the script and exit with 0 (ok), 1 (Sage raised an error), 124
(timed out), 2 (usage) or 3 (container not running, or ssh to the server failed).

The calling machine is visible in the run: a call from the workstation runs in the container as
`<HOST>-<time>-<name>.sage.py`, where `<HOST>` is the calling machine's hostname.

**Tool not available?** Search for `run_sage` by name first (it may be deferred). If it is
not there, tell the user; do not fall back to computing by hand, or to SymPy, without saying
so. The likely causes are those listed in the `maple` skill: the chat was not started
from the desktop app on the server or the workstation (chats from the web or the phone never get the
tool); the app is not running, or its configuration changed without a restart; or the
local server failed to start (`~/.config/Claude/logs/main.log`).

**Tool there but runs fail with exit code 3?** Either the `sage` container is not running on
the server (`docker ps` there; restarting it is for the user, with `docker start sage`), or, from
the workstation, ssh to the server failed (the runner uses `-o BatchMode=yes`, so it needs key login and
never prompts). Never start a second container.

**Plain Python, C, CUDA or a run longer than 30 minutes?** The same container serves the
`run_python` and job tools; see the `server-compute` skill. Do not put NumPy or CuPy loops in a
`.sage` script: the preparser turns `0.1` and `2` into Sage objects, which are slow there.

## What a run returns

- **status:** `ok` · `Sage raised an error` · `timed out after Ns` · `container not reachable` (exit code 3)
- the path of the saved script on the calling machine,
  `~/sage-work/host-runs/<YYYYMMDD-HHMMSS>-<name>.sage`, with its `.out` beside it. A run
  from the workstation also leaves a copy on the server, `~/sage-work/host-runs/<HOST>-<time>-<name>.sage`
- everything the script printed. Only `print()` output comes back: a bare expression on a
  line is not echoed, as it would be at the Sage prompt.

Errors:
- An error **stops the run** and returns a Python traceback. (Maple, by contrast, carries
  on after an error.) Output printed before the error is kept.
- The traceback names the preparsed copy that actually ran, `<MACHINE>-<time>-<name>.sage.py`
  in the container, and its line numbers count the lines the preparser adds at the top.
  Find the failing line by its text, not its number.
- Deprecation warnings (for example from `version()`) arrive in the output; they are not
  errors. Use `from sage.version import version` for the version string.

## Workflow

1. Write a complete, self-contained script; each run is a fresh Sage process. Give it a
   short descriptive `name`, so the saved copy is easy to find.
2. Pass a `timeout` that fits (seconds, at most 1800). Probe the cost of a large check on
   small cases first and print the time per stage (`time.time()`).
3. Read the actual output, and report results from it, never from what the script was
   expected to print.
4. To reuse a result in a later run, `save(obj, "name")` and `load("name")`. Relative paths
   resolve in the container's working directory, `/home/sage/work/runs`, which persists
   between runs; it is not the directory holding the saved copies on the calling machine.

## Writing scripts

- The preparser applies: `^` is power, `2/3` is a rational, `R.<x, y> = QQ[]` works. For
  bitwise exclusive or write `^^`; `<<`, `>>`, `&`, `|` keep their Python meaning.
- Global names that Sage predefines and that are easy to shadow: `e` (Euler's number), `I`
  (the imaginary unit), `N` (numerical approximation), `x` (a symbolic variable),
  `gamma`, `beta`, `pi`. Shadowing is legal but surprising later in the script; use
  other names where the meaning matters.
- Prefer exact rings (`ZZ`, `QQ`, `GF(p)`, `PolynomialRing(base, names)`) over the
  symbolic ring `SR`; equality in a polynomial ring is decided, in `SR` it is not.
- For an identity that should hold "for all" coefficients, make them independent
  generators of a polynomial ring, and check linear (bilinear) identities on every basis
  element (every pair). That is exact, and it is much faster than generic elements.
- Ideal membership: `R.ideal(f).reduce(c) == 0` (Gröbner reduction; for one generator
  with a monic leading term this works over `ZZ` too).

## Conventions of Sage's algebras

These were established in the cross-checks of `billpage/oziewicz`
(`supplement/cartan_calculus_in_sympy.md` §§13.5–13.6).

- **`CliffordAlgebra(Q)` sets `v^2 = Q(v)`, so its anticommutator is `Q.matrix()`, which is
  twice `Q.Gram_matrix()`.** For `x0^2 + 3 x0 x1 + 5 x1^2`, `f0*f1 + f1*f0 = 3` while the
  Gram matrix has `3/2`. To build the Clifford algebra of a symmetric bilinear form `g`
  (anticommutator `2 g`), give `QuadraticForm(R, n, coeffs)` the upper-triangular
  coefficients `g[i,i]` on the diagonal and `2*g[i,j]` off it; then
  `Q.Gram_matrix() == g`. Check this in the script (`chk`, below) rather than assume it.
- Clifford algebras take quadratic forms only. A bilinear form with an antisymmetric part
  has to be built by hand, for example as `gamma_i = e_i ^ . + phi_ij i_{e_j}` on the
  exterior algebra.
- `ExteriorAlgebra(R, 'e', n)`: the names come before the rank
  (`ExteriorAlgebra(R, n, names='e')` raises an error).
- `x.interior_product(a)` contracts the **first** slot, with sign `(-1)^position`, and on
  products composes as `i_{a^b} = i_b i_a` (Oziewicz 1986, eq. (12)). The argument is an
  element of the exterior algebra itself: Sage identifies `V` with its dual through the
  basis.
- Basis keys of both algebras are `FrozenBitset`s; `tuple(key)` gives the sorted indices.
  `Lam.basis().keys()` is ordered by grade, then lexicographically. Elements expose
  `monomial_coefficients()`.

## Record-keeping

A Sage check that supports a statement in a repository is a **recorded run**:

1. The script lives in the repository (`src/<name>.sage`), not only in the chat.
2. Every check runs inside `try`/`except`, so an error counts as a failure instead of
   silently skipping the rest; the script ends by printing `CHECKS n` and
   `FAILURES [...]`. A run is judged by those two lines.
3. Include variants that **must fail** (wrong sign, wrong factor, wrong order), so that a
   check that cannot fail is noticed.
4. The note that cites the run gives the Sage version, the date, the saved run name and
   the `CHECKS`/`FAILURES` lines.
5. When Sage output is compared with a project's own Python code, print it as parseable
   lines (`LABEL|key|python-literal`) and let a Python comparison script carry the recorded
   output, so it runs without Sage; make that script change one value and confirm the
   difference is reported.
6. CI cannot run Sage. Say so in the script header and the note.

A minimal harness:

```python
NCHECKS, FAILS = 0, []

def chk(lbl, f, want=True):
    global NCHECKS
    NCHECKS += 1
    try:
        ok = bool(f()) == want
    except Exception as ex:
        FAILS.append(lbl + " (error: %s)" % ex)
        return
    if not ok:
        FAILS.append(lbl)

# chk("label", lambda: <boolean expression>)          must hold
# chk("label", lambda: <boolean expression>, False)   must fail
print("CHECKS %d" % NCHECKS)
print("FAILURES %s" % FAILS)
```

## Verification

- An identity in a polynomial ring with independent generators: `==` decides it. Over
  `SR`, also check numerically at several random rational points.
- Where a result matters, add a route that does not share Sage's code: the same object
  from the project's Python code, from Maple (skill `maple`), or a hand derivation. Say
  which route is independent.

## Care with the server

A Sage run can execute shell commands and write files with the rights of the container's
`sage` user. Keep files inside `/home/sage/work/runs`. Do not modify, delete or create
files elsewhere, or run shell commands beyond reading, unless the user asks for that specific
change.
