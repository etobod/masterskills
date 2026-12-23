---
name: loc-eval
description: Use only when the user types loc-eval with an address or a path. Fetches that git repository into the current, empty directory and follows the instruction in it. Never started by another skill, a plan or a hook.
argument-hint: "<address or path of a git repository>"
disable-model-invocation: true
---

# loc-eval

Fetches the repository the user named and does what its `EVAL.md` says. This skill knows nothing about its content: everything is in that repository.

It works without `loc/`: do not run or offer `loc-init`, and create no other file here.

## 1. Check

1. `$ARGUMENTS` is the address or the path. None: ask the user for it and stop. Never guess or search for one.
2. The current directory must be empty (`ls -A`). Go on when all it holds is a clone of that same address (`git -C <name> remote get-url origin`) and what an earlier start left: skip step 2 below. Anything else: ask the user to open a new, empty directory outside any project, start the program there and type the same command. Stop.

## 2. Fetch

Run each command on its own, in the current directory. `<name>` is the last part of the address, without `.git`:

1. `git clone <address or path> <name>`. For a GitHub address (`https://github.com/<owner>/<name>` or `<owner>/<name>`): `gh repo clone <owner>/<name> <name>`, and `git clone` when `gh` is not installed.
2. `git -C <name> tag --sort=-v:refname`: the first line is the newest version. Then `git -C <name> checkout -q <version>`. No tag: stay on what was cloned, and say that it has no version.

It fails (no such address, no access): show the error, name the likely cause (a wrong address; not logged in, `gh auth login`) and stop. Try no other address.

## 3. Follow it

Read `<name>/EVAL.md` and follow it exactly, nothing else from the repository unless it says so. Its question to the user goes through `AskUserQuestion`, in one round; start nothing before the answer. No `EVAL.md`: say that this repository is not made for `loc-eval` and stop.

## 4. Report

In the user's language, briefly: the version fetched, what was started, the command that shows how far it is, and where the results will be. Do not wait for the end, and give no opinion on the results.
