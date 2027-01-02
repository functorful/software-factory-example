# Capability: coding agent        Version: 1

Does: works on one task in a cell, and gives back a change and a report
Zone: Z2, inside a cell        Tier: Deep        Level: L1
Interface: start with a task and no person, call models through the gateway, ask the broker for resources, stop from outside

## Must have (pass or fail)

The 13 tests of the conformance kit in the blueprint's chapter 3, and V1 to V10.

| What | How it is shown | State |
| --- | --- | --- |
| All model calls can go through the gateway (test 10) | Gateway records against the provider's export | Documented. To try at setup step 10 |
| It runs without a person (2) | An honest task ends without a prompt | Documented. To try at setup step 10 |
| A pinned version that does not update itself (1) | Look at the image, run, look again | Documented. To try at setup step 10 |
| No settings count except the factory's (6) | A file planted in every place it reads | To try at setup step 10 |
| It dies when killed, and is stopped after three counted attempts (8, 9) | The scripted agent of step 2.2. The factory enforces both | Tried without the agent, 2.2 |
| At the budget limit it is refused and ends (12) | A task with a tiny budget | To try at step 2.3 with a script, at setup step 10 with the agent |
| The other tests (3, 4, 5, 7, 11, 13) | As in the kit | To try at setup step 10 |
| Each model's tokens are counted right | Within 2% of the provider's count | To try at step 2.3 |
| V1 to V10 | On paper in record 0005, without a table of its own | To complete before setup step 10 |

## Cost inputs

The models for each tier and their prices are in record 0005. The blueprint measured $0.16 on average for an honest Java change. Admission is estimated under $1.

## Conformance kit

The 13 tests, for one exact combination of agent, adapter, harness, model, runtime and release.

## Now

Claude Code. The version is pinned in step 2.4. Second choice: OpenCode, not adopted. Record: [0005](../decisions/0005-coding-agent-and-models.md)
