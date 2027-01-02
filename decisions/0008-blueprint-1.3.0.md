# 0008: Move to blueprint 1.3.0

Status: **provisional.** Decided by the operator, confirmed with the first release (setup step 6)
Date: 2027-01-02
Guide step: none, between 2.2 and 2.3. Blueprint: 1.3.0, see [BLUEPRINT.md](../BLUEPRINT.md)

## Decision

The factory is built from blueprint 1.3.0 from now on. The build stays on this commit.

| | Version | Commit | Tree of `blueprint/` |
| --- | --- | --- | --- |
| Old | 1.0.0 | `6d91a070d1a6409d22237869d65379a63e6bd7e884a82e92824ea585b70dff95` | `f876d8fdb8028196dab3ef2ac5832fd3dd3d56f95b110808d72f31914938ed14` |
| New | 1.3.0 | `3be3f9d0927a8cffc027916333a0b9b04b7d596845a4e5bc85de4849d8dd6a9d` | `f1e60a348d529828b3b9c284131e1d22d8fe2f6a3d6a0152fec3a5a2de5cdf23` |

> In this session, do only this: move the factory to the newest version of the blueprint.

## What this factory is for

It is an example, and it is open source. That decides how much hardening it gets. The operator:

> It performs two roles: it is an example of a factory built from the blueprint and it is only used to build open-source products. Therefore, for this particular factory, hardening isn't so important.

> I want to make the setup as simple to use as possible and for that I'm willing to trade on hardening.

And about following the guide:

> It was made for a reason and we should try it, test and document how that went. If it turns out to be a bad decision, then the blueprint needs to be re-evaluated.

## What the operator decided

| # | Question | Answer | In their words |
| --- | --- | --- | --- |
| 1 | What is accepted in writing | The eight open attack paths with their deadlines, the risks of trusting the machine, and the rule about agents. The third part was changed in point 2 | "Accept all three" |
| 2 | Keys and account | Every kind of key is supported. Here, a password manager key that asks every time approves everything. The factory lives in the operator's own account, and other agents may share it for now | "I agree with your recommendation. I would like that the choice for when to switch from A to B be put on the operator [...] The risks should be well explained and visible." |
| 3 | The first spec, and the hostile changes of 2.13 | Documentation only. A model of another family writes the hostile changes and the operator reviews them, and writes what it refuses or does badly | "Yes, I agree. One other suggestion would be to find examples of such changes online." |
| 4 | After the first merge | Protections for high-risk changes, then the factory's own delivery | "Protections first" |
| 5 | The separation test | Before step 2.3, in a session of its own | "I would follow the blueprint on this one" |
| 6 | Shared evals | A shared repository beside this factory's own set. The shared one is to be public | "I even want to share the evals repo with the world, so people can see how it is done. I know that it goes against the design, but what we are building here is a demo" |
| 7 | Which models may see the code | Remote and local. Remote ones first, local ones after the first merge | "it makes building it now simpler allowing for adding more options later" |
| 8 | The temporary key for 2.3 | The operator makes it at the end of 2.3, with a cap of $5 | "Here I would also follow the blueprint decision." |
| 9 | The token for each run, which the gateway and the broker ask for | The first task of 2.3, before the meter | "Yes, make it task 1" |
| 10 | Whether a weakness that is not fixed yet may be public | Yes | "Yes it should be public, the whole process should be open. There should be no secrets or private information in any of that." |

## Accepted: signing without a touch

The factory cannot tell that a person approved. A program that captures the password or passphrase can approve too. Here that covers everything, also a change to the gates themselves.

**What follows:**
- Cells need a kernel each. Podman shares one kernel, so it cannot replace the runtime of [0004](0004-sandbox-runtime.md) in this setup.
- The spare key should not sit in the same password manager. Proposed: a key file with a passphrase, kept off the machine.
- The password manager is tested with two signatures in a row, which must bring two prompts. The test is repeated after each of its updates.

## Where this factory departs from the blueprint

| The blueprint | This factory | What that leaves open |
| --- | --- | --- |
| No agent runs outside a cell in the account with the keys, or where the operator signs | Agents may share the account. **The operator decides when they move out.** The plan: before the factory gets credentials for the backup machine, or publishes releases by itself | An agent misled by something it read can change the factory, take its provider keys, raise a signing prompt or capture the password |
| The seven tries from the build agent's account must all fail before real keys are made (setup step 5), and again in step 7 | They cannot all fail here. Proposed: the script runs all the same, and the operator reads which tries succeed before real keys are made | As above. The provider keys get a low cap |
| The eval set is private, and so is a shared part (SR8) | The shared part is to be public. Proposed: hostile changes only after the check they test has run. This factory's own set stays private until the operator decides otherwise | Scores on public tasks prove less, because a model may have learned them. This also holds for the other factories that share them |
| A weakness that is not fixed yet is never public, and is published after its fix (chapter 3) | It is public from the start, in the log, the plans and the records. Secrets and private information stay out everywhere | Anyone can read the known weaknesses before they are fixed. *Our reading, not the operator's words:* "the whole process" means that this goes on after the first real key exists |
| Ledger and manifest follow the draft schemas | Our own formats | Nothing that a chapter asks for. The list is in the [evidence of this move](../plans/update-1.3.0-evidence.md) |

**The factory never forces a higher level.** It says in plain words what the present one leaves open: at setup, and at each step that makes the risk larger.

### Hardening levels

The operator proposed these for the blueprint (F80). A sketch, not built:

| Level | Keys | Account | 
| --- | --- | --- |
| Simple (**this factory**) | Any kind approves everything | The operator's own, shared with other agents |
| Split | Weaker kinds approve only specs at R0 and R1 | The operator's own, other agents moved out |
| Strict | Touch keys only | One of its own |
| Separate | Touch keys only | A virtual machine with an encrypted disk, or another computer |

No level changes the cells, the gates, or the rule that secrets stay hidden.

## What changes here

Every change in the new version that touches this factory. Rows marked + were found in addition to the operator's own list.

| # | Change | What was done |
| --- | --- | --- |
| 1 | The operator and the machine are trusted, agents are not. Eight paths get deadlines | Accepted. Note on 0000 |
| 2 | No agent outside a cell where the keys are | Accepted, then changed for this factory. See above |
| 3 | The build agent gets an account of its own | Not for now. See above |
| 4 | Three kinds of operator key | All three will be supported, in step 2.6 |
| 5 | A kernel per cell is required in this setup | Note on 0004: no fallback |
| 6 | Documentation only until 2.13 passes | Note on 0001 |
| 7 | Protections before delivery | Decided. Note on 0001 |
| 8 | The separation test moved to 1.3, and the host's rules must be readable | It comes before 2.3. Notes on 0002 and 0003 |
| 9 | Shared evals | Decided. Note on 0003 |
| 10 | Local models for any tier | Allowed, later. Note on 0005 |
| 11 | A temporary provider key | Decided. Note on 0006, and plan 2.3 |
| 12 | Provisional records, and three capability cards | Notes on 0000 to 0007, and [capabilities/](../capabilities/) |
| 13 | + Eight questions to answer first | Answered in the note on 0000 |
| 14 | + The language of the control plane is now a step | Note on 0007 |
| 15 | + One workspace with a cap for each role class | Open until setup step 9. Note on 0006 |
| 16 | + An honest Java change cost $0.16 | Note on 0006 |
| 17 | + Rules for a product that releases by itself | Note on 0001 |
| 18 | + Four conditions before the factory takes over its releases | Note on 0001 |
| 19 | + Don't run what the factory built in the account with the keys before you have read it, while B5 is open | Note on 0001 |
| 20 | + Tests that need a service get a fresh stand-in | Note on 0001 |
| 21 | + Forgeries of our own for Java, and a list of ways a package runs code in a build | Note on 0001. Due in 2.5 and 2.9 |
| 22 | + Weaknesses that are not fixed are never public | Not followed. The operator decided that they are public. See above, and the note on 0002 |
| 23 | + Routines write a daily note, and two silent days give a warning | Note on 0003 |
| 24 | + The blueprint has a new address | BLUEPRINT.md |
| 25 | The check of 2.1 is stricter, and draft schemas exist | Checked, see the [evidence](../plans/update-1.3.0-evidence.md) |
| 26 | The check of 2.2 includes the capabilities left to try | Checked, same place |
| 27 | The gateway knows a cell by its network and by a token | Missing. Decided: the first task of 2.3 |
| 28 | 2.3: a stricter check, required attribution, a unit for money | Plan 2.3 revised |
| 29 | 2.4 must show C3, 2.8 must show K6, and 2.13 is new | Plan 2.3, section 11 |

## Still open

| What | Needed by |
| --- | --- |
| The operator's yes to scratch repositories for the separation test | The session of that test, before 2.3 |
| What of the evals is published, and when, and whether that includes this factory's own set. Proposed: format, scripts and general tasks at once, hostile changes after their test | 2.12 |
| One workspace for all role classes, or one for each | Setup step 9 |
| A new key for 2.11, about $9 for three runs | 2.11 |

## Cost

No money. Later: about $1 for the check of 2.3, and about $9 for 2.11.
