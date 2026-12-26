---
name: server-compute
description: Run numerical work in plain Python, C or CUDA on the user's Linux server (6 cores / 12 threads, GTX 980 Ti, 16 GB for runs), including background jobs that run for hours after the chat ends. In claude.ai chats started from the Claude desktop app use the run_python, submit_job, job_status, job_fetch and job_cancel tools; in Claude Code sessions use the runner scripts in ~/maple-connector. Use for simulations, trajectory ensembles, Monte Carlo and parameter or seed sweeps that are too long or too large for the chat's own workspace, whenever a GPU, CuPy, Numba or compiled C would help, or when the user asks to run something on the server or overnight. Covers choosing between vectorised C and the GPU, single against double precision, job handling and recording a run. For Sage code use the sage skill.
---

# Python, C and CUDA on the server

The programs run in the server's `sage` container, with Sage's own Python but **without** the
Sage preparser: `2^10` is 8 and `7/2` is 3.5. Available: Python 3.12, NumPy, SciPy, Matplotlib,
pandas, h5py, Numba, CuPy (CUDA 12.9), Cython, `gcc`/`g++`/`gfortran` 13, `nvcc`, `git`.

| Where you are | How to run |
|---|---|
| claude.ai chat started from the Claude desktop app on the server or the workstation | the tools below, listed as `mcp__remote-devices__python__run_python` and so on |
| Claude Code session on the server | `~/maple-connector/run_python_container.sh run\|submit\|status\|fetch\|cancel` |
| Claude Code session on another LAN machine | `~/maple-connector/run_python_ssh.sh`, same arguments |
| anywhere else (web, phone, cloud session) | not reachable: use the workspace, or Kaggle (skill `physics-research-methodology`) |

**Tool not available?** Search for `run_python` by name first (it may be deferred). If it is
not there, say so. The likely causes are those in the `maple` skill: the chat was not started
from the desktop app, or the app was not restarted after a change of configuration. Exit
code 3, "container not reachable", means that the `sage` container is stopped (the user
starts it: `docker start sage`) or that ssh to the server failed.

## The tools

| Tool | Use |
|---|---|
| `run_python(code, name, timeout, files)` | run and wait; at most 1800 s |
| `submit_job(code, name, hours, files, queue)` | start in the background, returns a job id; default limit 24 h, at most 336 |
| `job_status(job_id, wait)` | state, elapsed time, files, end of the log; `wait` blocks until the job ends (at most 1800 s); without an id, lists recent jobs |
| `job_fetch(job_id, path)` | copy one file back; text is also shown. Works for `run_python` runs too |
| `job_cancel(job_id)` | stop a queued or running job |

- Each run has its own directory, `/home/sage/work/python/<id>` in the container, and starts in
  it. Files written there persist, so a later run can read them by that path.
- `files={"rk4.c": "...", "kernel.cu": "..."}` places text files beside `main.py`. Put C and
  CUDA source there, not in Python strings, where backslashes go wrong.
- Queued jobs (the default) run one at a time, so each has the whole machine. `queue=False`
  starts at once; use it only for a job that leaves cores free.
- States: queued, running, finished, failed (exit n), timed out, cancelled, lost. **Lost** means
  the container or the server restarted while the job was waiting or running: submit it again.
- `failed (killed: out of memory?)`: the container is capped at 16 GB.
- Large arrays: analyse them on the server with a second `run_python` and bring back numbers
  and small tables. `job_fetch` shows text only; it saves binary files on the calling machine.
  Reading them here needs the user to connect that folder.

## Choosing how to compute

Measured on the server on 2026-12-24: 2^20 independent RK4 trajectories, 1000 steps, force
`-sin(x) exp(-0.1 x^2)`.

| | double | single |
|---|---|---|
| C, 12 threads, ordinary `-O3` | 10.5 s | 4.9 s |
| C, 12 threads, vectorised | 2.10 s | 0.81 s |
| GTX 980 Ti, CUDA | 1.44 s | 0.050 s |

- **Double precision: vectorised C.** The GPU gains only 1.5 times.
- **Single precision: the GPU**, 16 times the whole CPU. First compare one case with
  double precision and report the difference in the mean (bias) and its spread. Accumulate
  sums in double. A chaotic or long run may not tolerate it.
- **NumPy on large arrays** stops gaining at about 6 processes (4 times one process), because memory
  bandwidth is the limit. Work in blocks that fit the cache, or move the loop to C or Numba.
- There are 6 physical cores; 12 threads add little to them. With several worker processes, set
  `OMP_NUM_THREADS=1` in each, or they compete.
- The GPU has 6 GB, shared with the desktop and the Maple container. Its architecture ends at
  CUDA 12.x: do not upgrade CUDA or CuPy to a CUDA 13 build.

Vectorised C: integrate a block of trajectories together, with the loop over the block innermost.

```c
/* gcc -Ofast -march=native -fopenmp rk4.c -o rk4 -lm */
#pragma omp parallel for schedule(static)
for (int b = 0; b < n; b += W) {              /* W = 64 trajectories per block */
    double x[W], p[W];                        /* ... initialise ... */
    for (int k = 0; k < steps; k++) {
        #pragma omp simd
        for (int i = 0; i < W; i++) { /* one step of trajectory i, using sin(), exp() */ }
    }
}
```

`-Ofast` assumes that there are no NaNs or infinities and reorders sums. Compare one run with
plain `-O3` before relying on it. (In the test above they agreed to 5e-15.)

CUDA C: `nvcc -O3 -arch=sm_52 -Wno-deprecated-gpu-targets kernel.cu -o kernel`.

## Workflow for a long run

1. **Time a small case** with `run_python`, and scale it. Tell the user the expected time.
2. **Make it restartable**: one row or file per seed or parameter value, written as soon as it is
   done, and skip those already present. A restart of the server then costs one case, not the night.
   To continue an earlier job, give the program that job's directory.
3. **Print progress** (`flush` is not needed; output is unbuffered).
4. `submit_job`, and give the user the job id. The job does not need the chat; the chat does need
   the desktop app to ask for the result.
5. End the program with a summary: means, standard errors, and the number of cases done.
6. **Repeat one seed** and compare the results exactly.

More samples reduce noise as 1/sqrt(N), and do not reduce bias. Before a large run, find
out what the bias depends on (time step, smoothing width, number of particles) with small runs.

A program from a repository should be cloned inside the job at a **pinned commit**, as for the
Kaggle kernels in `physics-research-methodology`, so that the record says what ran.

## Recording a run

A run that supports a statement in a repository needs: the script in the repository, the
commit, the job id and date, the seed or seeds, the precision, the compiler flags, and the summary lines
as printed. The directory on the server is a working copy, not the record.

## Care with the server

Keep to the run's own directory. Do not install packages or change files elsewhere in the container:
such changes are lost when it is replaced. The image and the tools come from
`billpage/sage-docker`; propose additions there, on a `claude/` branch. Do not delete old runs unless the user asks;
tell them if `job_status()` shows that the total is large.
