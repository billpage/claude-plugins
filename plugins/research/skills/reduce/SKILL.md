---
name: reduce
description: Install and run the REDUCE computer algebra system (official 2026-03-08 snapshot, revision 7335) in whatever Linux workspace the chat or Claude Code session has, with the bundled runner scripts/run_reduce.py; there is no server container or chat tool for it. Good for large polynomial and rational-function algebra, noncommuting operators with rewrite rules, Dirac gamma-matrix traces, exterior calculus and differential geometry (EXCALC, EDS), tensors, integrals, ODEs and Gröbner bases. Use when the user mentions REDUCE, RLISP, EXCALC or .red files, when a calculation suits REDUCE's physics packages, or for an independent check of a Maple, Sage or FriCAS result, including in web and phone chats where the server tools are missing. Covers how errors hide (REDUCE exits with 0 after any error), language traps and record-keeping.
---

# Running REDUCE

REDUCE is free software (modified BSD licence) and small, so unlike Maple, Sage and FriCAS
it needs no container on the server: the runner downloads the official build and unpacks it
in the current workspace in a few seconds, without root. It therefore works in any
chat with a code workspace, in Claude Code, and on other Linux machines that can reach
SourceForge. A chat's workspace is temporary, so expect to install again in a new chat.

```bash
python3 <skill dir>/scripts/run_reduce.py script.red [--timeout 300] [--variant psl|csl] [--heap 2000]
python3 <skill dir>/scripts/run_reduce.py --selftest      # known answers, error cases, six packages' own tests
```

`<skill dir>` is this skill's base directory. The first run installs; nothing else is needed.
The build goes under `$REDUCE_HOME` (default `~/.cache/reduce`), about 150 MB, after a SHA-256
check. It includes the manual: `~/.cache/reduce/2026-03-08/manual.pdf` (read it with
`pdftotext -layout`; chapter 20 describes the packages, chapter 22 the gamma-matrix
operators) and, in `xmpl/`, test files with reference output, which are good examples of
each package's syntax.

If the download fails (status 3), tell the user. Do not go around a blocked network, and do
not fall back to computing by hand, or to SymPy, without saying so.

## What a run returns

The output is a `status:` line, then every input line echoed with its result. Copies are
written beside the script: `STEM.out` (the same, cleaned) and `STEM.log` (raw).

| Exit | Status | Meaning |
|---|---|---|
| 0 | `ok` | finished, no error |
| 1 | `REDUCE reported an error` | nothing after the first error was evaluated; later lines are only echoed |
| 1 | `the script ends inside an unfinished statement` | a missing terminator, `end` or `>>` swallowed the rest of the script |
| 2 | (usage message) | no such script |
| 3 | `REDUCE not available` | download or start failed |
| 4 | `undeclared names became operators` | finished, but see below; not a result until explained |
| 124 | `timed out after Ns` | output up to that point is kept |

**Use the runner, not `redpsl < file`.** REDUCE by itself exits with 0 in every one of these
cases, and goes on after an error when its input is piped in.

**Exit 4 is the one to watch.** A function REDUCE does not know is not an error: it becomes
an operator and the call comes back unevaluated. `groebner({x,y})` without
`load_package groebner` prints `{groebner(x),groebner(y)}`, which looks like an answer. Load the
package, fix the spelling or, for a function that really is abstract, declare it with
`operator f;`. Do not use `off msg`: it silences the message the runner looks for.

`--variant csl` runs the other Lisp build (it needs `libXft.so.2`, Ubuntu package `libxft2`).
Both builds run the same algebra code, so agreement between them is not an independent
check. If the heap runs out ("the Heap cannot be extended"), raise `--heap` (MB, default
2000) within the machine's memory.

## Writing scripts

- Each statement ends with `;` (print the result) or `$` (do not print it). `:=` assigns;
  comments start with `%`.
- Put `off nat;` first. Results then come on one line, can be pasted back as input, and end
  in `$`. The default is a 2-D display.
- **Names are not case-sensitive:** `P` and `p` are the same variable.
- Reserved names: `e`, `i` (imaginary unit), `pi`, `infinity`, `nil`; assigning to one is an error.
  So is `expr` as a parameter name ("expr invalid in procedure statement"). `t` is free to use. Loop variables may be called `i`; inside the loop it is then the counter.
- **Functions:** `procedure f x; x^2;`, or a rule, `operator f; for all x let f(x) = x^2;`.
  Writing `f(x) := x^2` defines only the value at the symbol `x`: `f(3)` stays `f(3)`.
- **Rules:** `let sin(~x)^2 => 1 - cos(x)^2;` applies to everything that follows.
  `f where {rule, rule}` applies them to that one expression.
- **Equality** in an `if` compares canonical forms. That decides identities between polynomials
  and rational functions, but not trigonometric ones: `sin(x)^2 + cos(x)^2 = 1` tests false.
  Use `trigsimp(expr)` or a rule first.
- Calculus: `df(f,x)`, `df(f,x,2)`, `int(f,x)`, `limit(f,x,0)`, `taylor(f,x,0,4)`,
  `solve({eqs},{vars})`, `factorize(p)`, `sub(x=1/2,f)`. `depend psi,x,t;` makes `psi` a function of
  `x` and `t`; without it `df(psi,x)` is 0. An integral REDUCE cannot do comes back as `int(...)`.
- Numbers are exact by default (`0.1` is read as 1/10). `on rounded; precision 20;` switches to
  floating point and `off rounded;` back.
- Matrices: `m := mat((1,2),(3,4));`, then `det m`, `1/m`, `m*m`.
- Packages: `load_package name;`. Definite integrals need `defint`, Gröbner bases `groebner`,
  differential equations `odesolve`.
- `in "other.red";` reads another file, relative to the script's folder.

## Physics packages

Chapter 20 of the manual lists all packages. Those most likely to matter for physics: EXCALC and EDS
(exterior calculus and exterior differential systems), ATENSOR, CANTENS and DUMMY (tensors with
symmetries and dummy indices), PHYSOP (operators in quantum theory), NCPOLY (noncommutative
polynomial ideals), XIDEAL (Gröbner bases in exterior algebra), CRACK, CONLAW and APPLYSYM
(overdetermined PDEs, conservation laws, symmetries), SPECFN (special functions), RLFI (LaTeX output).

**Noncommuting operators** need no package:

```
operator q, p;  noncom q, p;
let p()*q() = q()*p() - i*hbar;
p()*q()^3 - q()^3*p();          % - 3*hbar*i*q()**2
```

**Gamma matrices** are built in. `vector p1,p2; index mu;` and then `g(l,p1,p2)` is a product of
slashed vectors on the fermion line `l`.
- The result is the **trace divided by 4**: `g(l,p1,p2)` gives `p1.p2`, `g(l,mu,mu)` gives 4.
- `nospur l;` keeps the product instead of taking the trace.
- The name `a` inside `g` means γ⁵, so never call a vector `a`.

**EXCALC** (exterior calculus): `load_package excalc;`, then declare forms by degree, for example
`pform {x,y}=0, w=1;`, and dependence with `fdomain f=f(x,y);`.
- **Once EXCALC is loaded, `^` is the wedge product, also for scalars: `x^2` gives `2*x`.**
  Write powers as `**`. Nothing warns about this.
- `d` is the exterior derivative, `_|` the interior product, `#` the Hodge star, `@(f,x)` the partial
  derivative.
- The lines "`*** ^ redefined`" on loading are normal.

## Workflow

1. Write a complete script; every run is a fresh REDUCE process.
2. Read the status line first, then the output. Report results from the output, never from
   what the script was expected to print.
3. Probe the cost of a large calculation on smaller cases, and give a fitting `--timeout`.

## Record-keeping

A REDUCE check that supports a statement in a repository is a **recorded run**:

1. The script lives in the repository (`src/<name>.red`), not only in the chat.
2. Every check goes through `chk` below, and the script ends by printing `CHECKS n` and
   `FAILURES {...}`. The run is judged by exit status 0 **and** those two lines; after an error
   they are missing.
3. Include variants that **must fail** (wrong sign, wrong factor, wrong order), so that a check
   that cannot fail is noticed.
4. The note that cites the run gives the REDUCE snapshot and revision (2026-03-08, 7335), the
   variant, the date and the two lines. There is no saved copy on the server, so commit the
   `.out` file or quote it.
5. Unlike the other systems, REDUCE can run in CI where SourceForge is reachable: the
   runner is one file that needs only Python.

```
off nat;
nchecks := 0$  fails := {}$
procedure chk(lbl, ex, want);        % want = 1: ex must be 0;  want = 0: it must not be
  begin scalar ok;
    nchecks := nchecks + 1;
    ok := if ex = 0 then 1 else 0;
    if ok neq want then fails := lbl . fails;
  end$
chk("square", (a+b)**2 - a**2 - 2*a*b - b**2, 1)$
chk("wrong sign", (a-b)**2 - a**2 - 2*a*b - b**2, 0)$
write "CHECKS ", nchecks$
write "FAILURES ", fails$
```

## Verification

- Differentiate an integral back, simplify the difference of two sides to 0, and check
  numerically at a point (`on rounded; sub(x=37/100, f);`).
- Where a result matters, add a route that does not share REDUCE's code: FriCAS (skill
  `fricas`), Maple (`maple`), Sage (`sage`) or a hand derivation, and say which route is
  independent. In a chat without the server tools, SymPy is the usual second route.
