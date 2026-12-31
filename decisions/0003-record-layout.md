# 0003: Layout of the factory's records

Status: **decided by the operator**, not confirmed (no presence key yet), not tested on the host
Date: 2026-12-31
Guide step: 1.3. Blueprint: 1.0.0, see [BLUEPRINT.md](../BLUEPRINT.md)

## Decision

**A mix of five repositories.** The operator's words: "Choose C".

| Repository | Holds | Visible to | Workflows |
| --- | --- | --- | --- |
| This one | Factory setup and decision records | Public | Off |
| Confirmation state | Operator list, Red Zone list, releases, requests, signatures, revocations | Public | Off |
| Work state | Work items, claims, holds, inbox, pause, short evidence record per merge, specs | Public | Off |
| Routines | Routine code on `main`, routine notes on a branch of its own with its own history | Public | On |
| Eval set | Golden tasks, hidden checks, reference solutions, honest work corpus | **Private** | Off |

Each product keeps its own repository. The first is glacier-backup ([0001](0001-first-product.md)). Names are chosen when the repositories are created.

## Options shown

| Option | Repositories | Secret stored at the host | One wrong setting exposes |
| --- | --- | --- | --- |
| A. All separate | 6 | Yes, a key for the routine | One record |
| B. Mostly branches | 3 | No | Several records |
| **C. Mix** | 5 | No | One record, or routine code and notes together |

C was chosen because [0002](0002-git-host-and-plan.md) allows no stored secret, and the important records still stand alone.

## How the layout answers SR1 to SR8

| Id | Answer | Rests on |
| --- | --- | --- |
| SR1 Write access grants no authority | Confirmations and specs count only with a presence signature | Factory's check |
| SR2 The routine writes notes only | Its token lives for one run and reaches the routines repository only. A rule on `main` there refuses it | Host: token reach and branch rule |
| SR3 A proposal starts no job | Workflows are off in every repository where a proposal can land. Proposals for the product stay on the operator's machine until they are merged | Host setting, and the factory never pushes proposals |
| SR4 Confirmation state has its own history | A repository of its own | Layout |
| SR5 A bad entry does not stop another record | Notes have a separate history, and so does the confirmation state | Layout |
| SR6 No quiet removal of history | Factories refuse to go back. Force-push and deletion are refused on every public record | Factory's check, then host |
| SR7 Only the merge identity changes the product | Rules on the product's `main` ([0002](0002-git-host-and-plan.md)) | Host, then the fetch check |
| SR8 Eval set apart and unreadable for normal work | A private repository. Only the operator and the test instance hold a credential | Host access control |

## To test in Part 3, step 1

With the routine's own token: change the routine code, start a job from a new workflow file, write to any record other than the notes. All must fail. Then: a proposal with a workflow file starts no job, and every credential of normal work is refused by the eval set.

**If the rule on `main` does not stop the routine,** the fallback is to split code and notes into two repositories. That needs a stored key, so it goes back to the operator.

## Cost

$0. Four repositories to create in Part 3, step 2, after asking the operator.

**Known quirk:** scheduled jobs in a public repository stop after 60 days without activity. The factory warns when notes stop arriving (F28).
