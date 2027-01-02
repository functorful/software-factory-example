# 0006: Budgets

Status: **decided by the operator**, not confirmed (no presence key yet), not enforced yet (no gateway, no key, no spending)
Date: 2026-12-31
Guide step: 1.6. Blueprint: 1.0.0, see [BLUEPRINT.md](../BLUEPRINT.md)
Updated: 2027-01-02, see the [note at the end](#note-of-2027-01-02-blueprint-130)

## Decision

**The factory stops at $150 a month, and the provider stops at $200.** The operator's words: "Choose B", in answer to "Do you choose B, with the factory stopping at $150 a month and the provider at $200?".

| Budget | Per month |
| --- | --- |
| Building changes, reviews included | $70 |
| Intake | $15 |
| Testing the factory (evals, reviewer calibration) | $45 |
| Monitoring and incidents | $10 |
| Reserve, released only by the operator | $10 |
| **Factory total, enforced at the model gateway** | **$150** |
| **Cap at the provider** | **$200** |

| Other limit | Amount | Source |
| --- | --- | --- |
| One spec | $10 | Proposed here, chosen with option B |
| The first spec, about 10 tasks | $25 | As above. Chapter 8: an amount the operator is ready to lose |
| One try, until there is history | $2 | Our guess |
| One try, with history | 6 times the median of comparable tries | Chapter 8, G53 |
| One day, all work | $20, then the factory pauses | Our guess. It stands in for "three times the trailing baseline" until there is a baseline |
| Warning | 80% of any limit | Chapter 8, G6 |
| One extension per try | At most 15% | Chapter 8, G7 |
| Git host budget | $0, set to stop usage | Record 0002: public repositories use free runners |

These are limits, not forecasts. An operator still signs a limit for each spec.

## Options

| | A. Lean | **B. Middle** | C. Roomy |
| --- | --- | --- | --- |
| Building / intake / testing / monitoring / reserve | 15 / 5 / 20 / 5 / 5 | 70 / 15 / 45 / 10 / 10 | 220 / 40 / 80 / 30 / 30 |
| Factory stops at | $50 | $150 | $400 |
| Provider stops at | $75 | $200 | $500 |
| One spec / first spec | $5 / $15 | $10 / $25 | $20 / $40 |

## Where the numbers come from

- **A change:** $0.11 for a small merged change and about $0.10 for its review, measured in the blueprint's prototypes on small Python and TypeScript tasks with the previous models. This product is larger and written in Java, so the amounts assume $1 a change. **That is a guess.** At $1, $70 pays for about 70 changes.
- **Intake:** about $0.80 to $1.00 a spec (guess G103).
- **Testing:** two comparisons of the default golden set on the middle tier ($13 each), a weekly drift check (about $7 a month) and one full reviewer calibration (about $8) come to about $41.

## The cap at the provider

- The provider caps spending per workspace, not per key (F32). The factory gets **a workspace of its own, not the default one**: the provider says a cap on the default workspace might not count or stop some usage.
- Chapter 8 prefers one cap per role class. With one operator we start with one workspace for all classes. **Consequence:** the cap at the provider cannot stop one runaway class alone. The gateway does that.
- The operator creates the workspace, the cap and the key in Part 3 step 9. No agent does.

## The "Done when" check

"The numbers are written down, with a cap at the provider above them."

**Half passed.** The numbers are written down, and the cap is chosen above them. The cap is not set yet, because the workspace does not exist.

## Still owed

| What | When |
| --- | --- |
| Set the cap at the provider and see it refuse a call | Part 3 step 9 |
| Decide how 2.3 and 2.11 are checked before there is a key (F33) | Before 2.3 |
| Replace the guesses with our own prices | After the first spec |

**Look again when:** the first spec is done, a limit stops useful work, or a price or model changes.

## Note of 2027-01-02: blueprint 1.3.0

The text above is as it was decided then. What applies now, decided in [0008](0008-blueprint-1.3.0.md):

- **The check of 2.3 uses a real key.** The operator makes it at the end of that step, in a workspace of its own with a cap of $5, and deletes it afterwards. A call with the deleted key must be refused. That settles the second row of "Still owed". Step 2.11 gets another key. At the blueprint's price three runs cost about $9.
- **One workspace for each role class** is what the blueprint prefers where the provider can cap it. Above we chose one for all. Open until setup step 9, when the keys are made.
- **A better number for a change:** 20 honest Java changes cost $0.11 to $0.27 each, $0.16 on average, with Sonnet 5.6 at medium effort (guess G119). That was another product. Our guess of $1 stays until we have our own numbers, because it is on the safe side.
- **Agents share the account with the keys,** so the cap at the provider is what limits a stolen one.

**Still owed**

| Check | Step | If it fails |
| --- | --- | --- |
| The gateway refuses the next call at a limit | 2.3 | 2.3 is not passed |
| The provider refuses a call above a cap | Setup step 9 | No real key |
| One workspace, or one for each role class | Setup step 9 | One for each |
