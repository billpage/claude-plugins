#!/usr/bin/env python3
"""Run a REDUCE script with errors made visible; install REDUCE first if needed.

    python3 run_reduce.py script.red [--timeout 300] [--variant psl|csl] [--heap 2000]
    python3 run_reduce.py --install
    python3 run_reduce.py --selftest

Needs only Python 3.8+ and, the first time, access to downloads.sourceforge.net.
The official "freestanding" build (about 23 MB, 146 MB unpacked) is checked against
the SHA-256 below and unpacked under $REDUCE_HOME (default ~/.cache/reduce); no root.

REDUCE itself exits with 0 whatever happens, so the status is worked out from the output:

    0    ok
    1    REDUCE reported an error (nothing after the first error is evaluated), or the
         script ended inside an unfinished statement, or REDUCE died
    2    usage error
    3    REDUCE could not be installed or started
    4    the run finished, but REDUCE turned undeclared names into operators: a misspelt
         function or a package that was not loaded comes back unevaluated
    124  timed out

Writes STEM.out (cleaned output) and STEM.log (raw output) beside the script.
"""
import argparse
import hashlib
import os
import platform
import re
import resource
import shutil
import signal
import subprocess
import sys
import tarfile
import tempfile
import time
import urllib.request
from pathlib import Path

SNAPSHOT = "2026-03-08"          # SourceForge folder; REDUCE revision 7335
BASE = "https://downloads.sourceforge.net/project/reduce-algebra/snapshot_" + SNAPSHOT
BUILDS = {
    "x86_64": ("linux64/reduce-freestanding_2026-03-08_x86_64.tar.bz2",
               "564d472eacfcafa23dfa1f3f515ee0ef28c555bc1272caa6b639376827b3ec3c"),
    "aarch64": ("rpi64/reduce-freestanding_2026-03-08_aarch64.tar.bz2",
                "9b0a757f478bf578c558fbe55f7eb5b0ab5c0f24e46d7e0cc39751450a448572"),
}
LINELENGTH = 200
# Printed only if the whole script was read. Two strings, so the echoed line differs.
END = "@@REDUCE-END@@"
END_CMD = 'write "@@REDUCE-","END@@"$'


class SetupError(Exception):
    pass


def install():
    """Return the REDUCE directory, downloading and unpacking it the first time."""
    home = Path(os.environ.get("REDUCE_HOME", "~/.cache/reduce")).expanduser()
    target = home / SNAPSHOT
    if (target / "psl/psl/bpsl").is_file():
        return target
    arch = {"amd64": "x86_64", "arm64": "aarch64"}.get(platform.machine(), platform.machine())
    if platform.system() != "Linux" or arch not in BUILDS:
        raise SetupError("no build listed for %s %s; see "
                         "https://reduce-algebra.sourceforge.io/obtaining.php"
                         % (platform.system(), platform.machine()))
    name, sha = BUILDS[arch]
    url = BASE + "/" + name
    home.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="install-", dir=home))
    try:
        print("installing REDUCE %s from %s" % (SNAPSHOT, url), file=sys.stderr)
        archive = tmp / "reduce.tar.bz2"
        try:
            with urllib.request.urlopen(url, timeout=120) as r, open(archive, "wb") as f:
                shutil.copyfileobj(r, f)
        except OSError as ex:
            raise SetupError("download failed (%s): %s" % (ex, url))
        got = hashlib.sha256(archive.read_bytes()).hexdigest()
        if got != sha:
            raise SetupError("SHA-256 mismatch for %s: got %s" % (url, got))
        with tarfile.open(archive) as t:
            if hasattr(tarfile, "data_filter"):
                t.extractall(tmp / "x", filter="data")
            else:
                t.extractall(tmp / "x")
        top = next((tmp / "x").iterdir())
        try:
            top.rename(target)
        except OSError:                       # another process installed it meanwhile
            if not (target / "psl/psl/bpsl").is_file():
                raise
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return target


def command(root, variant, heap):
    if variant == "psl":
        return [str(root / "psl/psl/bpsl"), "-td", str(heap), "-f", str(root / "psl/red/reduce.img")]
    exe = str(root / "csl/reduce")
    ldd = subprocess.run(["ldd", exe], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    missing = re.findall(r"(\S+) => not found", ldd.stdout)
    if missing:
        raise SetupError("the CSL build needs %s (Ubuntu package libxft2); "
                         "the psl variant does not" % ", ".join(missing))
    return [exe, "-w"]                        # -w: no window


def big_stack():
    hard = resource.getrlimit(resource.RLIMIT_STACK)[1]
    try:
        resource.setrlimit(resource.RLIMIT_STACK, (hard, hard))
    except (ValueError, OSError):
        pass


def clean(raw, tmpname):
    """Drop the banner, prompts and the runner's own lines."""
    out = []
    for line in raw.splitlines():
        line = re.sub(r"^(\d+: )+", "", line.replace("\x04", ""))      # PSL echoes EOF as ^D
        if (line.startswith(("Loading image file:", "Reduce (", "Quitting"))
                or END in line or END_CMD in line
                or ("End-of-file read" in line)
                or line.strip() in ("bye;", ";")):           # ";" is the runner's own
            continue
        if not line.strip() and (not out or not out[-1].strip()):
            continue
        out.append(line.replace(tmpname, "script").rstrip())
    while out and not out[-1].strip():
        out.pop()
    return "\n".join(out)


def run(text, cwd=".", timeout=300, variant="psl", heap=2000):
    """Run REDUCE source text. Returns (code, status, cleaned output, raw output)."""
    root = install()
    cmd = command(root, variant, heap)
    env = dict(os.environ, reduce=str(root), fasl=str(root / "psl/red"))
    with tempfile.TemporaryDirectory(prefix="reduce-") as td:
        src = Path(td) / "script.red"
        src.write_text(text + "\n;" + END_CMD + "\n")
        # off int: after an error REDUCE only parses. Without it an error inside a file
        # asks "Cont? (Y or N)" and takes the answer from the input.
        driver = 'off int$ linelength %d$ in "%s"; bye;\n' % (LINELENGTH, src)
        p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT, cwd=cwd, env=env,
                             preexec_fn=big_stack, start_new_session=True)
        timed_out = False
        try:
            data, _ = p.communicate(driver.encode(), timeout=timeout)
        except subprocess.TimeoutExpired:
            timed_out = True
            os.killpg(p.pid, signal.SIGKILL)
            data, _ = p.communicate()
        raw = data.decode("utf-8", "replace")
        out = clean(raw, str(src))

    own = {l.strip() for l in text.splitlines()}          # echoed comments are not errors
    lines = [l.strip() for l in out.splitlines()]
    errors = [l for l in lines if re.match(r"(\*{5}|\+\+\+ Error)", l) and l not in own
              and "Continuing with parsing only" not in l]
    undeclared = sorted({m.group(1) for l in lines
                         for m in [re.match(r"\*\*\* (\S+) declared operator", l)] if m})
    if timed_out:
        return 124, "timed out after %ds" % timeout, out, raw
    if errors:
        return 1, "REDUCE reported an error (nothing after it was evaluated): " + errors[0], out, raw
    if p.returncode != 0:
        return 1, "REDUCE died with exit code %d" % p.returncode, out, raw
    if not any(l.strip().startswith(END) for l in raw.splitlines()) and "End-of-file read in file" in raw:
        return 1, "the script ends inside an unfinished statement (missing terminator, 'end' or '>>')", out, raw
    if undeclared:
        return 4, ("finished, but undeclared names became operators: %s (misspelt, package not "
                   "loaded, or declare them with 'operator')" % ", ".join(undeclared)), out, raw
    return 0, "ok", out, raw


# --- self-test -------------------------------------------------------------------------

CASES = [   # label, source, expected code, text that must appear (None: no condition)
    ("factor", "off nat; factorize(2^64-1);", 0,
     "{{3,1},{5,1},{17,1},{257,1},{641,1},{65537,1},{6700417,1}}"),
    ("integral", "off nat; f := int(x^2*e^(-x^2),x)$ df(f,x) - x^2*e^(-x^2) + 7;", 0, "7$"),
    ("gauss", "off nat; load_package defint; int(e^(-x^2),x,0,infinity);", 0, "sqrt(pi)/2"),
    ("no final terminator", "off nat; 40+2", 0, "42$"),
    ("top-level end", "off nat; 40+2; end; 1/0;", 0, "42$"),
    ("bye", "off nat; 40+2; bye; 1/0;", 0, "42$"),
    ("declared operator", "off nat; operator foo; foo(1);", 0, "foo(1)$"),
    ("comment with stars", "off nat;\n***** not an error;\n40+2;" .replace("***** not", "% ***** not"), 0, "42$"),
    ("zero divisor", "off nat; 1/0; 40+2;", 1, "Zero divisor"),
    ("syntax error", "off nat; gamma: 1; 40+2;", 1, None),
    ("missing package", "load_package nosuch;", 1, "nosuch"),
    ("Lisp error", "symbolic car 3;", 1, "car"),
    ("runaway recursion", "procedure r n; r(n+1)+1; r 1;", 1, "recursion"),
    ("unclosed begin", "off nat; 1+1; begin; x:=3; 3+3;", 1, None),
    ("unclosed group", "off nat; 1+1; << x:=3; 3+3;", 1, None),
    ("unclosed string", 'write "abc;', 1, None),
    ("undeclared function", "off nat; groebner({x,y});", 4, "groebner declared operator"),
]
# The logs of int, linalg and specfn were made at another line width, so their 2-D
# fractions and matrices are laid out differently; they are left out here.
PACKAGES = "excalc cali physop odesolve eds atensor".split()


def normal(text):
    """Reference logs differ from a run in line breaks, timings and loading messages."""
    drop = re.compile(r"Time|time taken|garbage coll|Tested on|redefined|End-of-file|Quitting|"
                      r"End of Lisp|Leaving REDUCE|Loading image|Reduce \(|^(real|user|sys) ")
    lines = (re.sub(r"^(\d+: )+", "", l) for l in text.splitlines() if not drop.search(l))
    return re.sub(r"-{2,}", "--", re.sub(r"\s+", "", "".join(lines)))


def selftest(variant):
    bad = 0
    for label, src, want, must in CASES:
        code, status, out, _ = run(src, timeout=60, variant=variant)
        ok = code == want and (must is None or must in out)
        bad += not ok
        print("%-4s %-22s exit %d  %s" % ("ok" if ok else "FAIL", label, code, status[:90]))
    t = time.time()
    code, status, out, _ = run("off nat; 40+2; procedure r n; while t do n:=n+1; r 1;", timeout=3, variant=variant)
    ok = code == 124 and time.time() - t < 10
    bad += not ok
    print("%-4s %-22s exit %d  %s" % ("ok" if ok else "FAIL", "endless loop", code, status))
    root = install()
    for pk in PACKAGES:                       # the packages' own tests and reference logs
        tst, rlg = root / "xmpl" / (pk + ".tst"), root / "xmpl" / (pk + ".rlg")
        cmd = command(root, variant, 2000)
        load = "load_package %s; " % pk
        r = subprocess.run(cmd, input=load + 'off int; on errcont; in "%s"; bye;\n' % tst.name,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace",
                           cwd=str(tst.parent), preexec_fn=big_stack, timeout=300,
                           env=dict(os.environ, reduce=str(root), fasl=str(root / "psl/red")))
        ref, got = normal(rlg.read_text(errors="replace")), normal(r.stdout)
        ok = ref == got
        bad += not ok
        print("%-4s package %-14s %d characters compared" % ("ok" if ok else "FAIL", pk, len(ref)))
    print("SELFTEST %s: %d checks, %d failed" % (variant, len(CASES) + 1 + len(PACKAGES), bad))
    return 1 if bad else 0


def main():
    ap = argparse.ArgumentParser(description="Run a REDUCE script; see the top of this file.")
    ap.add_argument("script", nargs="?")
    ap.add_argument("--timeout", type=int, default=300, help="seconds (default 300)")
    ap.add_argument("--variant", choices=["psl", "csl"], default="psl")
    ap.add_argument("--heap", type=int, default=2000, help="PSL heap in MB (default 2000)")
    ap.add_argument("--install", action="store_true", help="install only, print the directory")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    try:
        if a.install:
            print(install())
            return 0
        if a.selftest:
            return selftest(a.variant)
        if not a.script or not Path(a.script).is_file():
            ap.print_usage(sys.stderr)
            print("no such script: %s" % a.script, file=sys.stderr)
            return 2
        script = Path(a.script).resolve()
        code, status, out, raw = run(script.read_text(), script.parent, a.timeout, a.variant, a.heap)
    except SetupError as ex:
        print("status: REDUCE not available: %s" % ex)
        return 3
    script.with_suffix(".out").write_text(out + "\n")
    script.with_suffix(".log").write_text(raw)
    print("status: %s\nreduce: snapshot %s, %s\n\n%s" % (status, SNAPSHOT, a.variant, out))
    return code


if __name__ == "__main__":
    sys.exit(main())
