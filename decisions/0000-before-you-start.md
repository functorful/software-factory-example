# 0000: Before you start

Status: **accepted by the operator**, 2026-12-31. Not signed: no presence key exists yet
Date: 2026-12-31
Blueprint: 1.0.0, see [BLUEPRINT.md](../BLUEPRINT.md)

## What the guide asks for

| Need | Evidence | State |
| --- | --- | --- |
| A machine that can run disposable cells | macOS 27.3.1 on Apple silicon, 36 cores, 512 GiB memory, 3.1 TB free. Two container runtimes are installed (Apple container 1.8.0, Podman 6.2.1). Neither was running, and no cell was started | Present. Runtime is decision 1.4 |
| A git host account with a spending cap | Not checked: the host's command-line tool asked for authorisation and timed out | Confirmed by the operator, not tested |
| A model provider account with a spending cap | Not checked: only a person can see it | Confirmed by the operator, not tested |
| A small product with tests | None named yet | Decision 1.1 |

## To accept, 1: attacks with no working control

From the blueprint's guesses and chapter 2. No test shows a working control for any of them.

| Path | What can happen |
| --- | --- |
| B5 | A change passes every gate and also does something hostile |
| K1 | A program running with the operator's rights uses the merge key |
| B10 | A release build reaches the signing key |
| C3 | A broken shared kernel lets a cell reach the gate cells |
| C8 | A scout agent is asked a question that carries private code |
| C9 | A scout agent holds the repository and the open web at once |
| K6 | Someone switches the git host's rules off, and nothing notices |
| Q10 | A documentation routine leaks its write key |
| S3 | A background program steals the operator's touch |
| K7 | The host hides a revocation from a machine that never saw it |

The factory must not get code or data for which these risks are too high.

## To accept, 2: the agent rule

No coding agent runs outside a cell in the account that holds the factory's keys. This includes the agent used to build the factory, from the moment the keys exist (Part 3, step 5).

## The operator's answer

> I accept and confirm

Given on 2026-12-31, in answer to: "Do you accept both points above, and confirm that your git host and model provider accounts can each carry a spending cap?"

That the accounts *can* carry a cap is confirmed. Whether a cap is set, and how high, belongs to decision 1.6.
