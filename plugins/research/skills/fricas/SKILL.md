---
name: fricas
description: Run FriCAS 1.4.0 (on SBCL 2.6.10) in its Docker container on the user's server: computer algebra with a strongly typed library (symbolic integration with the Risch algorithm, exact algebra over towers of domains, polynomials and Gröbner bases, series, linear algebra, number theory), compiling and testing Spad and Aldor code, and native Lisp. In claude.ai chats started from the Claude desktop app use the run_fricas tool; in Claude Code sessions use the runner scripts in ~/maple-connector. Use when the user mentions FriCAS, Axiom, Spad, Aldor or .input/.spad/.as files, when a computation needs FriCAS's types or integrator, for an independent check of a Maple or Sage result, or for FriCAS development (release or dev build). Covers error and output semantics, Spad and Aldor compilation, the release/dev variants and record-keeping with FriCAS's own unit-test package.
---

# Running FriCAS

FriCAS 1.4.0, built from the fricas/fricas git repository with GMP on SBCL 2.6.10 (built
from source, 8 GiB heap) and with the Aldor compiler and interface, runs in its own Docker container `fricas` on the server, next to the
Maple and Sage containers, as the user `fricas`. The route to it is the one the `maple`
and `sage` skills describe: in a chat, a local MCP server that the Claude desktop app
starts reaches the container. FriCAS is free software (BSD), so anyone can rerun a check
with their own installation (`fricas -nosman < file.input`).

| Where you are | How to run FriCAS |
|---|---|
| claude.ai chat started from the Claude desktop app on the server or the workstation | the tool `run_fricas(code, name, timeout, variant, output, spad, aldor, aldor_uses_spad)`, listed as `mcp__remote-devices__fricas__run_fricas` |
| Claude Code session on the server | `~/maple-connector/run_fricas_container.sh DIR/STEM.input [timeout_seconds]` (runs `docker exec` locally) |
| Claude Code session on another LAN machine (e.g. the workstation) | `~/maple-connector/run_fricas_ssh.sh DIR/STEM.input [timeout_seconds]` (ssh with key login to the server, as set in the runner, which runs `run_fricas_container.sh` there) |

The runners take `FRICAS_VARIANT` (`release`, `dev` or a build name), `FRICAS_OUTPUT`
(`1d` or `2d`) and `FRICAS_ALDOR_USES_SPAD` (`0` or `1`, see *Aldor code*) from the
environment, and send `DIR/STEM.as` (Aldor) and
`DIR/STEM.spad` along if they exist. They
write `STEM.out` (cleaned output) and `STEM.log` (raw output) beside the script and exit
with 0 (ok), 1 (FriCAS reported an error), 124 (timed out), 2 (usage) or 3 (container not
running, variant not built, or ssh to the server failed). The chat tool is a local stdio MCP
server, `~/maple-connector/fricas_mcp.py`, that the desktop app starts from
`~/.config/Claude/claude_desktop_config.json`, with `FRICAS_RUNNER` set to
`run_fricas_container.sh` on the server and to `run_fricas_ssh.sh` on the workstation.

The setup (Dockerfile, Makefile, runners, installer) is in the repository
`billpage/fricas-docker`; its test record is in the Compute project,
`claude/strix-fricas-container-plan.md`.

**Tool not available?** Search for `run_fricas` by name first (it may be deferred). If it
is not there, tell the user; do not fall back to computing by hand, or to SymPy, without
saying so. The likely causes are those in the `maple` skill: the chat was not started from
the desktop app on the server or the workstation (web and phone chats never get the tool); the app is not
running, or its configuration changed without a restart (`killall -9 claude-desktop`,
then reopen); or the local server failed to start (`~/.config/Claude/logs/main.log`).

**Status "container not reachable, or the requested variant is not built" (exit 3)?** The
output says which: "variant 'dev' is not built" means there is no dev build of that name
yet (see *Release and dev builds*); otherwise the `fricas` container is not running on
the server (`docker ps` there; restarting it is for the user, `docker start fricas` or `make run`
in `~/fricas-docker`), or, from the workstation, ssh to the server failed. Never start a second container.

## What a run returns

- **status:** `ok` · `FriCAS reported an error (run stopped there)` · `timed out after Ns` ·
  exit code 3 as above
- `variant` and `output` used, and the saved script on the calling machine,
  `~/fricas-work/host-runs/<YYYYMMDD-HHMMSS>-<name>/<same>.input` (with `.as`, `.spad`,
  `.out`, `.log` beside it). In the container the run happens in
  `/home/fricas/work/runs/<stem>/` (= `~/fricas-work/runs/` on the server); a call from the workstation
  uses `<HOST>-<stem>`, where `<HOST>` is its hostname.
- the output. The script is run with `)read`, so **every input line is echoed** before its
  result; the banner and prompts are removed. Each result is followed by its type, as
  `   Type: Integer`.

**Output format.** By default (`output="1d"`) results are printed on one line by FriCAS's
`Format1D`: `3*5*17*257*641*65537*6700417`, `sqrt(%pi)`, `2*x*%e^(x^2)*sin(x)+cos(x)*%e^(x^2)`,
`[[1, 2], [3, 4]]` for a matrix, `nthRoot(x, 3)` for x^(1/3). This form is unambiguous and
can be pasted back as input. `output="2d"` gives FriCAS's classic 2-D display with
equation numbers, which is what the user sees at a terminal.

**Errors stop the run.** The runner sets `)set breakmode quit`, so the first error of any
kind ends the run with status "FriCAS reported an error": an unknown or inapplicable
operation ("Cannot find a definition or applicable library operation…"), a library error
(">> Error detected within library code"), a parse error, a Lisp error
(">> System error"), a Spad or Aldor compile error, a missing file, or control-stack exhaustion
from runaway recursion. The message at the end of the output is the error to fix; lines
after it were not run. (Maple carries on after an error; Sage stops, like FriCAS here.)

## Workflow

1. Write a complete script; each call is a fresh FriCAS process with nothing defined.
   Give it a short descriptive `name`. Do not end it with `)quit`.
2. Pass a `timeout` that fits (seconds, at most 1800). FriCAS can run a long time on a
   hard integral or a large Gröbner basis; probe with smaller cases first.
3. Read the actual output and report results from it, never from what the script was
   expected to print. Check the `Type:` too: a result of an unexpected type often means
   the interpreter chose a different operation than intended.

## Writing scripts

- One command per line. A long command continues onto the next line with `_` at the end
  of the line. In an `.input` file, an indented block after `==` or `repeat` continues the
  line above (pile syntax).
- `x := expr` assigns; `f(x) == expr` defines a function (compiled on first use, with
  "Compiling function f with type …" in the output); `f(n : Integer) : Integer == …`
  declares its types.
- Constants: `%pi`, `%e`, `%i`, `%plusInfinity`, `%minusInfinity`. Numerical value:
  `numeric(expr)` or `expr :: Float`; precision `digits(40)`.
- Types: `expr :: T` converts, `f(x)$D` picks the operation from domain `D`, `expr @ T`
  selects by result type. `)show D` lists a domain's operations, `)display op f` the
  signatures of `f`, `)what op name` searches.
- **`=` builds an Equation, not a Boolean.** `a = b` is an `Equation`; for a truth value
  write `(a = b)@Boolean` or use `zero?(a - b)`. This matters inside `if` and in tests.
- Calculus: `D(f, x)`, `integrate(f, x)`, `integrate(f, x = a..b)`, `limit(f, x = a)`,
  `series(f, x = 0)`, `solve(eq, x)`, `factor`, `simplify`, `normalize`.
- Exact rings are typed: `Polynomial Integer`, `Fraction Polynomial Integer`,
  `PrimeField 19`, `Matrix Fraction Integer`, `SquareMatrix(4, F)`. Results in
  `Expression Integer` are canonical rational functions of kernels, not unevaluated
  trees.
- Native Lisp (SBCL) through `)lisp form`; the result prints as `Value = …`.

## Spad code

Pass Spad source as `spad`: it is saved as `<stem>.spad` beside the script and compiled
with `)compile` before the script runs, in the run's own directory (the NRLIBs stay
there). A minimal package:

```
)abbrev package GOODPK GoodPk
GoodPk() : with
    sq : Integer -> Integer
  == add
    sq(n) == n*n
```

then call it as `sq(12)$GoodPk`. Notes:
- The abbreviation is at most 7 upper-case letters and must not clash with an existing
  constructor (`)abbrev query ABBR` checks).
- Compilation prints a lot: the Spad compiler's progress, "Not documented!!!!" for
  missing `++` comments, and SBCL's compile log with STYLE-WARNINGs. That is normal. A
  real compile error ("comp fails at level …", "Apparent user error") stops the run.
- `)compile` and `)lib` reset the `Format1D` output setting in FriCAS 1.4.0 (results
  would then print nothing). The runner re-applies it after every system-command line,
  so this needs no action; it is mentioned so that a bare FriCAS session elsewhere is
  not misread.
- New code in a new file needs no dev build. Changing existing library, interpreter,
  Boot or Lisp code does: see "Release and dev builds".

## Aldor code

Pass Aldor source as `aldor`: it is saved as `<stem>.as` and compiled with `)compile`
before `spad` and the script. The first line must be `#include "fricas"`, which gives
access to the FriCAS library. A package, a domain and a top-level function:

```
#include "fricas"

SqPk: with { sq: Integer -> Integer } == add {
    import from Integer;
    sq(n: Integer): Integer == n*n;
}

Box(R: Ring): SetCategory with { mkbox: R -> %; unbox: % -> R } == add {
    Rep == R;
    import from Rep;
    mkbox(r: R): % == per r;
    unbox(b: %): R == rep b;
    (a: %) = (b: %): Boolean == rep(a) = rep(b);
    coerce(b: %): OutputForm == rep(b)::OutputForm;
}

next(n: Integer): Integer == { import from Integer; n + 1 }
```

```
sq(sq(3)$SqPk)$SqPk           -- 81; in the release plain sq(3) is not found, see below
b : Box Integer := mkbox 7
unbox b                       -- 7
next 3                        -- 4
```

Notes (Aldor `7814859a`). The numbered problems are in `billpage/fricas-symbolic`,
`docs/upstream/README.md`, section *Aldor*. Problems 4, 8, 9, 10 and 12 are fixed upstream
(fricas/fricas #255–#259, December 2026) and in the dev build of `dev` from 2026-12-21
(`43d0d8e`) on; the 1.4.0 release still has all of them.
- **In the release, name the package for every operation from an Aldor package:
  `sq(3)$SqPk`,** inner calls too (problem 8). The interpreter finds such an operation
  neither by name nor with `)what op`, although the compile says the package is
  "explicitly exposed" (a Spad package is found). Operations of an Aldor domain are found
  when the domain is already known from an argument or a declared type; otherwise write
  `mkbox(7)$Box(Integer)`. Top-level functions need no qualification. On the dev build
  `sq(sq 3)`, `mkbox 7` (into a declared `Box Integer`) and `)what op sq` work. Either way,
  if the library has an operation of the same name, an unqualified call silently uses
  that one, so check the `Type:`.
- In the release, `)show` stops the run with "key not in table" for an Aldor package and
  for an instantiated Aldor domain (`)show Box Integer`); on the dev build it lists their
  operations. For an Aldor category it lists no operations on either.
- `import from T` makes the operations of `T` visible. The types in a function's own
  signature are imported automatically; `Rep`, and types used only in the body (say
  `List Integer`), are not ("There are no suitable meanings for the operator …"). Every
  function needs its return type.
- Constructor names need no `)abbrev`. FriCAS derives one from the name (for a long name,
  its first seven letters), and two constructors of one file can get the same one
  (`FirstLongDomainName`, `FirstLongDomainType`); a comment line `+++ Abbrev: NAME`
  before a constructor sets it.
- A failed Aldor compile stops a run like any error. That is the runner's doing: in a
  bare FriCAS session the message is printed and the script carries on.

**FriCAS types seen from Aldor.** Checked on the server (run
`20261218-123024-skill-aldor-types`):

```
#include "fricas"

Safe: with {
    safeInv: Fraction Integer -> Fraction Integer;
    swap: Record(a: Integer, b: Integer) -> Record(a: Integer, b: Integer);
    third: List Integer -> Integer;
} == add {
    Q ==> Fraction Integer;
    R ==> Record(a: Integer, b: Integer);
    import from Integer, Q, R, List Integer;
    import from Union(value1: Q, failed: Enumeration(failed));
    safeInv(x: Q): Q == {
        u := recip x;
        u case failed => 0;
        u.value1
    }
    swap(p: R): R == [p.b, p.a];
    third(l: List Integer): Integer == l(3@Integer);
}

Cell(R: Ring): SetCategory with {
    mk: R -> %;
    get: % -> R;
    if R has Field then half: % -> %;
} == add {
    Rep == R;
    import from R;              -- not "import from Rep": see below
    mk(r: R): % == per r;
    get(c: %): R == rep c;
    (a: %) = (b: %): Boolean == rep a = rep b;
    coerce(c: %): OutputForm == (rep c)::OutputForm;
    if R has Field then half(c: %): % == per(rep c / (1 + 1));
}
```

`safeInv(2/3)$Safe` gives `3/2`, `safeInv(0)$Safe` gives `0`,
`swap([1, 2]::Record(a : Integer, b : Integer))$Safe` gives `[a=2, b=1]`,
`third([10, 20, 30])$Safe` gives `30`, and `half` of a `Cell Fraction Integer` holding
3 gives `3/2`.
- **Unions have tags in Aldor.** FriCAS's untagged `Union(A, B)` is
  `Union(value1: A, value2: B)` there, and `Union(X, "failed")` (the result of `recip`,
  `exquo`, `retractIfCan`, `particularSolution`, …) is
  `Union(value1: X, failed: Enumeration(failed))`. Import the union type, and every
  `Record` type, before using `case`, a field (`u.value1`, `p.b`) or `[…]`.
- FriCAS's `elt` and `setelt!` are `apply` and `set!` in Aldor: `l(i)`, `v(i) := x`.
- With `Integer` and `NonNegativeInteger` both imported, a literal is ambiguous
  (`3*n`, "There are 2 meanings"): write `(3@Integer)*n`. Aldor has no coercion from
  `NonNegativeInteger` to `Integer`.
- A field taken straight after a package call parses wrongly (`f(x)$P.field`); bind the
  result to a local first.
- **`Rep == R` with `import from Rep` hides `R`'s conditional exports:** in the example,
  `/` is then unknown inside `if R has Field` ("There are no suitable meanings for the
  operator `/'", run `20261218-123031-skill-aldor-rep-trap`). Write `import from R`.
- `char " "` needs `Character` imported; `space()$Character` needs nothing.

**Aldor domains in FriCAS's algorithms.** An Aldor domain that satisfies a FriCAS
category is a full citizen: polynomials, matrices, `gcd`, `determinant`, `inverse`,
`solve` and `has` work over it (a `ZMod 7` declared a `Field`, Gaussian integers, a
wrapper ring). Two traps:
- A ring must define `(n: Integer) * (x: %): %` itself. FriCAS's default for it applies
  only to groups that are not rings, but Aldor sees it without that condition, so the
  domain compiles and the first polynomial over it stops with "Function:
  ?*? : (Integer, %) -> % is missing from domain".
- An Aldor `error` reaches FriCAS as an ordinary error and stops the run.

**Aldor categories** need the dev build: in 1.4.0 loading a file that defines one stops
with "The function BOOT::ASHARPMKAUTOLOADFUNCTOR is undefined" (problem 9). On the dev
build `f 3` gives 9 for `SquareMap: MapCategory` and `SquareMap has MapCategory` is
`true`. Spad code cannot use an Aldor category, on the dev build either: compiling
`UseCat(M : MapCategory)` stops with "… is not of type LIST". Spad can use Aldor domains.

**Do not:**
- **Index a FriCAS `Matrix` from Aldor in the release** (problem 10): `m(i, j)`, `qelt`
  and `m(i, j) := v` stop with "… is not of type VECTOR". `row`, `column`,
  `determinant`, `rank` and the rest work. Worse, a package with a `Matrix` parameter
  that Aldor instantiates first (`LinearSystemMatrixPackage`) is shared with the
  interpreter and then fails there too, for the rest of the session. In the release keep
  matrix algorithms on the Spad side, or call them from the interpreter before any Aldor
  code; on the dev build indexing works.
- **`extend` a FriCAS domain** in your own file (problem 11): FriCAS then loads the file
  as that domain (`Integer will be automatically loaded … from` your file) and the next
  use recurses until the stack runs out. Put new operations in a package.

**Order, and Spad code used from Aldor.** By default `aldor` is compiled before `spad`:
Spad code can use the Aldor constructors, and Aldor code sees only the library built
into FriCAS ("No meaning for identifier" for a Spad name). With `aldor_uses_spad=True`
the order is reversed: `spad` is compiled first, the runner describes the constructors
named in its `)abbrev` lines to Aldor (with FriCAS's own `makeAxExportForm`, the
function that builds the interface) as `spadlib.ao`, and then compiles `aldor`, which
must say so:

```
#include "fricas"
#library SpadLib "spadlib.ao"
import from SpadLib;

UseSpad: with { six: Integer -> Integer } == add {
    import from Integer, MySp;
    six(n: Integer): Integer == 2 * triple n;     -- triple from the Spad package MySp
}
```

Spad packages, domains with parameters and categories all work this way (an Aldor
package can take a parameter of a Spad category). Then the Spad code cannot use the
Aldor code. "Spad-to-Aldor bridge failed" means `aldor` rejected the description; a
missing `#library` or `import` shows as "There are no suitable meanings" for the Spad
operations. This parameter needs fricas-docker after PR `claude/aldor-spad-bridge`; if
`run_fricas` does not list it, the server copy is older (say so, do not work around it).

**Several Aldor files.** `)compile other.as` also leaves `other.ao` in the run's
directory, and a file compiled after it can use it with `#library Other "other.ao"` and
`import from Other;` (run `20261218-123114-skill-aldor-two-files`). A run sends only one
`.as`; the script can write more with `)lisp (with-open-file …)` and `)compile` them in
order. Do not compile them with `)system aldor …` instead: a failed `)system` command
does not stop the run, and the plain `aldor` line lacks `-I $FRICAS/algebra`, so
`#include "fricas"` fails there. `)lib name` loads `name.asy`; with only `name.ao`
present it stops in the release with "The function BOOT::OBEY is undefined" (problem 12),
while the dev build compiles the `.ao` first and loads it.

**Builds and versions.**
- A dev build has Aldor only if it was made with `--aldor`; otherwise the compile fails
  with "Could not open file `fricas'". An existing build must be remade with `--clean`:
  `fricas-dev-build <name> --aldor --clean` (a full rebuild, only on request).
- The compiler also works alone, with its own library, where `Integer` is Aldor's and not
  FriCAS's: `aldor -grun -laldor file.as` in the container. Such a file starts with
  `#include "aldor"`, and with `#include "aldorio"` for output.
- The Aldor and FriCAS versions are pinned and tested together in
  `billpage/fricas-docker` (`ALDOR_REF`, `FRICAS_REF`). After changing either, rebuild the
  image and run its `make check`.

## Spad add-on libraries from a git branch

For Spad code that lives in a repository and is still changing (for example
`src/algebra/sexpr.spad` on `billpage/fricas-dev`), keep it out of the FriCAS build and
treat it as an add-on library, compiled against the release. No rebuild of FriCAS is
needed for any change to it. One cycle is two runs:

1. **Compile run.** Fetch the file from GitHub at a **commit hash** (not a branch name,
   so the record says exactly what was compiled) into the run's own directory, then
   `)compile` it. The container has `curl` and can reach `raw.githubusercontent.com`:

   ```
   )system curl -sSfo lib.spad https://raw.githubusercontent.com/OWNER/REPO/COMMIT/PATH.spad && sha256sum lib.spad
   )compile lib.spad
   ```

   The NRLIBs stay in `~/fricas-work/runs/<host>-<stem>/` on the server
   (`/home/fricas/work/runs/<host>-<stem>/` in the container; `<host>` is the calling
   machine's hostname). Note that directory. Use a separate run for testing, because the output a
   run returns is cut at about 100 KB and a large compile fills it. The status line at
   the top still says whether the compile succeeded.
2. **Test run.** Load the compiled libraries and read a test file fetched the same way:

   ```
   )lib )dir /home/fricas/work/runs/<host>-<stem>
   )lib )dir /home/fricas/work/runs/<host>-<stem>
   )system curl -sSfo tests.input https://raw.githubusercontent.com/OWNER/REPO/COMMIT/PATH.input && sha256sum tests.input
   )read tests.input
   ```

   **Load twice.** In FriCAS 1.4.0, `)lib` computes each constructor's COSIG (which
   arguments are types) when it registers the NRLIB, and `)lib )dir` registers them in
   reverse alphabetical order. A domain or package whose argument is typed by a category
   from the same library that is registered later gets a wrong COSIG. Its types then
   print to InputForm as `(error "Bad value")`, and declaring a variable of such a type
   fails ("The index 3 is too large…"). The second `)lib` recomputes the COSIGs with
   every category known. A session that `)compile`d the file itself is not affected, and
   neither is a full FriCAS build. Since fricas/fricas #257 (in the dev build from
   2026-12-21) the compiler stores the COSIG in `index.KAF`, so a library compiled *and*
   loaded by the dev build needs one `)lib`; a library compiled by 1.4.0 still needs two.

Then record the commit, both run names and the `statistics()` summary in the pull
request or note. Add the file to the build (`src/algebra/Makefile.in`,
`src/algebra/exposed.lsp`) only once its design settles.

A fetch from GitHub works for public repositories. A private repository's files are not
reachable this way; read the user's dev clone instead (it is mounted in the container at
`/home/fricas/dev`, so `git -C /home/fricas/dev/src/fricas show REV:PATH > lib.spad`
works for anything already fetched there), and do not modify that clone.

## Release and dev builds

`variant="release"` (default) is FriCAS 1.4.0 as installed in the image. The user's
development clone is `~/fricas-dev/src/fricas` on the server (origin
`git@github.com:billpage/fricas-dev.git`, upstream fricas/fricas); builds of it are made
inside the container and installed under `~/fricas-dev/install/<name>`:

```bash
docker exec fricas fricas-dev-build <name> --activate   # first run configures; later runs are incremental
                                                        # add --aldor for Aldor support (slower)
docker exec fricas fricas-variant                       # show the default and the builds
```

`fricas-dev-build` builds the checkout in `~/fricas-dev/src/fricas`, not GitHub's
branch: after a pull request is merged on GitHub, run `git -C ~/fricas-dev/src/fricas pull
--ff-only` on the server first. After a merge of upstream `master` or any change to the
algebra, rebuild with `--clean`; an incremental build compiles against the old databases.

`variant="dev"` runs the build that `install/current` points to (set by `--activate`);
`variant="<name>"` runs a specific build. A variant that has not been built returns exit
3 with "variant '…' is not built". To see which FriCAS ran, use `)lisp |$build_version|`:
`"FriCAS 1.4.0"` for the release, `"FriCAS <date>git"` for a build of the git trunk (the
date of upstream's last `configure.ac` change, e.g. `FriCAS 2025.12.23git` for the first
build, `master`, of 2026-11-24). Build logs are in `~/fricas-dev/build/<name>/build.log`. Git work happens on the host or in a
chat's own clone, never in the container: one `claude/<topic>` branch per change, pushed
to `fricas-dev`. `fricas-dev-build` builds whichever branch is checked out in
`~/fricas-dev/src/fricas`.

Branches of `fricas-dev`: `master` is an untouched mirror of fricas/fricas; `dev` is the user's
experimental FriCAS (revived old work and new development from other projects). Claude
opens pull requests from `claude/<topic>` into `dev`, and the user reviews and merges them.
The user's own development build is that branch built with `fricas-dev-build devel
--activate`, so `variant="dev"` runs it. Do not name a build `dev`, because `dev` is the
variant alias for `install/current`. A contribution to fricas/fricas starts from a fresh
branch off upstream `master`, not from `dev`, and the user opens that pull request. Run
`fricas-dev-build` only when the user asks for a build or the task needs one; a full build
takes minutes and replaces `install/<name>`.

## Record-keeping

A FriCAS check that supports a statement in a repository is a **recorded run**:

1. The script lives in the repository (`src/<name>.input`, Spad in `src/<name>.spad`,
   Aldor in `src/<name>.as`),
   not only in the chat.
2. It uses FriCAS's own unit-test package (`unittest.spad`, used by FriCAS's test suite):

   ```
   )expose UnittestCount UnittestAux Unittest
   testsuite "name"
   testcase "first group"
   testEquals("D(sin(x)^2, x)", "2*sin(x)*cos(x)")
   testTrue("zero?(factor(2^64-1) - (2^64-1))")
   xftestEquals("1+1", "3")              -- must fail: counted as an expected failure
   testLibraryError("1/0")               -- must raise a library error
   statistics()
   ```

   The arguments are **strings** (unevaluated code). `testsuite` and `testcase` clear all
   user variables **and macros**, so each test case must define what it uses and must name
   types in full: after `SP ==> SymbolicPair Integer` and a `testcase`, `x : SP` fails with
   "SP is not a valid type", and with `)set break resume` the tests then run silently in
   whatever type the interpreter picks. A failing test does not stop the run;
   the run is judged by the `statistics()` summary: `unexpected failures: 0` and
   `unexpected passes: 0`.
3. Include variants that **must fail** (`xftestEquals`), so a check that cannot fail is
   noticed.
4. The note that cites the run gives the FriCAS version and variant, the date, the saved
   run name and the summary lines.
5. CI cannot run FriCAS unless the repository's CI installs it. Say so in the script
   header and the note.

## Verification

- Check a symbolic result numerically (`numeric(eval(expr, x = 0.37))` against a direct
  numerical evaluation) and, for an identity, simplify the difference
  (`normalize(lhs - rhs)`, `zero?(…)`).
- Where a result matters, add a route that does not share FriCAS's code: Maple (skill
  `maple`), Sage (skill `sage`), or a hand derivation. Say which route is independent.
  FriCAS's Risch integrator often decides elementary integrability where the others
  return an unevaluated integral; when they disagree, check by differentiating.

## Care with the server

A FriCAS run can execute shell commands (`)system`) and Lisp with the rights of the
container's `fricas` user, which has the user's own user ID on the mounted folders
`~/fricas-work` and `~/fricas-dev`. Keep files inside the run's directory. Do not modify,
delete or create files elsewhere, touch `~/fricas-dev/src` (the user's git clone), or run
shell commands beyond reading, unless the user asks for that specific change.
