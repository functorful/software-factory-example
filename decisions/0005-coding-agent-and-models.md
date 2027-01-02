# 0005: First coding agent, and a model per tier

Status: **decided by the operator**, not confirmed (no presence key yet), not admitted (the 13 admission tests run in Part 3 step 10)
Date: 2026-12-31
Guide step: 1.5. Blueprint: 1.0.0, see [BLUEPRINT.md](../BLUEPRINT.md)
Updated: 2027-01-02, see the [note at the end](#note-of-2027-01-02-blueprint-130)

## Decision

**Claude Code is the first coding agent.** The operator's words: "Claude Code", in answer to "Do you choose A, Claude Code with Haiku 5.5, Sonnet 5.6 and Opus 5.6?". The models below were part of that question. The operator did not comment on them separately.

| Tier | Used for | Model | Input, $ per million tokens | Cache read | Output |
| --- | --- | --- | --- | --- | --- |
| T0 | Anything a script or tool can do | None | 0 | 0 | 0 |
| T1 | Scouts, triage | `claude-haiku-5-5` | 0.10 (0.50 above 100,000 tokens) | 0.01 (0.05) | 0.50 (2.50) |
| T2 | Builders, first try; adversary, first try | `claude-sonnet-5-6` | 2 | 0.10 | 10 |
| T3 | Planner, spec chat, critic, judges, reviewer; builders after a failure with a new signature | `claude-opus-5-6` | 4 | 0.20 | 20 |

Prices were read from the provider's price page on 2026-12-31. The gateway needs them as a versioned price table (step 2.5).

## Conflict of interest

The agent that prepared this decision is a Claude model, from the vendor of the chosen candidate. Chapter 11 says such an agent never writes the candidate's record alone. The conflict was disclosed before the choice. **A second reader, a person or an agent from another vendor, is still owed** before admission.

## Options

| | Claude Code | OpenCode | A loop of our own |
| --- | --- | --- | --- |
| Gateway | Documented (`ANTHROPIC_BASE_URL`) | Documented (`baseURL`) | By design |
| Without a person | Documented (`claude -p`) | Shown in the blueprint's prototypes | Once built |
| Blueprint's escape tests | Passed, 2.1.346 | Passed, 1.19.6. Now at 2.7.0 | None |
| Licence | Proprietary | MIT | Ours |
| Models | Claude only | Many providers | Any |

Claude Code was recommended because the blueprint's costs and success rates were measured with it. OpenCode is the proposed second agent. It is not adopted.

## The "Done when" check

"Its traffic can go through your gateway, and it runs without a person."

**Yes from documentation and the blueprint's prototype. Not tried here:** there is no gateway yet, and trying it costs money.

## Rules that follow

1. The version is pinned in the cell image, and updates are blocked (`DISABLE_UPDATES`). The exact version is chosen in step 2.4. The blueprint tested 2.1.346, this machine has 2.1.358.
2. Traffic that is not a model call is switched off (`CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC`), and the cell has no route for it anyway.
3. The agent reads no settings from the product repository. The blueprint closed 15 places where it looks for them. `claude -p` runs hooks and starts servers from a project's folder without asking, so this matters.
4. Effort is set explicitly, at medium to start, as in the blueprint's measurements.
5. Calls go out with a pay-per-use key held by the gateway. No subscription login enters a cell.
6. The meter is the gateway. The agent leaves some background calls out of its own usage report.
7. The reviewer runs in a separate session from the builder.

## Risks that stay

- **One vendor writes and reviews.** Shared blind spots are likely (K9). Gates that use no model carry the weight.
- **One vendor can stop everything.** Chapter 8 asks for an ordered list of approved alternates per tier. There is none yet. Until there is, an outage or a refusal parks the task.
- The blueprint measured the previous models (Sonnet 5.5, Opus 5.5). Prices are the same, results may differ.

## Still owed

| What | When |
| --- | --- |
| Admission tests, estimated under $1 | Part 3 step 10 |
| Second reader for this record | Before admission |
| Alternates per tier | Before Part 3 step 10 |

**Look again when:** a price or model changes, the agent fails admission, or the reviewer misses planted mistakes.

## Note of 2027-01-02: blueprint 1.3.0

The text above is as it was decided then. What applies now, decided in [0008](0008-blueprint-1.3.0.md):

- **Local models are allowed too,** for any tier, and remote ones come first. After the first merge a local one may join: first as an extra reviewer that can only block, then for small jobs whose form a script checks, then for first tries at building. Each has to pass the tests of that role.
- **The price table is part of step 2.3,** and not 2.5.
- The reviewer stays on the strongest model.

**Still owed,** besides the table above

| Check | Step | If it fails |
| --- | --- | --- |
| Our count of tokens is within 2% of the provider's, for each model | 2.3 | 2.3 is not passed |
| The 13 admission tests, with each model | Setup step 10 | OpenCode is evaluated. It is not adopted |
| A second reader, a person or an agent of another vendor | Setup step 10 | No admission |
| Alternates for each tier, in order | Before setup step 10 | An outage stops the work |
| The reviewer finds planted mistakes | 2.11 | Another model is tried for that role |

The card: [coding agent](../capabilities/coding-agent.md).
