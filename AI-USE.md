# AI use and authorship in this repository

This document says how AI was involved in writing these skills, what that does
and does not mean for relying on them, and how it bears on the licences in
[`LICENSE`](LICENSE) and [`LICENSE-DOCS`](LICENSE-DOCS).

Last reviewed: 14 December 2026. The "Why AI isn't listed" and "Copyright"
sections are adapted from the same document in `billpage/oziewicz`, itself
adapted from `billpage/wpmw`. The description of the ruleset was checked against
the repository's settings on 14 December 2026.

## Who does what

- **Bill Page** owns the repository, decides what each skill should say and do,
  and merges every change to `main` after reading its diff.
- **Claude** (Anthropic) drafts the skills, writes and tests their scripts, and
  proposes changes. It does not choose among options, set direction, or approve
  its own work as the final check.
- There are no other contributors at present.

Most skills were first written in claude.ai chats and exported byte for byte on
31 October 2026 (see "Provenance and known drift" in the [README](README.md)).
Since then, changes have come as pull requests. In the git history Claude is
credited as commit author (`Claude <claude@anthropic.invalid>`; some earlier
commits use `Claude <noreply@anthropic.com>`) and through `Co-Authored-By`
trailers. A `Claude-Session:` trailer links the session that made a commit; those
links open only for the repository's owner.

## How changes are delivered

| Branch | Who pushes | Review |
|---|---|---|
| `main` | Bill only, by merging a pull request | Bill reads the diff before merging. |
| `claude/<topic>` | Claude | The branch is what Bill reviews, as a pull request. |

`main` is protected by a repository ruleset ("protect main", enforcement active,
applying to the default branch) with four rules: no deletion, no force-push,
changes only through a pull request, and the status check `catalogue` must pass.
It requires no approving review, because Bill is the only reviewer, so the
protection ensures that every change is a visible pull request, not that a second
person approved it. Merged branches are deleted automatically.

## What a skill's claims rest on

A skill is a set of instructions for an AI agent, together with the scripts it
runs. Where a skill states how a tool behaves (an exit status, a version, a
timing, a convention), the README's provenance section names the run or test it
came from, and says so where something has not been tested (for example, the
slides mode of `meeting-screen-review` has not been run on a real talk).

Several skills describe one particular setup: computer algebra and Lean in Docker
containers on a home server, reached from a workstation. To keep personal details
out of the text, the skills say "the user", "the server" and "the workstation"
instead of names, and leave hostnames, addresses and logins to the runner scripts,
which are not in this repository. Repository names such as `billpage/wpmw` are
kept, because the skills use them, as are one citation of a published paper, the
name of a seminar used to trigger a skill, and the file names of two project
documents.
Anyone else using these skills will need to change the routes to match their own
setup.

## Why AI isn't listed as an author

Guidance from the ACM, the Committee on Publication Ethics and most major
publishers converges: an AI system should not be listed as an author, because
authorship requires the ability to understand what was written, consent to its
publication and take responsibility if it is wrong. The same guidance asks for
disclosure of what was AI-assisted and how it was checked. This document and the
commit history are that disclosure.

## Copyright and the licence terms

The U.S. Copyright Office's report *Copyright and Artificial Intelligence, Part 2:
Copyrightability* (January 2025) holds that purely AI-generated material, or
material whose expressive elements a human did not sufficiently control, is not
copyrightable. It also holds that a human remains the author when AI assists, and
can add authorship by selecting, arranging and modifying AI-generated material.
Anthropic's Consumer Terms assign to the user whatever rights Anthropic has in
outputs, without claiming that there are any.

The division of labour above is the fact pattern that supports Bill's authorship.
That is why [`LICENSE`](LICENSE) (MIT, for the skills, scripts, manifests and
tools) and [`LICENSE-DOCS`](LICENSE-DOCS) (CC BY-SA 4.0, for `README.md` and this
document) name Bill Page as licensor. Where some part turns out not to be
copyrightable, the licences cover whatever rights do exist. This is not legal
advice.

`plugins/research/skills/github-md-to-pdf/scripts/md_to_pdf.py` is a copy of
`src/md_to_pdf.py` in `billpage/wpmw`, which is licensed there under
AGPL-3.0-or-later. The copy here is released under MIT by the same licensor; the
copy in wpmw keeps its own licence.

## For readers

These skills are not reviewed by anyone outside the project. They record what
worked on one person's setup, checked by the same person, and the same AI, that
wrote them. Read a skill before installing it: some of them run shell commands and
reach other machines.
