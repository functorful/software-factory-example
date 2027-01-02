# 0003: Layout of the factory's records

Status: **decided by the operator**, not confirmed (no presence key yet), not tested on the host
Date: 2026-12-31
Guide step: 1.3. Blueprint: 1.0.0, see [BLUEPRINT.md](../BLUEPRINT.md)
Updated: 2027-01-02, see the [note at the end](#note-of-2027-01-02-blueprint-130)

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

## Note of 2027-01-02: blueprint 1.3.0

The text above is as it was decided then. What applies now, decided in [0008](0008-blueprint-1.3.0.md):

- **The layout is tested before step 2.3.** Nothing is created before the operator says yes.
- **There is a sixth repository: shared evals,** used by several factories of the same operator. This factory keeps its own set beside it. Tasks from a product never go into the shared one.
- **The rules for it:** only the operator writes and approves. Each factory reads it at a fixed commit, named in its release. Moving to a newer commit is confirmed by the operator. A case that leaked is replaced in all factories. A hostile change is used up for the check whose author has seen it. A task that was shown never becomes held out. Results stay with each factory.
- **The shared one is to be public,** so SR8 does not hold for it. The factory's own set stays private, as in the row above, until the operator decides otherwise. Before the first case goes in, the operator looks up who can read and write.
- **The build agent does not read either set,** because it may build the checks that they test.
- **A routine writes one "I ran" note a day.** After two days without one, the factory tells the operator.

**Still owed**

| Check | Step | If it fails |
| --- | --- | --- |
| The separation test | Before 2.3 | Code and notes of the routines get a repository each. That needs a stored key, so it goes back to the operator |
| SR2, SR3, SR7 and SR8 on the real places | Setup step 2 | That record is not used |
| SR1, SR4, SR5 and SR6 | Setup step 7 | The release is not used |
