# Prompt for the next session

Draft. Edit it before use. It names the effort setting, so change that line if you start with another one. Start the session in this repository, in a mode that lets the agent work and not only plan. Step 2.1 must be on `main` first.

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
