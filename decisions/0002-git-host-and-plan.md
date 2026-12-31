# 0002: Git host and plan

Status: **decided by the operator**, not confirmed (no presence key yet), not tested on the host
Date: 2026-12-31
Guide step: 1.2. Blueprint: 1.0.0, see [BLUEPRINT.md](../BLUEPRINT.md)

## Decision

**GitHub, on the Free plan.** The factory's records are public, except the eval set.

> Both the factory and the product are open-source, so I'm not concerned with privacy of records. I'm only concerned that there will be no credentials available for anyone to see, and no way to exploit the repos and exfiltrate CICD secrets.

> I chose to go with the github free subscription for this factory

## Options shown

| Option | Cost a month | Why not |
| --- | --- | --- |
| **GitHub Free** | $0 | **Chosen** |
| GitHub Team | $4 per member | Recommended by the agent to protect private records. With public records it adds nothing the factory needs |
| GitLab Free | $0 up to 5 users | The product would have to move; no signed-commit rule |
| Self-hosted Forgejo | $0 licence, plus a server | Someone has to run, patch and back it up |

Public records remove the weakness the agent had counted against Free. GitHub's documentation, read today: rulesets and protected branches "are available in public repositories with GitHub Free and GitHub Free for organizations".

## How the host keeps each record apart

| Requirement | Held by |
| --- | --- |
| SR1 Write access grants no authority | The factory's own checks |
| SR2 The routine's credential writes notes only | The host's token for one run, limited to one repository, plus a branch rule. Settled in 1.3 |
| SR3 A proposal never starts a job | Workflows switched off wherever proposals land |
| SR4, SR5 Separate histories | The layout, 1.3 |
| SR6 No quiet rewriting of history | The factory's own checks, plus a rule against force-push and deletion on every public record |
| SR7 Only the merge identity changes the product | Rules on the product's main branch: one app may push, signed commits only |
| SR8 Eval set readable by operators and the test instance only | A private repository. The Free plan has no branch rules there, and only operators write to it |

The merge identity must be an app, because deploy keys are not in the documented list of who may pass a rule. The merge rule and the signature rule go in two separate rulesets, so that passing one does not skip the other.

## No secrets to find, none to steal

These rules answer the operator's condition. Each is tried in Part 3, steps 1 and 2.

1. **No stored secret in any factory or product repository,** nor an organisation secret they can read. Jobs use only the token the host issues for one run. What is not there cannot be stolen.
2. **Factory keys stay on the operator's machine.** No workflow ever needs one.
3. **Workflows run in two places only:** the routines and the product.
4. **The token is read-only by default.** A job that must write says so itself.
5. **Never used:** the triggers `pull_request_target` and `workflow_run`, and self-hosted runners. These are the known ways for an outsider's pull request to reach secrets or a machine.
6. **Every outside pull request needs approval** before its workflow runs.
7. **Outside actions are pinned to a full commit hash,** so a hijacked tag changes nothing.
8. **Secrets are looked for twice:** by the factory before each push, and by the host's own scanning and push protection.

**Never published, although the records are public:** addresses and settings of the backup machine, the person to call, full transcripts (chapter 3 keeps them on the machine anyway), and weaknesses that are not fixed yet.

### The product's workflows today

Read in full, not changed.

| Check | Result |
| --- | --- |
| Stored secrets used | None |
| Dangerous triggers | None |
| Token | Read-only, except the one job that publishes a release |
| Text from pull requests | Passed as data, never run as a command |
| Pinned actions | **No.** They use movable tags such as `v4`. A hijacked tag could reach the job that publishes. To be fixed before the factory's first merge |

## Cost

$0. Standard runners are free in public repositories, so routines cost nothing either.

## Still owed

The guide asks for a Deep evaluation. Only the desk stages could be done now (F4).

| Stage | When |
| --- | --- |
| Separation test and the eight secret rules, on scratch repositories | Part 3, step 1 |
| A budget of $0 set to stop usage | Part 3, step 2 |
| Exit drill: copy all records to another host | Before the first real product merge |

**Look again when:** a private product joins, prices or plan limits change, or the separation test fails.
