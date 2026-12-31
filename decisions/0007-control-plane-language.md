# 0007: Language of the control plane

Status: **decided by the operator**, not confirmed (no presence key yet)
Date: 2026-12-31
Guide step: none. The guide does not ask for this decision (F37). Blueprint: 1.0.0, see [BLUEPRINT.md](../BLUEPRINT.md)

## Decision

**Python, with its standard library only.** The operator's words: "I agree with the choices in section 3 of the plan, including Python without packages."

The same words accept the other choices in section 3 of the [plan for step 2.1](../plans/2.1-evidence-ledger.md): the evidence key signs manifests, Ed25519 through `ssh-keygen`, our own formats in `schemas/`, a signed head, known heads, what counts as uncommitted, and "not applicable" with a reason.

## Options

| Option | For | Against |
| --- | --- | --- |
| **Python, standard library only** | Nothing to install, so no package to trust. The blueprint's hash rule is written in Python | Not the language of the first product |
| Java | Matches the first product | Brings a build tool and libraries |
| TypeScript | None that matters here | Brings packages |

## Rules that follow

1. No package is installed for the control plane or its tests. Adding one is a new decision.
2. Two outside programs are used: `git` and `ssh-keygen`. Both must be on the machine.
3. The control plane runs as `python3 -I -S -B`: it takes no code from the current folder, from the environment or from installed packages, and leaves no compiled files behind. The plan said `-I -B`. `-S` is added because installed packages can otherwise start code of their own.
4. The code in a cell can be in any language. This decision is about the factory's own code.

## Cost

$0. Needs Python 3.12 or newer, and stops with a clear message on an older one. The tests ran on 3.15.3, and in a review also on 3.14.11. 3.12 and 3.13 were not tried.

**Look again when:** a component needs something the standard library does not have, or Python on the machine changes to a version the tests have not passed on.
