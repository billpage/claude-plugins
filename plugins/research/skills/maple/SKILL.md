---
name: maple
description: Run Maple 2022 computations on the user's Linux Mint server (symbolic algebra, integrals, ODEs, series, simplification, checking derivations). In claude.ai chats use the local run_maple tool from the desktop app; in Claude Code sessions use the runner scripts in ~/maple-connector. Use whenever a calculation would benefit from a computer algebra system rather than being done by hand, or when the user mentions Maple or .mpl files. Also: show a run as a typeset worksheet page (input blocks with math output) when the user asks to see the script with its results in mathematical form.
---

# Running Maple

Maple 2022 runs in a Docker container ("maple") on the server; the license is tied to that container's MAC, so only one copy runs at a time. There are two routes to it; use whichever is available.

| Where you are | How to run Maple |
|---|---|
| claude.ai chat started from the Claude desktop app on the server or the workstation | the **local Maple tool** `run_maple(code, name, timeout)`, listed as `mcp__remote-devices__maple__run_maple` |
| Claude Code session on the server | `~/maple-connector/run_maple_container.sh script.mpl [timeout_seconds]` (runs `docker exec` locally) |
| Claude Code session on another LAN machine (e.g. the workstation) | `~/maple-connector/run_maple_ssh.sh script.mpl [timeout_seconds]` (reaches the container by ssh on the server's port 2222) |

The chat tool is a local stdio MCP server (`~/maple-connector/maple_mcp.py --stdio`) that the desktop app starts from `~/.config/Claude/claude_desktop_config.json`. There is no remote connector any more (the old Cloudflare-tunnel connector, `mcp__Maple__run_maple`, is retired).

**Tool not available?** Search for `run_maple` by name first. If it is not there, tell the user; do not fall back to computing by hand without saying so. Likely causes, in order: the chat was not started from the desktop app on the server or the workstation (chats from the web, phone, or another machine never get the tool); the app on that machine is not running, or its config was changed without a restart (closing the window does not quit it: `killall -9 claude-desktop`, then reopen); the server failed to start (`~/.config/Claude/logs/main.log`, look for `localMcpBridge`).

**Tool there but runs fail with exit code 3?** The container is not running where the runner expects it: the server's runner needs it on the server (`docker start maple`), the ssh runner needs it reachable on the server's port 2222. Never start a second copy on another machine while one runs.

## What a run returns

Both routes save the script and its output on the calling machine, under `~/maple-work/runs/` (chat tool) or beside the script (runner), and return:

- **status:** `ok` · `Maple reported an error` · `timed out after Ns`
- the saved script path
- the output, one line per result (`prettyprint=0`, `screenwidth=infinity` are set automatically). Chat-tool output is capped at 100,000 characters; the full output stays in the `.out` file.

Errors:
- Runtime errors print as `Error, (in proc) message`; syntax errors as `on line N, syntax error, ...`.
- Line numbers are **one higher** than in your script, because the wrapper prepends an `interface(...)` line.
- Maple keeps going after an error, so later errors are often consequences of the first one. Fix the first, then rerun.

## Workflow

1. Write a complete, self-contained script. Each run is a fresh kernel, so nothing carries over between runs. **Do not start with `restart;`**: it is unnecessary and resets `interface(prettyprint)` to 1, undoing the one-line output setting (results then come back as wide 2-D text). If a script must restart mid-way, follow it with `interface(prettyprint=0, screenwidth=infinity):`.
2. Give each run a short descriptive `name` so the saved files are findable.
3. Read the actual output; report results from it, never from what the script was expected to produce.
4. To reuse a result later in the conversation, either paste its `lprint` form into the next script, or `save` it on the server and `read` it back:
   `save F, G, "step1.m";` … `read "step1.m";`. Relative paths resolve in the **container's** working directory, `~/maple-work/runs` of the `maple` user (on the server, the folder bind-mounted there; `docker inspect maple` shows it), which persists between runs. That is not the directory holding the `.mpl`/`.out` copies on the calling machine. `save` does not create subdirectories.

## Writing scripts

- `;` prints a result, `:` suppresses it. Inside `if`/`for` blocks the terminator of `end if`/`end do` controls printing, so end blocks with `:` and print explicitly.
- Print results deliberately: `lprint(expr);` for reusable one-line output, `printf("E = %a\n", E);` for labelled values, `printf("%.15g\n", x)` for numbers.
- State assumptions: `simplify(expr) assuming m > 0, hbar > 0;`
- Do not use Maple's protected names for your own functions or variables: `add`, `mul`, `seq`, `min`, `max`, `sum`, `product`, `diff`, `int`, `limit`, `series`, `subs`, `type`, `D`, `Pi` and the like (checked on Maple 2022.2 with `member(protected, {attributes(name)})`; `I` and `E` are not protected). An assignment fails (`attempting to assign to ... which is protected`) and Maple carries on, so every later line that uses the name misreports (e.g. `add received [..], which is not valid for its 2nd argument`). Use `vadd`, `Sum1`, `uu`. A first run that prints garbage after one `Error,` line is usually this.
- Guard expensive steps: `timelimit(120, int(f, x));` and pass a suitable `timeout`.

## Verification (before claiming a result)

- Symbolic identities: `simplify(lhs_expr - rhs_expr)` should be 0, **and** check numerically at several random rational parameter values with `evalf(..., 20)`.
- Integrals: compare with `evalf(Int(...))` quadrature, or check `simplify(diff(F, x) - f) = 0`.
- ODE solutions: `odetest(sol, ode);` should give 0.
- Report the check values alongside the symbolic answer.
- Where a number matters, add a route that does not share Maple's code path: the same quantity from a known formula in numpy, or a limit with a known value. Say that it is independent. (Example: the angle between `u+v` and `v+u` in relativistic velocity addition, checked against the Wigner-rotation formula in Python to 14 digits.)

## Moving results into Python (chat route)

The chat tool returns text only. To plot or continue numerically in the chat's Python container:
- symbolic results: `lprint(expr)` or `CodeGeneration[Python](expr)` and use the text directly;
- data: print a table, e.g. `for t in [seq(0..2, 0.1)] do printf("%.17g %.17g\n", t, evalf(f(t))) end do:`, then parse it in Python and plot there. Verify the numbers before looking at the plot.

`plotsetup(png, plotoutput="fig.png")` writes images into the container's working directory; from a chat you cannot see them, so prefer printed data.

## Showing a run as a worksheet (chat route)

When the user wants the script together with its results typeset, as in a Maple worksheet, publish an HTML artifact built from `templates/worksheet.html` in this skill (copy it; do not rewrite it).

1. **Run the script once for the values** (text output, to check it works and to see errors).
2. **Run it again to get TeX.** Between the results, print a marker and Maple's own LaTeX: `printf("@@C1\n"); latex(expr);` then `@@C2`, and so on. One marker per execution group. For a labelled pair print each `latex(...)` on its own line in a known order. Use `map(radnormal, ...)` or `simplify` first so the printed form is the form you want shown. Numbers: `printf("%.15g\n", evalf(x, 20))`.
3. **Copy the template** and fill it: title, a one-line `meta` giving the Maple version, run time and saved script name; optional text cells with the definition in TeX; one `.group` per execution group, holding the input as the user would type it and `.row` elements for each result, each with a tag, the TeX from `latex()` inside `\[ ... \]`, and the copy button. Duplicate the example groups as needed.
4. **Be accurate about what is shown.** Put the results from the real run into the page, never from what the script was expected to print. If the printed statements were `latex(...)` calls, show them as the plain expression (`u;`) and say so in the footer. If an independent check was run in Python, add it as a separate group, labelled as not Maple.
5. Publish it with the Artifact tool. It is a reading view, not a source of record; the saved `.mpl` and `.out` files on the server are.

The template typesets with MathJax 3 `tex-svg.js` from cdnjs, which needs no stylesheet or font files. KaTeX does not work in an artifact, because its stylesheet and fonts are blocked by the Content Security Policy. Maple's `latex()` wraps many numbers in extra braces (`{\frac{1}{2}}`); MathJax accepts them.

## Other output

- `latex(expr);` for documents.
- `CodeGeneration[C](...)`, `[Julia]`, `[Python]` to move formulas into numerical code.

## Care with the server

Maple can run shell commands (`ssystem`, `system`) and write files, so a run has the same power as the container's `maple` user, whose home holds the Maple install and license. Keep work inside `~/maple-work/`. Do not modify, delete or create files elsewhere on the server, or run shell commands beyond reading, unless the user asks for that specific change.
