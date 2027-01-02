# Prompts for the next two sessions

Drafts. Edit them before use. They were written for blueprint 1.3.0. Start each session in this repository, in a mode that lets the agent work and not only plan.

1. **The separation test** comes first. You decided that in [0008](decisions/0008-blueprint-1.3.0.md).
2. **Step 2.3** comes after it, if the test passes. Passed means tries 1, 2, 3, 4a, 5 and 6a of its [plan](plans/1.3-separation-test.md). Try 4b may be "not shown", but must not fail. Tries 6b and 7 are recorded and hold nothing up.

No repair of built code has to come before step 2.3.

## 1. The separation test

**It needs you** to say yes to four scratch repositories, to sign in to the host, to make and delete one read-only credential, and to run one script with it. For try 4b it also needs an outside account. Without one that try ends as "not shown". The [plan](plans/1.3-separation-test.md) says when.

````text
We're building an L1 software factory in this repository from a public blueprint. BLUEPRINT.md says which one and pins the commit. Part 1, the decisions, and steps 2.1 and 2.2 are done, and the factory has moved to blueprint 1.3.0. In this session, do only the separation test of step 1.3, which the new version asks for before more is built. Don't start step 2.3, and don't change the code of a built component.

Start from an up-to-date `main` that holds the move to blueprint 1.3.0, on a new branch called `step-1.3-separation-test`.

Read first, in this order:
1. decisions/, all records
2. plans/1.3-separation-test.md, the plan for this step
3. BLUEPRINT-FEEDBACK.md and the last entry of BUILD-LOG.md

I have not said yes to the scratch repositories yet. Show me their names and settings first, and create nothing before my answer.

The test has passed if tries 1, 2, 3, 4a, 5 and 6a go as the plan says. If I have no outside account for 4b, report it as "not shown", and not as failed: that doesn't hold up step 2.3. If 4b is run and fails, the test has not passed. Record what 6b and 7 show. They don't hold up step 2.3.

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
- Never create or use real factory keys or provider keys. Use throwaway test keys. The read-only credential for the scratch product is mine: I make it and delete it, and you never open or ask for it. I run the script that uses it.
- At the git host, run only the tries of the plan, and only against the scratch repositories that I said yes to, by their exact names, and a fork of the scratch product for try 4b. No command of a try may name a real repository.
- Run attack tests against nothing else. That includes other machines on my network and all other addresses on the internet.
- Never ask me for the administrator password, and never run anything with administrator rights yourself. Show me the script, and I run it.
- Ask me before spending money on models or creating accounts or repositories.
- Commit on that branch as you finish each task. Don't push or open a pull request until I say so.
- Don't change the blueprint repository.
- Never open, clone or search for the shared evals repository, and never write down its name.

Keep BUILD-LOG.md, with one entry per session. It is the source for a public how-to, which you don't write. An entry has:
- the step, and this prompt word for word
- the agent, model and effort used, elapsed time, and model cost if known (say "unknown", don't guess)
- what I decided or confirmed, and what only a person could do
- each correction I made, what caused it, and the instruction that would have prevented it
- what the "Done when" check showed, including failed attempts
- what the next person should do differently
Write entries as things happen, and never tidy away failures. Mark what is specific to our tools. Keep secrets, account names, personal details and private product details out of both logs.

End with one line for each try of the plan: passed, failed, or not shown. Correct the plan and the prompt for step 2.3 if the result changes them. Then stop and wait for me.
````

## 2. Step 2.3, the budget meter

**Two places need you:**

1. **The key for the check with the real provider,** near the end of the step. You spend about $1 and at most $5, and make and delete a workspace and a key yourself. Without it 2.3 does not pass, and 2.4 does not start.
2. **The effort setting,** if you start with another one.

````text
We're building an L1 software factory in this repository from a public blueprint. BLUEPRINT.md says which one and pins the commit. Part 1, the decisions, and steps 2.1 and 2.2 are done: the evidence ledger, and the cells with their gateway, broker and firewall rule. The factory has moved to blueprint 1.3.0, and the separation test of step 1.3 has passed: tries 1, 2, 3, 4a, 5 and 6a of its plan, and 4b passed or was not shown. What 6b and 7 showed is in the log, and does not hold up this step. In this session, do only step 2.3: the budget meter at the gateway.

Start from an up-to-date `main` that holds step 2.2, the move to blueprint 1.3.0 and the result of the separation test, on a new branch called `step-2.3`.

Read first, in this order:
1. decisions/, all records
2. plans/2.3-budget-meter.md, the plan for this step
3. BLUEPRINT-FEEDBACK.md and the last entry of BUILD-LOG.md

I agree with the choices in section 3 of the plan.

The check with the real provider: yes, as task 11 describes it. I spend at most $5. I make the workspace, its cap and the key, I run the script, and I delete the key afterwards. Then the script makes one call with the deleted key, and it must be refused. Tell me when you need me, and then wait.

The token for each run is task 1, before the meter. I have decided that, so don't ask it again.

You may start the container services without installing a kernel. Other programs and containers on this machine are not ours. Don't stop or change them.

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
- Never create or use real factory keys or provider keys. Use throwaway test keys. The only exception is the check in task 11. You never open or ask for that key.
- Run attack tests only against this factory's own test data and test cells, never against anything else. That includes other machines on my network and real addresses on the internet.
- Never ask me for the administrator password, and never run anything with administrator rights yourself. Show me the script, and I run it.
- Ask me before spending money on models or creating accounts or repositories.
- Commit on that branch as you finish each task. Don't push or open a pull request until I say so.
- Don't change the blueprint repository.
- Never open, clone or search for the shared evals repository, and never write down its name.

Keep BUILD-LOG.md, with one entry per session. It is the source for a public how-to, which you don't write. An entry has:
- the step, and this prompt word for word
- the agent, model and effort used, elapsed time, and model cost if known (say "unknown", don't guess)
- what I decided or confirmed, and what only a person could do
- each correction I made, what caused it, and the instruction that would have prevented it
- what the "Done when" check showed, including failed attempts
- what the next person should do differently
Write entries as things happen, and never tidy away failures. Mark what is specific to our tools. Keep secrets, account names, personal details and private product details out of both logs.

Follow the plan's order of work: the token first, then the tries of section 5. Write tests first. Stop after task 8 and show me where you are. Go on when I say so. End with the evidence in section 8 of the plan. Then write a plan for step 2.4 that a fresh session can follow from this repository alone, and draft its prompt in NEXT-PROMPT.md. I'll edit it before I use it.
````
