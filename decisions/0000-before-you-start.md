# 0000: Before you start

Status: **accepted by the operator**, 2026-12-31. Not signed: no presence key exists yet
Date: 2026-12-31
Blueprint: 1.0.0, see [BLUEPRINT.md](../BLUEPRINT.md)
Updated: 2027-01-02, see the [note at the end](#note-of-2027-01-02-blueprint-130)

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

## Note of 2027-01-02: blueprint 1.3.0

The text above is as it was decided then. What applies now, decided in [0008](0008-blueprint-1.3.0.md):

**What is accepted now.** The list of ten became eight, and each has a deadline. Until its test passes, the feature that opens the path stays off.

| Path | Closed before |
| --- | --- |
| B5 | Setup step 12, by step 2.13. Until then only documentation is merged |
| C3 | The end of step 2.4 |
| K6 | The end of step 2.8 |
| B10 | The first release that the factory builds |
| C8, C9 | The first web scout agent |
| Q10 | Never opened at L1: no routine reads documents |
| K7 | The first new or reset machine, at the latest setup step 13 |

K1 and S3 are accepted without a deadline, as risks of a trusted machine. An agent that breaks out of its cell is **not** accepted.

**The agent rule** became wider in the blueprint. This factory does not follow it for now, and the operator decides when it does.

**The eight questions of the new guide,** answered from earlier decisions:

| Question | Answer | Where |
| --- | --- | --- |
| What is the first product for? | Real use | 0001 |
| How much of the life cycle runs by itself? | All of it in the end, deployment and monitoring included. Today tests and releases do | 0001 |
| What does a push to its main branch start? | A release | 0001 |
| How much is R0 or R1? | Documentation, and about 8% of the code | 0001 |
| May the factory's records be public? | Yes, without secrets | 0002 |
| Languages, registries, systems? | Java 21 with Gradle. Its registry and systems are looked up in step 2.9 | 0001 |
| Which models may see the code? | Remote and local | 0008 |
| How does the operator sign? | A password manager key. The other kinds are supported | 0008 |

**Still owed**

| Check | Step | If it fails |
| --- | --- | --- |
| A cap at the model provider refuses a call | 2.3 for the temporary key, setup step 9 for the real one | No key is used |
| A spending cap at the git host | Setup step 2 | No workflow is switched on |
