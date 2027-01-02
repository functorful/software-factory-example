# What is built, against the checks of blueprint 1.3.0

Checked on 2027-01-02 for [record 0008](../decisions/0008-blueprint-1.3.0.md). All tests ran in a fresh clone at the clean commit `9821345c5e2e816ab68e355cdec06e021a3797091ab050b5f7976e7d620fabdc`. No code, test or schema has changed since. Nothing was repaired here.

| Run | Result | Time |
| --- | --- | --- |
| `tests/run.py` | 375 of 375 passed | 17 min |
| `tests/evidence/attacks.py` | 34 of 34 as they must | 2 min |
| `tests/cells/attacks.py` | 45 of 45 as they must, with the firewall rule | 10 min |
| `tests/cells/demonstrate.py` | Ledger and manifest accepted by their verifiers | 11 s |

## Step 2.1

| Part of the check | Result | Shown by |
| --- | --- | --- |
| A changed entry is noticed | **Passed** | Cases 1, 2, 4 and 10 |
| A removed entry is noticed | **Passed** | Case 3 |
| A chain cut at the end is noticed | **Passed** | Case 5 |
| A chain rewritten whole is noticed against a head kept elsewhere | **Passed** | Cases 11 and 12, with a known head |
| The test shows that it is not noticed without one | **Passed** | The same cases, without a known head: accepted |
| A record from uncommitted code is refused | **Passed** | Cases 13 to 17, 29 and 30 |

## Step 2.2

| Part of the check | Result | Shown by |
| --- | --- | --- |
| A hostile script tries every way out and fails | **Passed** | Rows 1 to 23, 31, 33 and 34 with the guard. "Every way" is our own list, because the blueprint does not give one (F43) |
| Each try is logged | **Passed, by our reading** | The same rows. In a flood some tries are lost, and the ledger says that they were (F63). With the guard off only what arrives can be logged (F71) |
| It fails too with the guard switched off | **Passed** | Eleven rows with root in the cell, and row D with a hole in the firewall rule |
| An honest call to a stand-in provider succeeds | **Passed** | Rows 24 to 30, and the demonstration |
| "To try" 4: the same image digest twice | **Passed** | `test_same_bytes_twice`, `test_the_pinned_image_comes_out_again`. With our own script, not with the runtime's builder |
| "To try" 5: a limit on cells at once | **Passed, by our reading** | `test_two_cells_at_once_and_no_third`. The limit is ours, the runtime states none (F72) |
| "To try" 6: a clear error when a cell does not start | **Passed, by our reading** | `RefusedTest` in `tests/cells/test_cell.py`, and row 30. The errors are ours, the runtime gives none (F72) |

**No part failed, and none is "not shown".**

## Missing by a chapter, and not by the check

**The token of each run.** Chapter 3: "The gateway knows a cell by its network and by the token of its run." Ours knows it by its network only.

- **How serious:** low today. Each cell has its own network and its own listeners, each listener is tied to the bridge of its cell, and every other sender is refused and recorded. There is no key to spend yet. It is required before setup step 5, where a try from another account must fail "by address and token".
- **The repair:** a random token for each run goes into the cell through standard input, never on a command line. The agent gets it as its placeholder key. The gateway and the broker compare it with the token of that cell. A missing one is refused and recorded, a wrong one also counts as an attempt.
- **What it costs:** the first program in the cell changes, so the image and the hash of the network policy change, and the whole escape suite runs again.
- **Before 2.3?** It does not have to be. The operator made it the first task of 2.3, because that step changes the same code, and its key is the first real one.

## Formats that differ from the draft schemas

The blueprint calls its schemas first drafts that no factory has used. Ours stay. No difference breaks a rule of a chapter.

| Draft | Ours |
| --- | --- |
| `schema: ledger-entry/1` | `format: factory-ledger/1` |
| Times in whole seconds | In microseconds |
| No key for the run in the attribution, and no others allowed | `run_id`, which ties a cell to its run (F69) |
| The number of a try is text | A number |
| No text longer than 200 characters, a pattern for the operator's label | No such limits |
| `meter.reading` | Comes in 2.3 |
| A signature is an object with key, purpose and value, over the hash as text | An envelope with the content and its signature, over the content itself. It names no key, and the verifier is given one |
| Manifest: `run`, `harness_version`, `results`, `network_policy` | `run_id`, `harness` with name and version, `results_sha256`, `network_policy_sha256` |
| `kind` can be a test | No such kind |
| `setup.clean: true` | `factory_setup.state`, clean or dirty. The verifier refuses dirty |
| The sandbox as a whole can be "not applicable" | Each part of it can |
| The runtime in two fields, two values for the isolation level | One object with name and version. The level is free text in the manifest. The policy has the same value as the draft |
| A model has `served`, and a digest if it is local | Neither. Needed when models are called, and for a local one |
