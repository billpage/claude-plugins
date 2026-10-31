---
name: git-patch-bundle-workflow
description: Use this skill whenever preparing a code, documentation, or figure contribution for a repository with a human gatekeeper. Two delivery modes: a patch bundle when Claude cannot push (Mode A), or a pushed claude/<topic> branch and pull request when the repository is attached with push access (Mode B). Covers cloning and branching conventions, running the project's linter/checks before delivery, output-path helper conventions to avoid hardcoded paths, an optional orphan branch for binary/figure outputs, and the Mode A delivery format (source patch, optional binary-output patch, apply-and-push script). Trigger this any time the user asks to "package this up," "make a patch," "prepare a bundle," "deliver this for review," describes a maintainer/gatekeeper commit process, or when wrapping up a coding task in a project that has established this git-patch delivery pattern — even if not explicitly named. This is the repo-agnostic counterpart of any project-specific "github-workflow" skill; prefer a project-specific skill over this one if both are available for the current repo.
---

# Git Patch-Bundle Contribution Workflow

Some projects don't let Claude push commits directly — a human maintainer is the sole gatekeeper, and every change is handed over as a reviewable, applyable bundle of files instead (Mode A). Where Claude has been given push access to a feature branch, the same gatekeeping works as a pull request (Mode B). This skill is the general shape of both, with the specifics filled in per project.

## Choose the delivery mode

- **Mode A, patch bundle.** Claude has no push access. Use the rest of this skill as written.
- **Mode B, branch and pull request.** The repository is attached with push access. The maintainer, and only the maintainer, changes `$MAIN_BRANCH`, by merging a pull request. Claude never pushes to `$MAIN_BRANCH` in either mode.

How is `$MAIN_BRANCH` protected? Say which, in the project's README or AI-USE statement, rather than leaving it implied:

- *By GitHub settings* (branch protection or a ruleset requiring a pull request). On a private repository these need a paid GitHub plan; on a public one they are free. Settings are the owner's to change; Claude cannot.
- *By convention only.* Nothing technical stops a direct push, so the guarantee is only as strong as the instruction. Claude still pushes only `claude/<topic>` branches.

Add a row to the configuration table: `$MODE` = `A` or `B`.

## Project configuration

Before using this skill in a given repository, establish these values. Check the project's own instructions, README, or CONTRIBUTING doc first. If they're undocumented, ask the user once, then treat the answers as fixed for the rest of the project (recording them in the project's own instructions, if possible, saves re-asking next time).

If `$REPO` doesn't exist yet, that's the first thing to resolve — not just fill in. Confirm the desired owner/name and visibility (public/private) with the user, create it (`gh repo create <owner>/<name> --public` or `--private`, or via the host's web UI if `gh` isn't available), and only then work out the rest of the table: branch names, an output branch, and any helper conventions can't be decided until the repo exists to hold them.

In Mode B the repository also needs a first commit on `$MAIN_BRANCH` before any pull request is possible (a pull request needs a base), so the owner makes one, even a one-line README, before Claude pushes a branch. Access is a separate step: the host's Claude app must be granted the repository (even to see a private one), and an attach with push access should report that a push check passed before work starts.

| Variable | Meaning | Example |
|---|---|---|
| `$REPO` | GitHub (or other host) owner/name | `billpage/wpmw` |
| `$REMOTE` | git remote name | `origin` |
| `$MAIN_BRANCH` | branch that source/docs land on | `main` |
| `$OUTPUT_BRANCH` | *optional* — orphan branch for binary outputs (figures, media); omit entirely if the project doesn't use one | `output` |
| `$WORKTREE` | local worktree path for `$OUTPUT_BRANCH`, if used | `~/wpmw-output` |
| `$OUTPUT_HELPER` | *optional* — output-path helper module/functions, if the project has one | `wpmwlib.wpmw_utils` (`output_path`, `docs_path`) |
| `$LINT_CMD` | command that runs the project's linter or checks, if any | `PYTHONPATH=src python3 -m wpmwlib.check_md_math` |
| `$AUTHOR` | git author identity to use for generated commits | `Claude <claude@anthropic.invalid>` |
| `$MODE` | delivery mode (see above) | `A` or `B` |

Not every project needs every row — plenty of repos have no `$OUTPUT_BRANCH` and no `$OUTPUT_HELPER`. Skip the sections below that depend on a variable the project doesn't define.

## Step 0: clone fresh, branch, and lint

Start every contribution from a fresh clone (or an up-to-date checkout) of `$MAIN_BRANCH`, and do the work on a feature branch — never commit the change directly to local `$MAIN_BRANCH` (in Mode A the patch is generated by diffing the feature branch against it; in Mode B the branch is what gets pushed). A clone made while the repository was empty has no remote-tracking branch for a `$MAIN_BRANCH` that was created afterwards: fetch it explicitly before branching.

Before producing any patch, run `$LINT_CMD` (if defined) against the changed files and fix anything it flags. A patch that fails the project's own linter isn't ready to hand to the maintainer — catching this before packaging saves a review round-trip. If the project has no dedicated linter, run its normal test suite instead; if there's genuinely no automated check, do a manual pass over the diff for obvious issues (stray debug output, TODO markers, inconsistent style) before moving on.

## Output paths: never hardcode (if `$OUTPUT_HELPER` is defined)

If the project has an output-path helper, scripts write outputs (images, data files, etc.) through it rather than hardcoding paths tied to whatever environment Claude happens to be running in (its own container, a notebook service, etc.). The pattern typically looks like:

```python
from wpmwlib.wpmw_utils import output_path, docs_path  # $OUTPUT_HELPER, adapt names

fig.savefig(output_path("my_figure.png"), dpi=150, bbox_inches="tight")
dp = docs_path("my_figure.png")   # only if the project separates "scratch" from "keeper" outputs
if dp:
    fig.savefig(dp, dpi=150, bbox_inches="tight")
```

Write to each helper directly rather than writing once and copying the file to a second location — a copy step is an easy place for a stale or missed file to slip through.

## Optional: binary outputs on an orphan branch (if `$OUTPUT_BRANCH` is defined)

Some projects keep binary outputs (figures, rendered media) on a separate orphan branch rather than `$MAIN_BRANCH`, to keep the source history free of binary blobs, embedding them into docs via stable raw-content URLs instead.

**One-time worktree setup** (once `$OUTPUT_BRANCH` exists on `$REMOTE`):

```bash
cd <local clone of $REPO>
git worktree add $WORKTREE $OUTPUT_BRANCH
```

**Producing keeper outputs locally**, pointing the output helper at the worktree:

```bash
export <PREFIX>_OUTPUT=./output      # the env vars the project's $OUTPUT_HELPER reads (wpmw: WPMW_OUTPUT, WPMW_DOCS)
export <PREFIX>_DOCS=$WORKTREE
python src/my_script.py
```

**Embedding an output in a markdown doc on `$MAIN_BRANCH`** (GitHub raw-content pattern):

```markdown
![My figure](https://raw.githubusercontent.com/$REPO/$OUTPUT_BRANCH/<subdir>/<filename>)
```

If Claude generates outputs inside its own container, write them somewhere outside the cloned source tree first, then copy them into `$WORKTREE` before producing the output-branch patch — don't pollute the cloned source tree with files that aren't meant to live on `$MAIN_BRANCH`.

## Mode A: delivering a contribution as a patch bundle

Once Step 0 (fresh branch + lint) is done, the standard deliverable is a small bundle of files, ready for the maintainer to apply:

1. **A patch for `$MAIN_BRANCH`** — source/doc changes only. `NNNN-<short-description>.patch`, from `git format-patch $MAIN_BRANCH..<feature-branch>`.
2. **A patch for `$OUTPUT_BRANCH`** *(only if the project uses one, and only if this change touches outputs)* — generated inside `$WORKTREE`: `git format-patch $REMOTE/$OUTPUT_BRANCH..$OUTPUT_BRANCH --start-number <N+1>`, named `NNNN-<short-description>-outputs.patch`.
3. **An apply-and-push script**, `apply_<name>_patches.sh`, that the maintainer can copy and run. It should:
   - check that the main clone (and the worktree, if used) and the patch file(s) exist, printing a clear error pointing at the worktree-setup command if something's missing
   - `git pull --ff-only` each branch before applying
   - `git am` the main patch and `git push $REMOTE $MAIN_BRANCH`
   - if an output patch exists, `git am` it in `$WORKTREE` and `git push $REMOTE $OUTPUT_BRANCH`
   - print the resulting commit lines, and the raw-content URL for each new output file if applicable

Before presenting a patch, verify it applies cleanly — `git am` it against a fresh clone of upstream.

Use `$AUTHOR` as the git author identity for every generated commit, so the log stays consistent with the project's existing convention.

If a file-presentation tool is available, end the response by presenting the bundle files in one call so the maintainer can download them together — and don't pad the response with more explanation afterward; they just need to grab the files.

## Mode B: branch and pull request

1. `git fetch`; create `claude/<topic>` from `$REMOTE/$MAIN_BRANCH`. Never stack on local state; the maintainer may have merged other work since.
2. Do the work, run `$LINT_CMD`, commit as `$AUTHOR`. Commits carry the trailers the host asks for.
3. Outputs: write them through the output helper into the `$OUTPUT_BRANCH` worktree, commit and push `$OUTPUT_BRANCH` first (documents on the PR branch link to raw URLs that must already resolve). The commit message names the commit that produced them. `$OUTPUT_BRANCH` is usually pushed without review, so the project's AI-USE statement must say so, but it is public and its history is permanent: check the file list before pushing.
4. Push the feature branch and open a PR: what changed, what was verified and how, the figure URLs, and anything not verified. If no PR tool is available (a push reply prints a `pull/new/<branch>` link), give that compare URL and ask the maintainer to open it.
5. Report CI results. Do not merge. Revisions are new commits on the same branch, not force-pushes, so the review history stays readable.
6. For long runs on a batch service, the pinned commit is the pushed branch head; no embedded patch is needed.
7. If a push is refused for files under `.github/workflows/`, the host app may lack the workflow permission (it was not needed for the first scaffold push to billpage/oziewicz). Hand those files to the maintainer to commit.

## File conventions (adapt to the project's own norms)

- Follow the project's existing directory structure for new files rather than inventing a new one.
- Drop version suffixes from filenames — git tracks revisions, so avoid `_v2`, `_final`, and similar.
- Never commit copyrighted material, personal files, or admin/internal material that doesn't belong in the public history.
- If the project keeps a references/bibliography file, add citations there as links rather than committing the source documents themselves.
