# Prompt for the session after step 2.2 and before step 2.3

Use this one before the prompt in [NEXT-PROMPT.md](NEXT-PROMPT.md). It moves the factory to the newest version of the blueprint and builds nothing. Edit it before use. It names the effort setting, so change that line if you start with another one. Start the session in this repository, in a mode that lets the agent work and not only plan. Step 2.2 must be on `main` first.

It was written from a comparison of blueprint 1.0.0 with 1.3.0, and checked against [step 2.2](https://github.com/functorful/software-factory-example/pull/4) at `035afcd`, with its plan for step 2.3.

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
