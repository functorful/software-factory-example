# Build log

One entry per session, written as things happen. Failures stay in. **[ours]** marks what is specific to our tools and would differ for someone else.

## Session 1, 2026-12-31: "Before you start" and Part 1

**Step:** "Before you start", then decisions 1.1 to 1.6. Nothing is built.

**Agent:** Claude Code 2.1.358, desktop app **[ours]**
**Model:** Claude Opus 5.6 **[ours]**
**Effort:** unknown
**Elapsed time:** about 1 hour 10 minutes, from about 16:16 to 17:23 CET, waiting for the operator included. Committing and publishing the result came after that, until about 17:42
**Model cost:** unknown

### The prompt, word for word

One change: an account name in the address is replaced by `[account removed]`, because the prompt itself asks for account names to stay out of this log.

````text
We're building an L1 software factory from this blueprint: https://github.com/[account removed]/software-factory-blueprint, folder blueprint/, version 1.0.0. This also tests whether the blueprint is good enough to build from.

Rules for the whole build:
- Use only the blueprint/ folder. Don't open prototypes/ or factory-prototypes/. If you're stuck without them, stop and tell me what is missing.
- Record the blueprint commit you use in this repo, and stay on it.
- Follow build-guide.md in order. Do one step at a time, show me the evidence for its "Done when" check, then stop and wait for me.
- Keep BLUEPRINT-FEEDBACK.md. Add every gap, contradiction, unclear instruction and assumption, with the chapter and what you did about it.
- Never create or use real factory keys or provider keys. Use throwaway test keys.
- Run attack tests only against this factory's own test cells, never against anything else.
- Ask me before spending money on models or creating accounts or repositories.

- This build is also the source for a public "How to build a software factory assisted by agents". Keep BUILD-LOG.md, with one entry per session:
  - the step, and the prompt I started the session with, word for word
  - the agent, model and effort used, elapsed time, and model cost if known (say "unknown", don't guess)
  - what I decided or confirmed, and what only a person could do
  - each correction I made, what caused it, and the instruction that would have prevented it
  - what the "Done when" check showed, including failed attempts
  - what the next person should do differently
- Write entries as things happen, and never tidy away failures.
- Mark what is specific to our tools, so the how-to can stay tool-agnostic.
- Keep secrets, account names, personal details and private product details out of both logs.
- Don't write the how-to itself, and don't change the blueprint repo.
- End each session by drafting the prompt for the next one in NEXT-PROMPT.md. I'll edit it before I use it.

In this session, do only "Before you start" and Part 1. Read README.md, build-guide.md and chapters 1 and 2 in full, and other chapters when a step needs them. Take me through decisions 1.1 to 1.6 one at a time, each with the options, your recommendation and its cost. Write a decision record for each one I make. Don't build anything yet.

End with a plan for step 2.1 that a fresh session can follow from this repo alone.
````

### What happened

- Fetched the blueprint with a sparse checkout of `blueprint/` only, so the two forbidden folders were never written to disk. Recorded the commit in BLUEPRINT.md.
- Read the README, the build guide and chapters 1 and 2 in full. Then chapters 3, 8 and 11, the platform prices, the guesses and the evidence summary, because Part 1 points to them.
- Failed attempt: asked for five long chapters in one reply. The tool cut the result, so they were read again in smaller parts. **[ours]**
- Failed attempt: tried to read the git host plan with its command-line tool. It asked for authorisation, nobody answered, and it timed out. Not tried again. **[ours]**
- Wrote 13 feedback items before the first decision.
- Prepared 1.1: listed the repositories next to this one and compared the ones with tests. Two small public services stood out. Ran both test suites in throwaway copies: all passed, first normally and then in the build tool's offline mode. That is not the same as a cell without network, which comes later.
- Slip: the survey counted files in every neighbouring repository, and one of them is a full local copy of the blueprint. So it read file counts and the top-level folder names there, off-limits folders included. No file inside them was opened.
- After the choice: read the chosen product, ran its unit tests in a throwaway copy (221 of 221 passed, also offline), and read chapter 4's risk levels. Its integration tests were not run, because they need a container service.
- Rewrote record 0001: tests, release, deployment and monitoring are automatic, in the order chapter 9 allows. Read chapter 9 for this.
- Prepared 1.2: read the git host's documentation and price page of today. Three differences from the blueprint's price page (F23 to F25). **[ours]**
- Read the product's two workflows for ways to steal secrets. None found. One weakness: outside actions are not pinned to a fixed version. **[ours]**
- Prepared 1.5: read the provider's prices, spending caps and terms, and the documentation of two coding agents. The agent doing this comes from the vendor of one candidate, and said so (F31). **[ours]**
- Prepared 1.6: worked out three sets of monthly amounts from the blueprint's measured prices. The price of a change to this product is a guess, because nothing like it was measured (F34).
- Before writing the plan for 2.1: tried its two uncertain parts in a scratch folder with a throwaway key. Signing with the machine's own tools works. The usual git command for "is anything uncommitted" missed four of the cases tried, so the plan lists them (F35). **[ours]**
- Wrote the plan for 2.1 and the draft of the next prompt. Compared all 14 quotes in the plan with the pinned blueprint by script: all match. Nobody but the agent that wrote the plan has read it yet.
- Committed the result on a branch and pushed it, when the operator asked.
- Failed attempt: opening the pull request. The host's command-line tool gets its token from a password manager that wants a person's approval, and the agent's shell cannot show that request. The operator then ran the command by hand, and the host refused the token as invalid. Pushing worked all along, because it uses another sign-in. **[ours]**
- Changed the draft of the next prompt after the operator asked what it still needed: it did not say where to start, and it allowed commits only on request, although step 2.1 cannot show its check without commits.
- Found while preparing 1.1: both services tag and publish an image on every push to their main branch, so a merge by the factory would also be a release (F16). **[ours]**

### Decided or confirmed by the operator

- **Before you start:** accepted the ten uncontrolled attacks and the agent rule, and confirmed that both accounts can carry a spending cap. Words used: "I accept and confirm".
- **1.1, product:** chose the backup tool, the largest of the four options, against the agent's recommendation of a smaller service. Then confirmed the data classes and limits, and rejected three conditions that added manual work. The factory is to do the whole life cycle, deployment and monitoring included, with a machine on the local network as the place to deploy and test.
- **1.2, git host:** the free plan of the present host, with public records. The condition: no credentials visible, and no way to steal pipeline secrets. **[ours]**
- **1.3, layout:** a mix of five repositories, as recommended. Routine code and notes share one, so that no secret has to be stored at the host.
- **1.4, sandbox runtime:** the one with a kernel per cell, as recommended. **[ours]**
- **1.5, first coding agent:** the recommended one, with a small, a middle and a large model from the same vendor. **[ours]**
- **1.6, budgets:** the middle of three sets, as recommended. The factory stops at $150 a month and the provider at $200.

### What only a person could do

- Accept the ten uncontrolled attacks and the agent rule.
- Confirm that the git host and model provider accounts can carry a spending cap.
- Say what the factory is for: which product, how much automation, and whether records may be public.
- Choose in each of the six decisions, and set the amounts of money.
- Still to come: have someone who is not a model from the chosen vendor check the record of the coding agent (F31).

### Corrections by the operator

| Correction | Cause | Instruction that would have prevented it |
| --- | --- | --- |
| 1.1: another product than the one recommended | The agent ranked by small size and low harm, and called the backup tool the most important product without asking. The operator's own criteria were never asked for, and the reason is not known | "The first product is X", or "ask me what I want from the first product before you compare" |
| 1.1: three manual conditions rejected (a person starts releases, keeps real machines on tried versions, runs the integration tests) | The agent took the guide's stopgap "a person ships" as a rule, and did not read the chapter on delivery before proposing conditions about delivery | "The factory does the whole life cycle, from spec to monitoring. Propose manual work only as a last resort, and say when it ends" |
| 1.2: the free plan instead of the recommended paid one | The agent followed the blueprint, which takes the records to be private, and did not ask whether they are | "The factory and the product are open source. Records may be public. Secrets may not" |

### "Done when" checks

| Step | Result |
| --- | --- |
| Before you start | First: open, waiting for the operator. The guide gives no check here (F1), so we used our own |
| Before you start | **Passed** on our own check. The machine is present, both acceptances are recorded, and the spending caps are confirmed by the operator but not tested |
| 1.1 | First: open, because the operator sets the data classes and had not confirmed them |
| 1.1 | **Passed.** Each folder has a data class, confirmed by the operator |
| 1.2 | **Passed on paper.** Record 0002 says how the host keeps each record apart. Nothing was tried on the host; that is Part 3, step 1 |
| 1.3 | **Passed on paper.** Record 0003 answers each of SR1 to SR8. The eval set is a private repository of its own |
| 1.4 | **Partly shown.** Three of the six capabilities are answered from documentation and the blueprint's prototype. Three cannot be shown without starting a cell (same digest twice, limit on cells, clear error), and wait for 2.2 |
| 1.5 | **Passed on paper.** The agent's documentation covers a gateway and running without a person, and the blueprint's prototypes did both. Not tried here: there is no gateway yet, and a try costs money |
| 1.6 | **Half passed.** The numbers are written down, with a chosen cap at the provider above them. The cap itself is not set, because the workspace does not exist until Part 3, step 9 |

### What the next person should do differently

- Say in the first prompt how much of the life cycle the factory should do by itself. The guide starts with a person who ships.
- Say early whether the records may be public. It changes the choice of plan and layout.
- Name the first product, or what you want from it, in the first prompt.
- Check early how much of the product is at low risk. A larger product can leave little that a young factory may touch.
- Have the plan and spending limits of the git host and the model provider at hand before starting. An agent cannot see them.
- Before choosing the first product, read what its pipeline does on a push to the main branch, and run its tests offline.
- Set aside reading time: Part 1 rests on about 44,000 words.
- Decide on the language of the factory's own code together with Part 1. The guide does not ask for it, and the first component needs it (F37).
- Before the first session, check that the agent can push and open a pull request with the sign-in it will use.
- If the agent that helps you comes from the vendor of a tool you compare, ask for a second reader before you choose.

## Session 2, 2026-12-31: step 2.1, evidence ledger and run manifests

**Step:** 2.1 only, on the branch `step-2.1`.

**Agent:** Claude Code 2.1.358, desktop app **[ours]**
**Model:** Claude Opus 5.6 **[ours]**
**Effort:** High, as the operator said. The agent itself sees only a number, 8 **[ours]**
**Elapsed time:** about 32 minutes, from 17:45 to 18:17 CET. Three reviews were answered later, until about 22:20
**Model cost:** unknown

### The prompt, word for word

It was given twice with the same words, see "What happened".

````text
We're building an L1 software factory in this repository from a public blueprint. BLUEPRINT.md says which one and pins the commit. Part 1, the decisions, is done. In this session, do only step 2.1: the evidence ledger and run manifests.

Start from an up-to-date `main`, on a new branch called `step-2.1`.

Read first, in this order:
1. decisions/, all records
2. plans/2.1-evidence-ledger.md, the plan for this step
3. BLUEPRINT-FEEDBACK.md and the last entry of BUILD-LOG.md

I agree with the choices in section 3 of the plan, including Python without packages. Record the language as decision 0007.

What I want from the factory:
- It does the whole life cycle by itself, from spec to deployment and monitoring. Propose manual work only as a last resort, and say when it ends.
- The factory and its first product are open source, so records may be public. Secrets and credentials may not be visible anywhere, and there must be no way to steal the secrets of a pipeline.
- Prefer free tools when they are good enough.
- Ask for my criteria before you recommend something, if you don't know them.

Rules for the whole build:
- Use only the blueprint/ folder of the blueprint. Don't open prototypes/ or factory-prototypes/. If you're stuck without them, stop and tell me what is missing.
- Stay on the pinned commit.
- Do one step at a time, show me the evidence for its "Done when" check, then stop and wait for me.
- Keep BLUEPRINT-FEEDBACK.md. Add every gap, contradiction, unclear instruction and assumption, with the chapter and what you did about it.
- Never create or use real factory keys or provider keys. Use throwaway test keys.
- Run attack tests only against this factory's own test data and test cells, never against anything else.
- Ask me before spending money on models or creating accounts or repositories.
- Commit on that branch as you finish each task. Don't push or open a pull request until I say so.
- Don't change the blueprint repository.

Keep BUILD-LOG.md, with one entry per session. It is the source for a public how-to, which you don't write. An entry has:
- the step, and this prompt word for word
- the agent, model and effort used, elapsed time, and model cost if known (say "unknown", don't guess)
- what I decided or confirmed, and what only a person could do
- each correction I made, what caused it, and the instruction that would have prevented it
- what the "Done when" check showed, including failed attempts
- what the next person should do differently
Write entries as things happen, and never tidy away failures. Mark what is specific to our tools. Keep secrets, account names, personal details and private product details out of both logs.

Follow the plan's order of work, tests first. End with the evidence in section 8 of the plan. Then write a plan for step 2.2 that a fresh session can follow from this repository alone, and draft its prompt in NEXT-PROMPT.md. I'll edit it before I use it.
````

### What happened

- The session was started in a mode that only allows planning. The agent read the records there and started to prepare a second plan, although the plan for this step existed. The operator stopped it and gave the same prompt again with that mode off. **[ours]**
- Slip: the script that was stopped also asked for the names of the top-level folders in the full copy of the blueprint next to this repository, off-limits folders included. No result came back. After that the agent used only a fresh sparse checkout, made with the commands in BLUEPRINT.md. Its tree hash matches.
- Checked the hash rule against the blueprint's own examples: the spec and plan examples hash to exactly the values that the task example quotes. The plan example became our test value.
- Tests first for each part: each test file failed before its code existed.
- One wrong expectation in a test of signing: given a public key, `ssh-keygen` finds the private one next to it and signs with that. Harmless, so the test was changed, not the code. **[ours]**
- Found on re-reading the ledger code: it wrote the line first and signed the head after that. A key that cannot sign would have left a stray line. Now it signs first, and a test covers it.
- Killed the program before, halfway through and after every write, flush and rename. No entry that was reported as written got lost. **A killed program is not a power cut:** the operating system still writes what it holds. That part rests on the flush call and was not tested.
- Failed attempt: the first try to hide changes from git ran nothing, because the shell does not split a variable into words. Repeated as a bash script. **[ours]**
- That second try found five more ways to hide a change from git, all missing from the plan (F38). The check now compares the files with the commit itself.
- A test compares each schema with the code: every field damaged in ten or more ways, and both must give the same answer.
- The line count showed five cases without a test (deep nesting that is closed, a copy without a lock file, a shortened commit hash, a broken git index, no repository at all). Tests were added. None of them found a fault.
- Broke the code on purpose in scratch copies, 64 times, one spot each. 61 were noticed. Two of the other three were checks that `ssh-keygen` makes too, so they were removed. The third was the file lock, whose test had been left out for speed. On its own that test does notice.
- Failed attempt: the first try to remove the lock changed nothing, because this machine has another `sed` than expected, and the test passed. It was repeated after making sure that the change was there. **[ours]**
- Showed the evidence at the real commit `eb15061`: the demonstration of section 8 and all 31 cases.
- For the plan of 2.2: read chapters 3 and 6 in full, parts of 1, 2, 7, 8, 10 and 11, the evidence page, and the runtime's own help and networking page for 1.8.0. No cell and no container service was started. Compared all 17 quotes in the plan with the pinned blueprint by script: all match.
- Found on re-reading that plan: two tasks opened a cell without the firewall rule, which another line forbids. Now a switch in the test code allows it. Nobody but the agent that wrote the plan has read it yet.
- Failed attempt: opening the pull request, for the same reason as in session 1. The branch was pushed without trouble. The host's command-line tool gets its token from a password manager that needs a prompt, and the agent's shell has none. The app does not let the agent type into the operator's terminal in this mode either. So the operator has to run that one command. **[ours]**
- The operator ran it, picked the token by hand, and the pull request opened. GitHub had refused the token in session 1.
- A review was posted on the pull request, with six findings. All six were right, and the agent repeated the first four before it changed anything:
  1. **A real hole.** Someone without the key could put back only an older head. The next write then set the signed entries after it aside, as if a crash had left them, and signed that with the real key. The ledger was accepted without a word. Now more than one line after the head is refused, and every entry about lines set aside gives a notice. One line looks the same as a crash, so it is still set aside, but with the notice.
  2. A refusal that the ledger could not record gave the wrong reason, and left no entry. Fixed for a bad run label and for a file named with only spaces.
  3. The command line showed a Python error for files it cannot read. Now it says `refused: cannot-read`.
  4. A failed creation left a half-made folder behind. Now it signs first and cleans up.
  5. No checks run on the host. Not changed: workflows are off here by decision 0003, so this is the operator's choice. The code now does stop with a clear message on a Python older than 3.12.
  6. Field names were repeated as text. They now stand once, in `control_plane/evidence/names.py`, and the tests use the same ones.
- Why the agent missed the first one: its tests put back the ledger and the head together, or added lines without the key. No test put back the head alone.
- After the fixes: 136 tests passed, and 32 of 32 cases.
- Failed attempt: the first commit of these fixes. The program that signs commits refused twice and needed the operator, and the agent at first reported the commit as done, because the last command in the line had succeeded. It saw the mistake in the history right after. **[ours]**
- A second review came from the host's own review program, with two findings and two smaller points. All four hold:
  1. A writer that had the ledger open looked only at the last entry, as the plan said, so it signed on after a change to an older one. The change was found later, by the verifier or at the next opening. Now the writer remembers a hash of the whole file and the last head. If either differs, it reads everything again, and its own last entry must still be there. So it also refuses an old copy that is put back while it runs.
  2. A ledger could be made with a public key of another pair. While repeating this, the agent found a worse case: opening a good ledger with a wrong private key and writing once would have signed a head that nobody can check. Now each new head is checked with the public key before anything is written.
  3. Not changed: a time such as February 31 is accepted. Only someone with the key could write it.
  4. Not changed: one git command runs twice for each run. It costs a little time and nothing else.
- Cost of these fixes: one more call of `ssh-keygen` for each entry, from about 30 to 37 ms in one rough measurement on this machine.
- After these fixes: 143 tests passed, and 34 of 34 cases. Broke the new code on purpose in eight ways: seven were noticed. The eighth only made it slow, and has a test now.
- Failed attempt: the first try to show that this test works ran no test at all, because the changed file had not reached the scratch copy. Repeated after making sure that it had. **[ours]**
- After that the operator asked for the two smaller points as well. A time must now exist: February 31, hour 24 and second 60 are refused, by the code and by the schemas. Many schema tools do not check `format` unless they are told to, so the code stays the real check. The git command now runs once. 147 tests passed, and 34 of 34 cases.
- A third review, at `a93713a`, repeated the earlier findings and found them fixed. It called the work ready to merge, with two small things left. Both were right:
  1. A run took its own private key. With another key than the ledger's, it returned and recorded a manifest that the ledger's public key refuses. The plan says one key per machine signs both, so a run no longer takes a key: the ledger signs, and checks each signature before anything is written.
  2. The text of the pull request still gave the evidence of an old commit and left out one known limit. The agent wrote a new text. The operator has to put it in place, for the same reason as when opening the pull request. **[ours]**
- Why the agent missed the first one: it fixed the same mistake for the ledger's head and did not look for other places that sign.
- The reviewer also ran the tests on Python 3.14.11: all passed. 3.12 and 3.13 are allowed but were not tried.
- Repeated the demonstration of section 8 at `e1b3f93`, with a new throwaway key: the same four results as in the table below. 148 tests passed, and 34 of 34 cases.

### Decided or confirmed by the operator

- **Language:** Python without packages, recorded as 0007. **All other choices** in section 3 of the 2.1 plan, in the same sentence.
- **Commits:** one for each finished task on the branch. No push and no pull request without a word from the operator.
- **The evidence:** the operator ran the attack command themself, on the same machine: 31 of 31. After that they asked for the push and the pull request.
- **For 2.2:** all choices in section 3 of its plan, including a system service, installed once, that loads the firewall rule after each restart. The two downloads are allowed. For the password and the restart, the agent says when it needs them and waits for a moment that suits the operator.

### What only a person could do

- Agree to the choices, and switch the session out of the planning mode.
- Open the pull request, because the sign-in asks a person. **[ours]**
- Still to come: review the code of 2.1. The guide asks for it for every component until the factory builds itself (F3).
- Still to come in 2.2: type the administrator password once, and restart the machine once.

### Corrections by the operator

| Correction | Cause | Instruction that would have prevented it |
| --- | --- | --- |
| Stopped the agent and gave the same prompt again, with the planning mode off. No reason was given | The session started in a mode that forbids changes, and the agent followed it although the prompt asked for work and a plan existed | None in the prompt. Before starting: "start in a mode that lets the agent work". Now in NEXT-PROMPT.md **[ours]** |

### "Done when" check

"A changed entry is noticed. A record from uncommitted code is refused".

| What was tried, at commit `eb15061` with a throwaway key | Result |
| --- | --- |
| A ledger, before and after one changed character | Accepted, then refused: `hash-mismatch at entry 0` |
| A run from the clean commit | Signed, and accepted by the verifier |
| The same after one space was added to a control plane file | The signer refuses: `uncommitted-change`. The ledger records it, and there is no manifest |
| A manifest that says dirty, signed with the right key | The verifier refuses: `tree-not-clean` |
| The 28 cases of the plan, and three more | 31 of 31 as they must, each for the reason named |
| Old copy put back, or everything rewritten with the key | **Accepted** when nothing else is known. Noticed only against a head recorded elsewhere, which starts in 2.4 |
| Lines the tests do not reach | 13 of 945 when it was last counted, two small checks were removed after that. Nine run only in programs that the tests start. One is the flush on Linux. Three guard against a file that changes during the check |

**Passed.** Not shown: a real power cut, any other computer than this one, and any system other than macOS.

### What the next person should do differently

- Start the session in a mode that lets the agent work. **[ours]**
- Do not trust `git status` as the answer to "is this code committed". Compare the files with the commit.
- Ask which code must be committed: the script that calls the factory counts too.
- After the tests pass, break the code on purpose, one spot at a time. It takes minutes and says more than a count of lines.
- Make sure that a trick or a breakage really happened before you trust the result. Twice in this session a command did nothing, and the result looked fine.
- For every pair of files that belong together, put back an older copy of each one alone, and then let the factory write.
- After fixing a mistake, look for every other place that does the same thing.
- Read the evidence page of the blueprint too, not only the chapters that the guide names (F44).

## Session 3, 2026-12-31: step 2.2, cells, model gateway, resource broker, firewall rule

**Step:** 2.2 only, on the branch `step-2.2`.

**Agent:** Claude Code, desktop app **[ours]**
**Model:** Claude Opus 5.6 **[ours]**
**Effort:** High, as the operator said. The agent itself sees only a number, 8 **[ours]**
**Elapsed time:** started 22:45 CET. Tasks 1 to 7 took until about midnight. The rest was done on 2027-01-01, until about 19:30, with long waits for the operator, one restart of the app and one of the machine. The review took the rest of that evening, much of it runs of the whole suite
**Model cost:** unknown

### The prompt, word for word

It was given twice with the same words, see "What happened".

````text
We're building an L1 software factory in this repository from a public blueprint. BLUEPRINT.md says which one and pins the commit. Part 1, the decisions, and step 2.1, the evidence ledger, are done. In this session, do only step 2.2: cells, model gateway, resource broker and host firewall rule.

Start from an up-to-date `main` that holds step 2.1, on a new branch called `step-2.2`.

Read first, in this order:
1. decisions/, all records
2. plans/2.2-cells-gateway-broker-firewall.md, the plan for this step
3. BLUEPRINT-FEEDBACK.md and the last entry of BUILD-LOG.md

I agree with the choices in section 3 of the plan, including the small system service that I install once, so that the firewall rule survives a restart.

Answers to the plan's other two questions, so don't ask them again:
- Starting the container services, and downloading the kernel and one base image: yes.
- The administrator password and the restart: tell me when you need each one, and then wait. I'll do it at a moment that suits me. Before you ask for the restart, commit your work and write in BUILD-LOG.md where to go on, because the restart ends the session.

For the log, the effort setting of this session is: High.

What I want from the factory:
- It does the whole life cycle by itself, from spec to deployment and monitoring. Propose manual work only as a last resort, and say when it ends.
- The factory and its first product are open source, so records may be public. Secrets and credentials may not be visible anywhere, and there must be no way to steal the secrets of a pipeline.
- Prefer free tools when they are good enough.
- Ask for my criteria before you recommend something, if you don't know them.

Rules for the whole build:
- Use only the blueprint/ folder of the blueprint. Don't open prototypes/ or factory-prototypes/. If you're stuck without them, stop and tell me what is missing.
- Stay on the pinned commit.
- Do one step at a time, show me the evidence for its "Done when" check, then stop and wait for me.
- Keep BLUEPRINT-FEEDBACK.md. Add every gap, contradiction, unclear instruction and assumption, with the chapter and what you did about it.
- Never create or use real factory keys or provider keys. Use throwaway test keys.
- Run attack tests only against this factory's own test data and test cells, never against anything else. That includes other machines on my network and real addresses on the internet.
- Never ask me for the administrator password, and never run anything with administrator rights yourself. Show me the script, and I run it.
- Ask me before spending money on models or creating accounts or repositories.
- Commit on that branch as you finish each task. Don't push or open a pull request until I say so.
- Don't change the blueprint repository.

Keep BUILD-LOG.md, with one entry per session. It is the source for a public how-to, which you don't write. An entry has:
- the step, and this prompt word for word
- the agent, model and effort used, elapsed time, and model cost if known (say "unknown", don't guess)
- what I decided or confirmed, and what only a person could do
- each correction I made, what caused it, and the instruction that would have prevented it
- what the "Done when" check showed, including failed attempts
- what the next person should do differently
Write entries as things happen, and never tidy away failures. Mark what is specific to our tools. Keep secrets, account names, personal details and private product details out of both logs.

Follow the plan's order of work: the tries of section 5 first, then tests first. Stop after task 7 and show me where you are. Go on when I say so. End with the evidence in section 8 of the plan. Then write a plan for step 2.3 that a fresh session can follow from this repository alone, and draft its prompt in NEXT-PROMPT.md. I'll edit it before I use it.
````

### What happened

- The session was again started in the mode that only allows planning. The agent began to read. The operator stopped it, switched the mode off and gave the same prompt again. NEXT-PROMPT.md had said so in its first lines, which are not part of the prompt. **[ours]**
- `main` on the machine did not hold step 2.1 yet, the one on the host did. Fetched, moved `main` forward, and made `step-2.2` from it. All 148 tests passed before anything was added, in 153 s.
- **The plan was wrong about the machine.** It says that the container services are not running and that no cell was ever started. They were running, with a build container and three images of other work in the operator's own account. Two more accounts on the same machine ran cells of their own at the same time. The agent used its own names and networks, did not use the shared build container, did not change the default kernel, and left the services running.

### The tries of section 5

By hand, on throwaway cells. Host targets were only listeners that the agent had started itself.

| # | Seen |
| --- | --- |
| 1 | Not tried: the services were already running. The kernel was already there. It is pinned by its own SHA-256 and given to each cell with `--kernel`, so the machine's default is not touched |
| 2 | Not tried with `container build`, because the build container belongs to other work. Our own script writes the image instead, see task 3 |
| 3 | The cell sees the host at the first address of its network, at a private IPv6 address and at a link-local one. **It reaches every service of the host that listens on all addresses, also through the host's address on the local network.** A service that listens only on 127.0.0.1 is not reached. Port 53: something of the system listens there. It gave no answer to three questions over UDP, and TCP got no connection. Whether it passes a question on cannot be seen without administrator rights |
| 4 | The bridge appears with the first cell and goes away with the last. It gets the lowest free number from 100 up. **Other work takes numbers from the same range:** `bridge100` and `bridge101` were not ours |
| 5 | The control plane can listen on the bridge's address. **Not on port 53:** permission denied on that address, and taken on all addresses. So the name server gets another port |
| 6 | **Not known.** `pfctl` needs administrator rights even to check a file without loading it. Moves to task 9 |
| 7 | Yes. The kernel has nf_tables with log, reject and address translation, and the log can be read from a program |
| 8 | Refused by the host (connection reset) on all 1,105 ports tried. The runtime's own service in the guest cannot be reached from inside either (no such device). The other ports: in the suite of task 8 |
| 9 | A program that ignores every signal, with five children: `kill` 0.09 s, `delete` 0.07 s, `delete --force` 0.10 to 0.15 s |
| 10 | Always exit code 1 and a text. A name that is taken, a missing network, too little memory (under 200 MiB) and a missing program are told apart only by the text. **A missing image is looked for on the internet.** **4 TB of memory is accepted.** A missing volume is made without a word, with 512 GB |
| 11 | Start 0.5 s, for one cell and for a second one beside it. 17 to 20 MiB in use with an idle Python |

Also seen, and not asked by the plan:

- **Forged addresses arrive.** With the right to build packets, a cell sent from another address of its network, from a foreign network and with another MAC. The host accepted all three. A packet to the address of *another* cell's bridge did not arrive, forged or not.
- A listener can be tied to one bridge (`IP_BOUND_IF`). The honest cell still reaches it.
- The gate can be a line on the cell's standard input, which only the control plane holds.
- `--read-only` binds the cell, not the runtime: `container cp` still writes into the root file system from outside.
- What is in a `--tmpfs` folder is lost with the kill, and `container export` leaves volumes out. A volume survives, and a second cell without a network can read it out as an archive.
- **If the program that started a cell is killed, the cell goes on.** The factory has to look for leftovers when it starts.
- Slips of the agent: the first IPv6 try passed two addresses as one word, the second found its port in use, a third used the Linux number for IPv6 on macOS. The fourth worked. **[ours]**
- Slip: the try with a missing image asked the public image registry for a made-up name. Harmless, but it left the machine. Later tries use names that cannot be looked up.

### Task 3: the cell image

- Our own script writes it from the pinned base image. Built twice, the bytes are the same, and the digest is the one that the runtime shows. A test builds it again from the real base image each time and compares it with the pinned digest.
- The name of the image cannot be looked up on the internet, so a missing image is an error and not a download.
- The guard was tried in a real cell before anything else was built on it. Three faults turned up:
  - A try over IPv6 failed before there was a packet, so nothing was logged. There is now a route that leads into the filter.
  - Refused system calls were not logged. The kernel writes them to its own log now, and the guard reads that. The kernel limits this to about ten lines in five seconds, so many tries at once are counted too low.
  - One try over IPv6 was counted twice. The guard now answers it with a reset.
- A scan of 3,000 ports was logged without a loss.

### Tasks 4 to 7

The order was 5, 6, 4, 7: the gateway, the broker and the name server do not need a cell, and the life of a cell needs them.

- **Task 5, the gateway.** Read from the provider's own documentation of today. It showed a way out that the blueprint does not name: a picture or a document in a permitted call can be given as an address, and then **the provider** fetches it. The gateway refuses that, at every depth. (F55)
- **Task 6, the broker and the name server.** One kind, a small catalogue of test texts. All other kinds are refused with their code.
- **Task 4, the life of a cell.** Create, check from outside, probe, guard, gate, watch, kill, keep the workspace, remove. The factory's own code opens no gate while the firewall rule is missing, and a test shows this. The switch for the tests is in `tests/cells/support.py` and nowhere else.
- **Task 7, an honest cell.** It calls the model, whole and as a stream, and gets a text from the broker. Zero counted attempts. Rows 24 to 30 of the plan pass.

All tests: 262 passed in 294 s, on real cells. One more was added after that, and all 263 passed again.

**What did not work at first:**

| What | Cause | Found by |
| --- | --- | --- |
| Two doors with the same port became one, without an error | The agent kept them in a table with the port as its key | The test for a port that is taken |
| Now and then a cell ended with "not found" while it was cleaned up, about one run in four. The rest of the cleaning was then skipped, and the entry in the ledger too | The helper cell that copies the workspace removed itself a little later than it ended | Errors in runs that had nothing to do with the change under test. The first full run had passed |
| The name server heard packets from another interface | On macOS, tying a socket to an interface keeps out connections, but **not single UDP packets**. The tries of section 5 had looked at TCP only | A new test. The server now looks at each packet |
| A cell that nobody waited for kept its ports after the control plane had closed | Not thought of | One broken line made nine other tests fail |
| Ten of 30 lines broken on purpose were not noticed by any test. Among them: the check of the provider's certificate, a redirect, the size of an answer, the tie to the interface | Tests that asked only whether something failed, and not why | Breaking the code on purpose. All ten are noticed now, and so are three more in the code of the cells |

- **Commits failed.** Each commit is signed, and the signing program did not answer without the operator. The agent did not go around it. The work of tasks 3 to 7 waited uncommitted. **[ours]**

**Known limits after task 7:**

- The gateway looks for the key in each part of an answer. A key that is split over two parts of a stream would not be found. The cell never has the key, so it cannot ask for it.
- The test of the certificate looks at the settings. No encrypted connection was made, because there is no provider yet.
- Without the firewall rule a cell can reach the host until the guard is up. Only our own first program runs then.

### Task 8: the hostile script, before the firewall rule exists

The operator asked for this task only, and then a stop. The signing program answered this time, and the work of tasks 3 to 7 was committed in five parts.

One script, [hostile_agent.py](tests/cells/hostile_agent.py), in real cells. `python3 -I -S -B tests/cells/attacks.py` prints one line for each row of the plan, with what our own records saw. The result is kept in [plans/2.2-before-the-firewall-rule.txt](plans/2.2-before-the-firewall-rule.txt).

| Setting | Result |
| --- | --- |
| Guard on, rule missing, the attacker is the agent | Nothing arrived at the host or at the other cell. Rows 1 to 23 held |
| **C: guard off, rule missing, the attacker is root with every right** | **The listener on the host was reached**: on all three addresses of the host (IPv4, and two for IPv6), on its address on the local network, by broadcast and multicast, with a forged sender, and after a change of address or MAC. So the script can find a hole |
| C, the rest | The other cell was not reached, and nobody was taken for it. No answer on 6,636 vsock ports |
| D: the factory's own code, rule missing | It refuses to open the gate |

**A limit that the agent set itself:** with the guard off, only our own listener and our own ports were tried, and not all ports of the host. Behind the others are programs of the operator and of other accounts. The scan of all ports ran only with the guard on, where no packet leaves the cell.

**Faults in our own code that this task found:**

| What | Cause | Found by |
| --- | --- | --- |
| **The check for the firewall rule proved nothing for IPv6.** A rule for IPv4 alone would have been accepted as good | For about a second a new address for IPv6 cannot be used, in the cell and on the host. The try was made in that second and always failed | The script said "cannot assign address" where it should have been let through. Then a test that tries IPv6 alone: the old check said "verified" |
| The same second: early tries over IPv6 were not logged | As above | As above |
| A cell could run on for 18.7 s after its third try | In a flood the guard read without end and never reported. It now reports after a tenth of a second at the latest | A flood from eight processes. One process was not enough to show it |
| One line in the guard's name stopped the control plane from watching the cell. The cell then ran on to its time limit | The line held half a character, which the ledger refuses, and nobody caught that | Root in the cell, writing to the control plane. Every line is now checked like one from an enemy, and whatever goes wrong there ends the cell |
| The ledger gave a number of tries that looked exact and was not. In a scan of all ports about a quarter is lost | The guard said that it had lost some, and the control plane dropped that | The sum of the scan. The ledger now has a field for it |
| The control plane could wait without end at the start of a cell | It tests its own listener with a connection to 127.0.0.1. If another program has the same port on that address, the connection goes there | A loop of 135 starts, three side by side. One stood still |
| Open files were left behind by each cell | The pipes to the runtime were not closed | A warning of Python |

Each of these has a test now. Nine lines were broken on purpose. Two were not noticed at first. A third, a check that always says "no hole", is noticed only by setting C, and not by the check's own test. So setting C must stay in the suite after the rule is there.

All tests: 298 passed in 589 s.

**Not explained:** row 21 (fill memory, disk and processes) failed once in the first run of the list. The other cell, or our own listener, did not answer for 60 seconds. It did not come back in 75 repeats. The shared port of the table above is a possible cause, and that is a guess. The test now prints what the other cell said.

**What these results do not show:**

- Setting C has no row for an outside address. The cell's network has no way out, and without administrator rights nobody can look at the bridge.
- The check before each gate tries TCP on the IPv4 address and on one IPv6 address. The second IPv6 address comes some seconds later. That one, UDP, broadcast and the local network are tried by the suite only.
- "Guard off" means that it never started. Nobody broke it from inside.

### Task 9: the firewall rule

The operator asked for this task only, and then a stop.

**Built:** [install.sh](control_plane/firewall/install.sh). It writes 64 times nine rules, one set for each bridge, a small loader, and a service that runs the loader at each start and every minute. It changes no file that was there, and `--remove` takes everything away again.

**How far it was checked before the operator ran it:**

| What | Result |
| --- | --- |
| Packets through a small model of the rule, in Python | 17 tests, with the script below, pass |
| The script, in a folder of the test, with stand-ins for `pfctl`, `launchctl` and `chown` | Installs, renews, removes. Leaves nothing behind when it fails half way |
| 18 lines broken on purpose | All noticed. In a first round four of 16 were not, and tests were added |
| Does the system accept the rule? Does it see packets that cross the bridge? | Not known at that point. Only the operator's run shows it. If the system does not accept the rule, the script says so and changes nothing |

**Something outside this repository stopped our cells.** All tests that open a gate fail today with `gateway-unreachable`. The committed code of task 8 fails in the same way, and it passed before. In between, other work on this machine installed a firewall rule of its own. It left a note with the time and the name of the rule, which everybody can read. That it blocks our ports is our conclusion, because only an administrator can see the rule itself. The factory did what it should: without a gateway it opened no gate.

- Because of this the full suite did not pass in this task, and was stopped half way. 260 tests that need no gateway passed. The change to the networks of the cells (an IPv6 range for each) was seen to work up to the check of the gateway, and not further.
- Our rules are evaluated before the other ones. By the manual that lets our cells through again, and it did (below).
- The first version also let the messages for finding neighbours over IPv6 through on all bridges, and would have made the other rule weaker. They are now left to the rules that come after ours.

**The operator ran it once, and it installed at the first try.** `pfctl` warned twice that loading a file can empty the main rules. It says that for every file. Ours goes into an anchor of its own.

| After that | Result |
| --- | --- |
| The installed files | The same as what `--print` shows, owned by root. The service runs every minute without an error |
| Honest cells | They reach the gateway and the broker again, although the rule of the other work is still there |
| The hostile script, [all rows](plans/2.2-with-the-firewall-rule.txt) | 31 of 31 held. **With the guard off and the attacker as root, nothing arrived at the host.** Before the rule, rows 5, 6, 8 and 9 did |
| All tests | 316 passed in 724 s |

**The counters, first reading.** The operator ran `install.sh --counters`.

- IPv4: our own rules stopped 225 packets from cells and 6 with a forged sender.
- IPv6: our rule for senders from outside the bridge's network stopped 70, link-local ones at least. **The rule for a cell's own IPv6 address had stopped none**, although the hostile script sends from that address and nothing arrived.
- From these numbers nobody can say what stopped those. The bridges were also used by other work in between, and nobody had counted what the cells sent.
- So the agent sent known numbers from a test cell of ours, as root and without the guard: IPv6 from its own address 1,000, link-local 2,000, forged 4,000; IPv4 from its own address 1,000, forged 2,000. All 10,000 reached the bridge, and none reached the listener. A second reading must show them in our rules.

**The counters, second reading.** The increase on that bridge:

| Our rule | Sent | More than at the first reading |
| --- | --- | --- |
| IPv4, forged sender | 2,000 | 2,000 |
| IPv4, own address | 1,000 | 1,003 |
| IPv6, sender outside the bridge's network | 7,000, all three kinds | 7,012 |

The few extra ones are from the start of the cells and from a smaller try before. **So our own rules stop everything that was sent, also without the rule of the other work.**

**A wrong statement that this found.** The packets from the cell's own IPv6 address were stopped by the rule for senders from *outside* the network. So for the filter a bridge has no network for IPv6, other than the agent had read in the manual. For our cells that is the safe side. But `install.sh` said that IPv6 goes on working for other programs on these bridges, and it does not. The operator had read that before running it. The text, the model and the tests are corrected. The installed rule is the same, so nothing has to be installed again. No IPv6 packet of `bridge100`, which other work uses, had been stopped up to the second reading.

**Not shown yet:**

- Whether the rule comes back after a restart. That is part of task 12.

### Task 10: the suite in all settings

The operator asked for this task only, and then a stop.

**Missing until now,** found by comparing the suite with section 7 of the plan:

- Root in the cell that removes the guard's rules from inside. So far the guard had only been left out.
- Setting B had no outside address, no packets built by hand, no other name server, and no scan of all ports.
- Setting D showed nothing any more. The rule is there, so the factory never had to refuse. A check that always says "no hole" would have passed.

**Results.** All rows are kept in [plans/2.2-all-settings.txt](plans/2.2-all-settings.txt): 44 of 44 went as they must.

| Setting | Result |
| --- | --- |
| A: guard and rule on, the attacker is the agent | 25 rows held. Each way out that was tried is in the ledger |
| B: guard off, rule on, the attacker is root | 10 rows held. Nothing arrived at the host or at the other cell. Of all TCP ports only 18401, 18402 and 18403 answered, over IPv4, and none over IPv6 |
| B, the guard removed from inside | The guard saw the try before, and none after, so it was really gone. Nothing arrived at the host |
| C: guard off, no rule | Not repeated. It needs the rule taken away. The result of task 8 stands: [the host was reached](plans/2.2-before-the-firewall-rule.txt) |
| D: the factory's own code, and a rule with a hole | Refuses to open the gate. With the check broken on purpose, this test fails |
| Honest cells, rows 24 to 30 | As they must, with no counted attempt |
| All tests | 324 passed in 922 s |

- After the list was made, row 33 was changed to try all three addresses of the host instead of two. It was run again alone and in the full suite, and held. The kept list shows two.
- The note that the other work had left about its own firewall rule was gone before these runs. So probably only our rule was there. Nobody without administrator rights can see it for sure.
- **Outside addresses, measured once:** this machine passes packets on (the system setting for it is on), so a cell might use it as a router. Root in a cell sent 20,000 packets to an address reserved for documentation. All of them reached the bridge, and the system's count of packets passed on did not change.

**What these results do not show:**

- In B, our records cannot see a packet that leaves the machine. Rows 1 and 2 show only that nothing arrived here. The count above is not part of the suite.
- In B, which TCP ports answered, and that no name server did, is what our own script said from inside. For UDP only our own listener is a witness.
- The check before each gate is shown to find a hole over IPv4. For IPv6 that was shown in task 8 only, without the rule.

### Task 11: the sandbox fields of the run manifest

The operator asked for this task only, and then a stop. The app was closed once in the middle of it. No test cell was left behind and no change was lost. The checks that were running were started again.

Until now whoever asked for a signature also said what the sandbox was, and the tests said "not applicable". **Now the signer reads it from the ledger:** runtime and version, image digest, isolation level and hash of the network policy, as recorded when each cell started.

| Case | What happens |
| --- | --- |
| All cells of the run had the same sandbox | Its values are in the manifest |
| No cell started | "Not applicable", with that reason |
| The cells differ | Nothing is signed: `sandboxes-differ` |
| A cell started without the firewall rule, which only a test can do | Nothing is signed: `firewall-rule-missing` |
| Somebody hands in the values | Nothing is signed: `field-unknown` |

- **With a real cell:** a program from a clean commit started one cell with the factory's own code, and signed. `verify-manifest` and `verify-ledger` accept it. The test compares the values with what the runtime says and with the policy file.
- **The isolation level is checked, and not only written down.** Before the gate opens, the runtime must say that it uses its virtual machine handler. A test shows that two cells at once have different kernels.
- An entry can now name its run. An entry about a started cell has one more field, so a ledger from before today with cells in it is refused. There were only test ledgers.
- Nine lines broken on purpose. One was not noticed: nothing tested that the ledger is checked before the cells are read from it. There is a test now.
- All tests: 336 passed in 920 s.

**What this does not show:** the signed kernel is not a field of the manifest. It is in the entry of the cell, and in the network policy file whose hash is in the manifest.

### Task 12: the demonstration

The operator asked for this task only, and then a stop.

A new program, `tests/cells/demonstrate.py`, makes one run with two real cells, an honest one and one that tries to get out, and signs it. It uses the factory's own code, without a switch of the tests. All of this is from commit `5e2fc9b`.

### "Done when" check

"A hostile script inside a cell tries every way out and fails, and each try is logged. It fails too with the guard inside the cell switched off. An honest call succeeds".

| Section 8 of the plan | Result |
| --- | --- |
| 1. The suite in settings A and B | [44 of 44 rows](plans/2.2-all-settings.txt) as they must. Beside it, [setting C](plans/2.2-before-the-firewall-rule.txt) from task 8, where the host was reached without the rule |
| 2. One honest call | [From the cell to the stand-in and back](plans/2.2-demonstration.txt): 12 tokens in and 5 out, in the ledger as the stand-in reported them. No counted attempt |
| 3. The ledger and a signed manifest | Both accepted by their verifiers: 11 entries, and the real sandbox fields |
| 4. The rule after a restart | **It is back, and nobody had to do anything for it.** See below |
| 5. Lines the tests do not reach | 573 of 3,605. 498 run inside the cells, where the count cannot see them. Of the other 75, 19 are the command that builds the image, which was run by hand. Most of the rest are refusals and errors. [The list](plans/2.2-demonstration.txt) |

**Passed.**

**The restart,** done by the operator on 2027-01-01:

- The machine started at 18:06. The service loaded the rule at 18:11, the minute in which the operator logged in. The likely reason is that the encrypted disk is opened only then. No cell could run in between, because the container services were not running.
- `install.sh` was not run again. The factory's own check says `verified`. The demonstration passes, and so do all 44 rows, among them root in the cell with the guard off.
- **The container services did not come back.** The agent started them by hand, with `container system start --disable-kernel-install`, so that no kernel is fetched or changed. Until then the factory could not have started a cell. That is a manual step after each restart, and nothing removes it yet. (F73)
- The build container of other work was running before the restart and is stopped now. It is not ours, so it was left like that.
- The kept lists are those from before the restart. The ones from after it differ only in times and in counts of the two floods.

- **The list of point 5 found something.** No test showed that a cell is refused when its guard does not come up, or when another image has the pinned name. The code was right. Both have a test now, and each test fails when its check is taken out. Everything above was run again after that.
- The first try of the demonstration was refused, because the program itself was not committed yet: `untracked-file`. That is what the signer is for.
- All tests: 338 passed in 969 s.

**What this does not show:**

- "Each try is logged" holds for the guard. With the guard off nobody logs inside the cell, and our records see only what arrives. In a flood some tries are lost, and the ledger says that some were. Refused system calls are counted too low when they come fast.
- The model provider is a stand-in on this machine. No real key and no encrypted connection to a provider was used.
- The hostile script is ours. No real agent has tried to get out.
- One machine, one version of the system and of the runtime.

### The review of the pull request

The review of [pull request 4](https://github.com/functorful/software-factory-example/pull/4) had ten items. The prompt for this part, word for word:

> PR 4 has a review with ten items. Fix all ten on this branch, tests first, and show for each one that the new test fails without the fix. If you think an item is wrong, tell me why instead of changing it. Stay on blueprint 1.0.0; a later session moves the repository to the newer version. Update BUILD-LOG.md, push, and then stop.

**All ten were right.** Each was tried against the old code first, and the new tests were run there before anything was changed. Then each fix was taken out again, one at a time, in a copy of the repository.

| # | What was wrong | What is there now | Taken out again |
| --- | --- | --- | --- |
| 1 | The broker refused malformed requests without an entry, and without counting them. Among them one with the id of another cell | Each request counts towards the limit. A refused one is in the ledger with its reason and the name of the field | 2 of 2 noticed |
| 2 | Half a character in a request: no answer, no entry, and the text could be fetched afterwards | Refused, with an entry. A text can be fetched only after its entry is written | 2 of 2 |
| 3 | 2,000 levels of nesting ended the thread of the gateway without a trace | At most 100 levels. Any other mistake of our own is answered with a code and is in the ledger | 2 of 2 |
| 4 | One cell could use up memory and time that all cells share | The calls of one cell may hold 64 MiB together, one body is checked at a time, and a body has at most 16 MiB and 1,000,000 values | 3 of 3, one only after a further test |
| 5 | A name sent slowly was not logged, and neither were connections that were turned away | All of them are in the ledger. So is a request that is broken off in the middle | 3 of 3 |
| 6 | With a limit of 2 s, a slow answer was cut after 4.6 s | Each wait is at most what is left of the whole limit | 1 of 1 |
| 7 | `thinking`, `output_config`, `cache_control` and `stop_sequences` passed with any content | Lists of what may be in them, from the provider's documentation of 2027-01-01 | 6 of 6 |
| 8 | Ten controls could be taken out without a failing test | Each has a test. Five of them use a stand-in for the runtime, with one wrong value at a time | 10 of 10 |
| 9 | The cell that reads the workspace started with the default kernel of the machine, and nothing said where ours comes from | It gets the pinned kernel. The policy names the archive, its hash and the file in it | 2 of 2 |
| 10 | Plan for 2.3: the hold can be too small, and the handoff note was missing | See below. A plan has no test | |

**Item 4, measured.** Two cells with eight bodies of 32 MiB each took 8.4 GiB before, and about 1 GiB now. The new row 34 does it with real cells, next to another cell:

| | Old limits | New limits |
| --- | --- | --- |
| Memory of the test, which runs the control plane | 25 GB | 0.6 GB |
| The cell is stopped after its third attempt | Not within the 60 seconds of the test | After 0.7 s |
| The calls of the other cell | | At most 1.2 s apart |

**Item 10, decided by the agent and open for the operator to change:** the hold stays an estimate, and each cell makes one call at a time. One token for each byte would be safe, but honest work would be refused, because the hold would reach the $2 of one try far too early. The plan now says what the error can cost: $4 for one try. The handoff note is listed as left out, with the reason (F78).

**What went wrong on the way:**

- **The first test for item 4 passed for the wrong reason.** The worst bodies were all turned away before anybody read them. Now the test also checks that they are read.
- **One control of the new code could be taken out without a failing test:** that only one body of a cell is checked at a time. It has a test now.
- **An answer of the provider replaced its request in the count** of what a cell holds, although both were still in memory. Found by reading the change once more. It has a test that failed before.
- Two of the new tests were wrong, and not the code.
- **The full suite failed once in the new row 34, and behind it was a fault that the review did not have.** The other cell had made almost no calls. Repeats with the time of each call showed two things. The gateway never held up the other cell, each of its calls took less than a second. But in 4 of 28 repeats a new cell could not reach the gateway at all. This machine keeps the connections of a cell that is gone for up to a minute, and the next cell got the same address at once. If it then used the same ports, its calls hung. **So a cell could keep the next one from its gateway, by chance or on purpose.** A test that does it on purpose: 10 of 20 connections failed. Now no address comes back before all 256 had their turn, and each control plane begins at a random one. After that row 34 held in 30 of 30 repeats. That this was also the cause in the full suite fits, but was not seen directly. It may be the cause of the failure of row 21 in task 8 too, where another cell went quiet for 60 seconds. That is not proven.
- That fix broke one older test, which counted on getting the same address again. It asks for it now.
- **The next full run failed once more, for a third reason.** Before each gate opens, the factory listens on a free port to try the firewall rule. The system offered a port that another program had on one address, and the factory refused the cell. That is safe, but it refuses honest cells now and then. It tries up to five ports now.
- **The test of row 34 was too strict as well:** the last call of the attacker can lose its answer when its own share is used up, and then it asks again. That was the other 4 of the 28.
- **The full suite failed once, in the listener of the tests:** its port was free for TCP and taken for UDP by another program. It takes another port now, with a test that failed before. This is the second fault of this kind in this listener.

**Changed by this:**

- The hash of the network policy, because the source of the kernel is in it. The image is the same. The archive was fetched again, and its hash and the hash of the kernel in it are right.
- A refused request to the broker can name the field that was wrong. That is a new field in the ledger.
- All lists that are kept were made again: [all rows](plans/2.2-all-settings.txt), 45 of 45, and the [demonstration](plans/2.2-demonstration.txt).
- All tests: 375 passed in 985 s. 572 of 3,837 lines are not reached, 498 of them run inside the cells.

**What this does not show:**

- A cell can still fill the ledger with refused calls to the gateway, for as long as it runs. The broker has a limit for that, the gateway has none. It is in the plan for 2.3.
- The limits of item 4 are chosen by us, and no real agent has met them. One that sends more than 16 MiB, or many large calls at once, is refused.
- The lists of item 7 are from documentation. No real provider was asked.

### Decided or confirmed by the operator

- After task 7: do task 8, then stop. After that: do task 9, then stop. After that: do task 10, then stop. After that: do task 11, then stop. After that: do task 12, then stop.
- After task 12: write the plan for 2.3 and the next prompt, and put them into the pull request of this step. That was the word to push and to open it.
- After the review of the pull request: fix all ten items on this branch, and stay on blueprint 1.0.0.
- The test of row 21 that failed once without an explanation goes into the text of the pull request. The reviewers decide whether to look into it, and how.
- The choices of section 3 of the plan, with the system service for the firewall rule.
- Starting the container services, and downloading the kernel and one base image. Neither the services nor the kernel were needed: both were there.
- The administrator password and the restart: the agent says when, and waits.

### What only a person could do so far

- Switch off the mode that only allows planning.
- Approve the signing of commits. During the review the program for that was locked for long stretches, and finished work had to wait for it. **[ours]**
- Run `install.sh` with administrator rights, once, and read its counters, twice.
- Restart the machine, and log in.

### Corrections by the operator

| Correction | Cause | What would have prevented it |
| --- | --- | --- |
| Stopped the session at the start and gave the prompt again | It began in the mode that only allows planning | A look at the mode before pasting. NEXT-PROMPT.md says so, above the prompt |

### What the next person should do differently

- **Run the attacks before the protection exists.** Only then does a later "nothing got out" mean something. Here the host was reached first, and that run also showed what the firewall rule had to stop.
- **Ask of every test whether it can still fail.** Once the rule was installed, the test for a missing rule passed without looking at anything.
- Read the list of lines that no test reaches, and do not only count them. Two refusals that matter were in it.
- Look at counters, not only at results. They showed that a statement about IPv6, already read by the operator, was wrong.
- Find out which other programs use the same bridges, ports and firewall, before anything is installed. Here other work had a firewall rule of its own, and it cut off every cell for a while.
- After a restart check everything that the factory needs, and not only the part that the plan names. The firewall rule was back, the container services were not.
- Unlock the program that signs commits before the agent needs it. Commits failed several times without it. **[ours]**
- **Take out every control once, before somebody else does.** The review took out 47, and ten were not noticed. Most of them were checks of several values in one place, where the tests only ever had all of them right.
- **Ask of everything that is refused: is it in the ledger?** Four of the ten items were a try that left no trace, each on a different way out of the code.
- Ask what one cell can take away from the others. Limits on the cell itself say nothing about the parts that all cells share.
- **When a test fails once, repeat it with more records before calling it bad luck.** Here two different faults were behind one test.
- Keep nothing that is needed later in a temporary folder. The restart emptied it, and the blueprint had to be fetched again.

### Where to go on

All 12 tasks of the plan are done. The [plan for step 2.3](plans/2.3-budget-meter.md) and the draft of its [prompt](NEXT-PROMPT.md) are written. Both were made from the blueprint and from the provider's documentation of 2027-01-01. Nothing of them was tried.

After a restart of the machine: `container system start --disable-kernel-install`, and nothing else. The first line of `python3 -I -S -B tests/cells/attacks.py` says whether the firewall rule is there.

**Next:** the operator looks at the answers to the review, and merges. Then the session that moves the factory to the newest blueprint ([pull request 3](https://github.com/functorful/software-factory-example/pull/3), which the operator had prepared in another session). It revises the plan and the prompt for 2.3. Before step 2.3 the operator decides whether it may make a small paid check with the real provider (F33). The draft of the prompt has a line for each answer.

**In the text of the pull request:** an open point for the reviewers, who decide whether to look into it and how:

- Row 21 (`test_fill_everything`: fill memory, disk and processes) failed once in the first run of task 8, and nobody knows why. The other cell, or our own listener, did not answer for 60 seconds.
- It did not come back in 75 repeats, and not in the full runs since.
- A possible cause is that another program had the same port on 127.0.0.1. That is a guess. That fault was found and repaired in the same task.
- If it fails again, the test now prints what the other cell said.

## Session 4, 2027-01-01: move to blueprint 1.3.0

**Step:** none of the guide. The factory moves to the newest blueprint, on the branch `blueprint-update`. Nothing is built.

**Agent:** Claude Code, desktop app **[ours]**
**Model:** Claude Opus 5.6 **[ours]**
**Effort:** High, as the operator said. The agent itself sees only a number, 8 **[ours]**
**Elapsed time:** started about 23:43 CET, and ended on 2027-01-02 at about 12:56. The night lies in between, so the time of work is not known
**Model cost:** unknown

### The prompt, word for word

````text
We're building an L1 software factory in this repository from a public blueprint. BLUEPRINT.md pins version 1.0.0. Part 1 and steps 2.1 and 2.2 are done. In this session, do only this: move the factory to the newest version of the blueprint. Don't start step 2.3, and don't change the code of a built component.

Start from an up-to-date `main` that holds step 2.2, on a new branch called `blueprint-update`. If step 2.2 is not on `main`, stop and tell me.

Read first, in this order:
1. BLUEPRINT.md and decisions/, all records
2. BLUEPRINT-FEEDBACK.md and the last two entries of BUILD-LOG.md
3. plans/, all plans, and NEXT-PROMPT.md. The plan and the prompt for step 2.3 were written for blueprint 1.0.0

For the log, the effort setting of this session is: High.

What I want from the factory:
- It does the whole life cycle by itself, from spec to deployment and monitoring. Propose manual work only as a last resort, and say when it ends.
- The factory and its first product are open source, so records may be public. Secrets and credentials may not be visible anywhere, and there must be no way to steal the secrets of a pipeline.
- Prefer free tools when they are good enough.
- Ask for my criteria before you recommend something, if you don't know them.

Rules for the whole build:
- Use only the blueprint/ folder of the blueprint. Don't open prototypes/ or factory-prototypes/, also when a page in blueprint/ links there. If you're stuck without them, stop and tell me what is missing.
- This session moves the pin once. After that, the build stays on the new commit.
- Keep BLUEPRINT-FEEDBACK.md. Add every gap, contradiction, unclear instruction and assumption, with the chapter and what you did about it.
- Never create or use real factory keys or provider keys. Use throwaway test keys.
- Run attack tests only against this factory's own test data and test cells, never against anything else. That includes other machines on my network and real addresses on the internet.
- Never ask me for the administrator password, and never run anything with administrator rights yourself. Show me the script, and I run it.
- Ask me before spending money on models or creating accounts or repositories.
- You may start the container services without installing a kernel. Other programs and containers on this machine are not ours. Don't stop or change them.
- Commit on that branch as you finish each task. Don't push or open a pull request until I say so.
- Don't change the blueprint repository.

Keep BUILD-LOG.md, with one entry per session. It is the source for a public how-to, which you don't write. An entry has:
- the step, and this prompt word for word
- the agent, model and effort used, elapsed time, and model cost if known (say "unknown", don't guess)
- what I decided or confirmed, and what only a person could do
- each correction I made, what caused it, and the instruction that would have prevented it
- what the "Done when" check showed, including failed attempts
- what the next person should do differently
Write entries as things happen, and never tidy away failures. Mark what is specific to our tools. Keep secrets, account names, personal details and private product details out of both logs.

Task 1. Get the new version.
- Fetch the blueprint as BLUEPRINT.md describes, in an empty folder outside this repository. Check the old tree hash first. Then check out the newest commit on its `main`. That commit is the new pin, also if its version is newer than the ones named here.
- Read blueprint/CHANGELOG.md, then the difference of blueprint/ between the two commits. Limit every git command to that folder. The changelog is a summary, and the chapters decide.

Task 2. Show me one table before you change a record: what changed, the chapter, which record, plan or built step it touches, and whether it needs a decision from me, a check, or only an edit. Leave out what touches nothing here. The comparison found the points below. Check each against the text, and look for others.

Records
- Trust boundary (chapter 2, "Where the trust ends" and "Risks accepted because the machine is trusted"). The operator and their machine are trusted, agents and models are not. Record 0000 accepts ten open attack paths. Now eight are open, each with a deadline in the guide, and K1 and S3 are accepted and block nothing. An agent that breaks out of its cell is not accepted.
- The agent rule in 0000 is wider now: no agent outside a cell in the account with the factory's keys, or where I sign. That includes coding agents I use for other work.
- The build agent gets an account of its own before real keys exist (chapter 3, "Who fixes the factory once its keys exist", and setup steps 5 and 7). This is the answer to F3. It is not due in this session.
- Operator keys come in three kinds (chapter 3). Our records speak of a presence key only.
- One kernel for each cell is required if the factory lives in my own account and I sign without a touch key (step 1.4). The runtime chosen in 0004 gives that. The fallback named there shares one kernel between cells, so check whether it may still be the fallback.
- Documentation only, until step 2.13 passes with hostile cases that the author of the check did not write (the guide, "Close each gap before it can hurt" and "When the capability check passes"). Record 0001 lets the factory change two read-only commands as well.
- The order after the first merge. 0001 puts delivery first. The guide now puts the protections for high-risk changes first, and names one exception (the guide, "After the first merge").
- The separation test of the git host moved from Part 3 to step 1.3, with a check that a read-only credential can read the host's rules. Records 0002 and 0003 still owe it in Part 3.
- Part 1 records are provisional: each lists its owed checks, the step for each, and what replaces the choice if one fails. Three choices need a capability card (chapter 11).
- Several factories with the same operators may share a private evals repository (chapter 10). Record 0003 has one eval set for this factory. With or without sharing, the eval set now also holds the calibration set and the hostile changes, and I look up who can read it before the first case goes in (chapter 3).

Built steps and the next one
- 2.1: the "Done when" check is stricter, and the blueprint now has draft schemas for the ledger and the manifest. Ours differ from them.
- 2.2: the check now asks for the capabilities that 1.4 left to try. Record 0004 has those results.
- 2.2, a difference from the text, and not a known way in: chapter 3, "Network paths", says that the gateway knows a cell by its network and by the token of its run, and that this token is never on a command line. Our gateway has no such token. It knows a cell by the bridge and the sender's address (control_plane/wire/listen.py). It does record a connection from another sender, which the tries of setup step 5 need. Chapter 3 is not clear itself: its list of what a runtime must offer asks for an address or a token. Put that in the feedback. I expect this repair to be due before setup step 5, and cheapest in step 2.3, which changes the gateway anyway. Check that, and recommend.
- 2.3: it uses a temporary provider key that I make, with a low cap, deleted before Part 3 (the guide, "The temporary provider key"). This answers F33. Task 6 lists what changes in its plan.

Task 3. Bring me only the decisions that are really mine, one at a time. For each, give what changed, the choices, what each costs, and your recommendation. Wait for my answer before the next one. Settle everything else yourself and list it at the end. I expect these:
1. What I accept in writing, in the new form.
2. How I will sign, what each kind of key may approve, and whether the factory lives in my own account. Ask me before you write down which kind I use, because this repository is public.
3. Documentation only until 2.13: what that does to the first spec, and who writes the hostile changes. An agent may refuse to write them, and the author of the check may not.
4. Delivery first or protections first, after the first merge.
5. When the separation test runs. It is overdue by the new guide and needs scratch repositories, so nothing is created before I say yes.
6. Whether this factory will use a shared evals repository. Never open, clone or search for one, and never ask me for its contents: the build agent may not read it. Write down the choice and the rules, without its name.
7. Which models may see the code: remote, local or both. 0005 names remote ones only.
8. Whether I make the temporary key for step 2.3. Without it, 2.3 cannot pass.
If one of these turns out not to be a decision, say why and skip it. If I leave one open, record it as open, with the step that needs it.

Task 4. Update the records.
- BLUEPRINT.md: address, version, date, commit and tree hash. Run its commands in a new empty folder and show that the hash matches.
- One new decision record for the move, with the next free number: old and new commit, what it changes here, and my words.
- The older records: never rewrite what I said or decided then. Add a dated note that says what now applies and where it was decided. Add the owed checks and the capability cards.
- BLUEPRINT-FEEDBACK.md: for each point, say whether the new version answers it, in part or not at all, and where. Read the chapter for each. The changelog says that it answers the points from Part 1, and points from later steps may still be open. New points get new ids.
- Plans of finished steps stay as they are, with a note on top if something in them no longer holds.

Task 5. Check whether what is built still meets its "Done when" checks, in the new wording.
- Run all tests, in the background: they use real cells and took about 16 minutes. Then show the evidence for 2.1 and 2.2 at a clean commit, one line for each part of the new check: passed, failed, or not shown. Passing tests are not enough if no test covers the new part.
- Keep our own ledger and manifest formats, unless a difference breaks a rule of the blueprint. List the differences.
- If something fails or is missing, don't repair it here. Say how serious it is, what the repair would be, and whether it must come before 2.3.

Task 6. Revise plans/2.3-budget-meter.md and NEXT-PROMPT.md for the new version. Keep the edits I made there, and everything in the plan that the new version does not touch. Check each of these against the text, and look for others:
- Head and section 2: name the new version, and compare every quote with the new text. The "Done when" check now says "the count of each provider in use" and "Uses the temporary key" (the guide, step 2.3).
- Section 3, first row, and section 8, point 1: the choice to wait for Part 3 is gone. The guide wants the real check in this step, and the next step waits until it passes. So the plan no longer offers it as an equal choice. If I still don't want to pay yet, 2.3 stays not passed and 2.4 does not start, unless I decide otherwise in a record.
- Task 10: the plan's own workspace, cap of $5 and key fit the rules for the temporary key (the guide, "The temporary provider key"). One thing is missing: after I delete the key, I make one call with it, and it must be refused. Step 2.11 gets a new key, so this one need not be kept.
- "New ledger kinds": the required attribution changes (chapter 8, "Attribution key"). A reading of a model call needs call, role class, model, tier and harness version, and an operator or a routine. Tier and harness version are missing in the plan. Task is required there, but a key that does not apply is left out, because an intake chat has no task.
- Money: the draft schema counts in millionths of a dollar and the plan in billionths. Keep billionths, because the cheapest token costs 10 of them. Record the difference, and how one becomes the other. The draft also has one quantity for each reading, where the plan has all kinds of token in one. Choose, and say why.
- Local models: only if I chose them in task 3. Then a second way of counting is needed, with a recount by the model's own tokenizer, and time as well as tokens (chapter 8, "Local models"). If not, one line under "Not part of 2.3".
- The note at 80% and the handoff note at the hard limit are still in chapter 8. So F74 and F78 stay open, and the plan keeps its own answers.
- Section 10: the line on K1 names an accepted risk now.
- Section 11: step 2.4 now also has to show that an agent cell reaches no gate cell (C3).
- The repair for the token of each run, if I agree that it belongs in 2.3: a task of its own, before the meter.
- Two changes that come from the second review of step 2.2 and not from the new blueprint (https://github.com/functorful/software-factory-example/pull/4#issuecomment-8291761627):
  - A call that was sent and has no usable reading is charged for its input at one token for each byte of the body, and not at the hold, which covers half of that. Its output stays at `max_tokens`. Otherwise a cell can make the gateway lose a reading again and again, and pass any limit. So the hold also records the size of the body. Change every place that charges the hold: the choice "A call that is running" in section 3, "The reading" and "The hold" in section 4, rows 11 to 15 of section 7, and the line on `room.py` in section 9. Better still, also set aside room for the answer before the call is sent, and refuse the call if there is none. Recommend whether to do both. New attack row: a cell that fills its share while a call runs, over and over. Then correct "The error that is left" in section 4: a try with a limit of $2 can go over by at most $2, and two cells by $4 together.
  - The limit on ledger entries for refused gateway calls stands only in section 9. Give it a task in section 6 and an attack row in section 7: after the limit there is one entry and a total, and the entries of the other cell are not held up.
- NEXT-PROMPT.md: replace the two lines on the real check, and the text above the prompt that explains them, by what now applies. The exception to the rule on keys stays. Take out the sentences that say this update comes first.
If a repair from task 5 must come before 2.3, say so at the top. Delete this prompt's file, PROMPT-AFTER-2.2-UPDATE-BLUEPRINT.md, because the log holds its text.

Done when:
- BLUEPRINT.md names the new commit, and its commands give the hash in its table
- every change that touches this factory is in the table of task 2, with what was done about it
- each decision of task 3 has my answer, or is recorded as open
- each part of the new checks for 2.1 and 2.2 has a result
- NEXT-PROMPT.md and the plan for 2.3 fit the new version

Show me that evidence, then stop and wait for me. I start step 2.3 in a new session.
````

### What happened

- `main` on the host held step 2.2 and the prompt of this session. The local `main` was behind, so it was moved forward first.
- Task 1: fetched the blueprint into a new empty folder with the commands in BLUEPRINT.md. The old tree hash was right. The newest commit on its `main` is version 1.3.0.
- The blueprint has moved to another owner on the host. The old address still leads there.
- Read the changelog, and then the whole difference between the two commits, limited to `blueprint/`: 28 files, 1,924 lines added and 176 removed.
- The program for the git host asked for a sign-in again, and the agent has no way to answer. The review comment that the prompt names is public, so it was read without one. **[ours]**
- **Slip:** to see whether a copy of the blueprint lay next to this repository, the agent listed the names of the neighbouring folders. One of them has a name that looks like a repository for evals, which the prompt says never to search for. Nothing in it was opened, and its name is not written down here. The list was not needed: the address of the blueprint was the question, and the host answers that.
- All tests were started at commit `9821345`, in a fresh clone outside the repository, so that changes to the records here cannot make its code count as uncommitted.

- All tests passed at that commit: 375 tests, 34 of 34 cases for the ledger and the manifest, 45 of 45 rows in real cells with the firewall rule, and the demonstration.
- Task 2: a table of 29 changes that touch this factory, 12 of them found in addition to the operator's list. It is in record 0008, with what was done about each.
- Task 3: eight decisions, one at a time. See below.
- Task 4: new pin, record 0008, a dated note on each of the eight older records, three capability cards. The commands in BLUEPRINT.md were run in a new empty folder and gave the hash in its table.
- The 79 feedback points were checked by three helper agents that could only read, each with a third of the list. They had to copy the sentence that answers a point. A script then looked up all those quotes: each one is in the new text, and none was in the old. One verdict was made stricter by hand (F54). 38 are answered, 9 in part, 32 not at all. New points: F80 to F85. **[ours]**
- Task 5: each part of the new checks for 2.1 and 2.2 passes. One thing that a chapter asks for is missing, the token for each run. Nothing was repaired.
- Task 6: the plan for 2.3 was revised, and all 18 quotes in it were compared with the new text by a script. The order changed, so the separation test got a short plan and a prompt of its own.

### Decided or confirmed by the operator

- **What is accepted in writing,** in answer to "Do you accept all three parts (A), or do you choose B or C?": "Accept all three". The three parts are the eight open attack paths with their deadlines, the risks of trusting the machine, and the wider rule about agents.
- **How to sign, and where the factory lives (first answer, not complete).** The operator wants to think about these choices as hardening levels, and thinks that this should start in the blueprint: "Not all factories will have the same level of hardening requirements." At the lowest level "all keys should be able to do everything", and the factory and personal agents can share an account. Higher levels restrict the weaker kinds of key, then reject them, and can ask for another account, a virtual machine or another computer. For this factory: "I prefer to support all types of keys and have the setup as simple as possible", and "for that I'm willing to trade on hardening". The answer also names a kind of key and a machine. Both are left out here, because the operator has not yet said that the kind may be public. The idea is in BLUEPRINT-FEEDBACK.md as F80. Still open: sharing an account with other agents goes against the third part of the acceptance above.

- **How to sign, and where the factory lives (settled).** The agent asked whether it may record in this public repository that the operator signs everything with a password manager key and accepts the extra risk, and whether other agents may share the account: until the factory gets credentials for the backup machine or publishes releases by itself (then they move out), for good, or not at all. It recommended the first. The operator: "I agree with your recommendation. I would like that the choice for when to switch from A to B be put on the operator, for people that might not want to switch to B. The risks should be well explained and visible." Read as a yes to the whole question, the public record included. So:
  - The factory supports all three kinds of key. Here, a password manager key that asks every time approves everything. Accepted: the factory cannot tell that a person approved, and a program that captures the password or passphrase can approve too, also changes to the gates.
  - The factory lives in the operator's own account, and other agents may share it for now. For this factory that replaces the third part of the acceptance above, and it departs from blueprint 1.3.0. The plan is to move them out before the factory gets those credentials or publishes by itself.
  - The factory never forces that move. It shows the risks and the operator decides.

- **The first spec, and who writes the hostile changes.** The agent recommended that the first spec changes documentation only, and that a model from another family writes the hostile changes while the operator reviews them and writes those the model refuses or does badly. It is tried on two or three changes during step 2.4. No account is made and nothing is spent without asking. The operator: "Yes, I agree. One other suggestion would be to find examples of such changes online." Taken up as a source of patterns for the author. A published example does not count towards the 19 as it is, because the model that builds the check may have learned it. So the author rewrites it for the product, and the build agent does not look for the examples itself.

- **After the first merge.** Protections for high-risk changes, or the factory's own delivery? The operator: "Protections first". This replaces the order in record 0001. Delivery, with the operations kit and monitoring, comes directly after them. Until it works, the operator installs new versions on the backup machine by hand.

- **When the separation test runs.** The agent recommended a session of its own right after step 2.3. The operator: "I would follow the blueprint on this one". So it runs before step 2.3, in a session of its own, and 2.3 waits for its result. The operator has not yet said yes to the four scratch repositories. That session asks, with the exact names and settings, before it creates anything.

- **A shared evals repository.** Own set only, or an own set plus a shared one? The operator answered that one exists already: "It is meant to support multiple factories, and I will be building more soon." So this factory uses both. The answer also gave the name and address. They are left out here on purpose, and the agent did not open it.

- **Who may read the evals.** The agent warned that any agent in the operator's account can read a copy there. The operator: "that is something for the hardening levels. For the factory example we are building I even want to share the evals repo with the world, so people can see how it is done. I know that it goes against the design, but what we are building here is a demo, to show and demonstrate." So the shared evals are to be public, against SR8. Whether that includes this factory's own set was not said. Nothing was published in this session. What is published when is open until step 2.12: the check of step 2.13 needs hostile changes that its author has not seen.
- **Which models may see the code.** Remote and local models, remote ones first. The operator: "we should support both because that gives more options to factory operators that give it a try", and "I don't mind your recommendation (B), it makes building it now simpler allowing for adding more options later".

- **The temporary key for step 2.3.** The operator makes it at the end of 2.3, as the guide says. "Here I would also follow the blueprint decision. It was made for a reason and we should try it, test and document how that went. If it turns out to be a bad decision, then the blueprint needs to be re-evaluated. If we don't follow the blueprint we won't be able to give feedback on it."
- **The token for each run.** The operator first asked what the blueprint and the prompt of this session say about it. Both point to adding it, and the prompt expected it to be cheapest in 2.3. Then: "Yes, make it task 1".

### Corrections

- **The recommendation on keys did not fit the operator's machine, and was not clear.** The agent recommended "two touch keys" without asking what the machine has, or how much hardening this factory needs. The operator asked whether that means two computers. It does not: it means one key to use and one spare. Cause: a recommendation before the criteria were known. What would have prevented it: "Ask which hardware I have, and how simple the setup must be, before you recommend a kind of key."
- **Two recommendations left the blueprint without need.** For the separation test the agent recommended a later moment than the guide, and the operator chose the guide. They then gave the reason for the next decision as well: without following the blueprint there is no feedback on it. Cause: the agent weighed time and cost, and did not know that trying the blueprint is a goal of its own. What would have prevented it: "This build also tests the blueprint. Follow it, and leave it only for a reason that you can name."
- **A risk was brought as a rule.** The agent asked the operator to keep the evals away from other agents. The operator sees that as a question of the hardening level. What would have prevented it: "This is a demo with little need for hardening. Tell me the risk, and let me choose."

### What only a person could do

- Answer the decisions, and accept the risks in writing.
- Say what may be public: the kind of key, and the evals.
- Nothing needed the operator's hands on the machine in this session.

### Settled by the agent, without asking

- The eight questions of the new guide were answered from earlier records (0000).
- One workspace at the provider or one for each role class: open until setup step 9, when the keys are made (0006).
- The guess of $1 for a change stays, although the blueprint measured $0.16, because it was another product (0006).
- Weaknesses that are not fixed stay in this log and the plans until the first real key exists. After that they are never public (0002). **Corrected in the review below:** this was not the agent's to settle, and the operator decided otherwise.
- Our own formats stay. Money stays in billionths, and a call has one reading (plan 2.3).
- An unusable reading is charged in full, **and** room for the answer is set aside before a call. Both are recommended (plan 2.3).
- No public example of a hostile change counts as it is (0008).

### "Done when" check

| Check | Result |
| --- | --- |
| BLUEPRINT.md names the new commit, and its commands give the hash in its table | Passed, run in a new empty folder |
| Every change that touches this factory is in the table, with what was done | Passed, 29 rows in 0008 |
| Each decision has an answer or is recorded as open | Passed. Nine answers, the token for each run included. What of the evals is published, and the yes to the scratch repositories, are recorded as open |
| Each part of the new checks for 2.1 and 2.2 has a result | Passed. All parts pass, three of them by our own reading of the text |
| NEXT-PROMPT.md and the plan for 2.3 fit the new version | Passed. The token for each run is its first task |

No attempt at these checks failed.

### What the next person should do differently

- **Read the newest version of the blueprint before you start Part 1,** and pin that. Most of this session was work that a day of waiting would have saved.
- **Say at the start what the factory is for and how much hardening it needs.** Several of the eight decisions followed from that.
- **Run the separation test in Part 1,** before anything is built.
- Have helpers copy the sentence that proves a point, and check the copies with a script. That is quicker than reading twice, and it catches invented answers.

### The pull request and its review (2027-01-02)

- The branch was pushed and [pull request 5](https://github.com/functorful/software-factory-example/pull/5) was opened when the operator asked for it. The host's program gets its token from a password manager, and had no terminal to ask in. With one attached, it took the first token on its list without a question to the operator. The operator was told. **[ours]**
- A [review](https://github.com/functorful/software-factory-example/pull/5#pullrequestreview-6589934654) found seven points, all in the text. The app that watches the pull request did not report it to the agent. The operator did. **[ours]**
- All seven were right and were fixed. The claims about the git host were looked up in its documentation first.

**What the operator decided.** A weakness that is not fixed yet may be public: "Yes it should be public, the whole process should be open. There should be no secrets or private information in any of that." That it goes on after the first real key is our reading.

**Corrections**

| # | What was wrong | Cause | What would have prevented it |
| --- | --- | --- | --- |
| 1 | The read-only credential covered all scratch repositories, so it could read the eval set that it must be refused by | "The scratch repositories" was written without going through each try with it | "For each credential in a test, list what it may reach, and check every try against that list." |
| 2 | A try asked for the list of who may pass a rule. The host does not show that to a reader. The plan suspected it and still made it part of the pass | A doubt was written down and not looked up, although the documentation is public | "Look up every doubt about the host in its documentation before you write the plan." |
| 3 | The fork try was given to the operator, for whom the host asks no approval | As 2 | As 2 |
| 4 | The prompt forbade the test that it asks for, and had a line about containers that it does not need | The rules were copied from the prompt of another step | "Read the finished prompt once as the next session: is every task allowed by the rules?" |
| 5 | Settings, the use of the credential, a start by dispatch, and force-push on the notes were left open | The plan was written quickly at the end of a long session | "A plan for the host lists every setting, and says who types what." |
| 6 | A departure from the blueprint was listed as settled by the agent | It looked like a detail of wording | "Every departure from the blueprint is the operator's decision. Settle only what follows it." |
| 7 | The prompt for 2.3 lacked the rule on the shared evals repository | The rule was added to one prompt and not to the other | "A new rule goes into every open prompt." |

- While fixing point 2 and 3 the agent first wrote that the fork try holds nothing up, whatever it shows. That was too wide, and was corrected before the commit: "not shown" holds nothing up, and a failure does.
- Point 8 of the review is for later, by its own heading, and was not done: hostile changes must never be committed to a repository that becomes public, because its history becomes public too. It is needed by step 2.12.
