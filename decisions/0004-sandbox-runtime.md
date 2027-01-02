# 0004: Sandbox runtime

Status: **decided by the operator**, not confirmed (no presence key yet). Tested in step 2.2
Date: 2026-12-31, results added on 2027-01-01
Guide step: 1.4. Blueprint: 1.0.0, see [BLUEPRINT.md](../BLUEPRINT.md)
Updated: 2027-01-02, see the [note at the end](#note-of-2027-01-02-blueprint-130)

## Decision

**Apple container, pinned at 1.8.0, for every cell.** The operator's words: "Choose Apple container".

Podman 6.2.1 is the fallback the agent proposed. It is not adopted: switching to it is a new decision.

## The six capabilities

Desk answers, from the command's own help, its documentation and the blueprint's prototype P1 (which used 1.7.1). No cell was started.

| Capability | Apple container 1.8.0 | Podman 6.2.1, rootless |
| --- | --- | --- |
| 1. A network per run without a route out | Yes: `network create --internal` | Yes: `network create --internal` |
| 2. Stop and removal from outside | Yes: `kill`, `delete` | Yes |
| 3. An address per cell | Yes | No. A relay hides it, so one cell at a time |
| 4. Same digest twice | **Not shown** | **Not shown** |
| 5. A stated limit on cells at once | **None published.** We set 2 agent cells to start (guess G15) | One |
| 6. A clear error when a cell fails to start | **Not shown** | **Not shown** |
| Kernel | One per cell | One shared by all cells |
| Start and memory in P1 | About 0.9 s, 340 to 560 MiB | About 0.3 s, under 50 MiB |

## Results of step 2.2

On one Mac with macOS 27.3.1 and version 1.8.0. They replace the desk answers above for this runtime. Podman was not tried. Evidence: [all attacks](../plans/2.2-all-settings.txt), [the demonstration](../plans/2.2-demonstration.txt) and session 3 of the [build log](../BUILD-LOG.md).

| Capability | Result |
| --- | --- |
| 1. A network per run without a route out | **Yes, but not enough alone.** Without the firewall rule a cell [reaches every service of the host](../plans/2.2-before-the-firewall-rule.txt) that listens on all addresses. With the rule, only the factory's three ports |
| 2. Stop and removal from outside | **Yes.** A program that ignores every signal is gone in about 0.1 s |
| 3. An address per cell | **Yes, and a cell can forge it.** The rule stops forged senders, and each listener is tied to the bridge of its cell |
| 4. Same digest twice | **Yes, with our own script.** It writes the image from the pinned base. `container build` was not tried |
| 5. A stated limit on cells at once | **None from the runtime. Ours is 2**, and a third is refused. More than two were not tried |
| 6. A clear error when a cell fails to start | **Not from the runtime:** always exit code 1 and a text. Our control plane gives each case a reason of its own, and it does not count as a failed attempt |
| A kernel per cell | **Yes.** Two cells at once have different kernels |
| Start and memory | 0.5 s, and 17 to 20 MiB with an idle Python. An agent will need more |

**Escape suite: passed.** 25 rows with the guard on, 11 with the guard off and root in the cell, and one where the rule has a hole. None got out.

**After a restart of the machine** the firewall rule came back by itself, and the whole suite passed again. The container services did not come back, and were started by hand.

Also learned: the runtime accepts any amount of memory, and looks on the internet for an image that is missing. The factory sets the limits itself, and refuses a missing image before the runtime is asked.

## Why

A kernel per cell is what the guide prefers and what chapter 1 asks for cells that read untrusted content. It also keeps gate cells apart from agent cells, which is the designed answer to attack path C3. C3 stays on the open list until a test shows it.

## Trust

- Open source, Apache 2.0. 1.8.0 was published on 15 December 2026 and was the latest release on the day of this decision.
- Ten security advisories were published in 2026. The version ranges of all ten end at or before 1.8.0.
- One of them let a container run commands on the host through the Kubernetes add-on. The factory does not use that add-on.

## Rules that follow

1. The host firewall rule is required. The operator installs it once with administrator rights, and a system service loads it again after each restart. Without it the factory opens no cell to an agent.
2. The version does not update itself. A new one repeats the escape suite first.
3. Never used: published ports, forwarded login agents, host folders beyond what a cell needs, the Kubernetes add-on.

## Cost

$0. A Mac for every operator. Moving to another operating system means a new runtime.

## Still owed

| Check | When |
| --- | --- |
| Who starts the container services after a restart of the machine. They do not start by themselves | 2.4, or before the factory runs unattended |
| The same checks on the machine of the real factory | Part 3, steps 3 and 4 |
| More than two cells at once | When the limit is to be raised |
| Memory of a cell that builds and tests a Java product | 2.4 |

**Look again when:** an advisory touches the pinned version, a second operator has no Mac, or the escape suite fails.

## Note of 2027-01-02: blueprint 1.3.0

The text above is as it was decided then. What applies now, decided in [0008](0008-blueprint-1.3.0.md):

- **A kernel per cell is now required here,** because the factory lives in the operator's account and the operator signs without a touch. So **Podman is no fallback** in this setup.
- **If this runtime fails,** there is no approved replacement. Work in cells stops, and the operator chooses: another runtime with a kernel per cell, or a touch key or an account of its own, which would allow Podman with one cell at a time.
- Step 2.2 was this choice's conformance check, and it passed. It is repeated in setup step 3.

**Still owed,** besides the table above

| Check | Step | If it fails |
| --- | --- | --- |
| No agent cell reaches a gate cell (C3) | 2.4 | No agent cell beside a gate cell |
| The escape suite with the token for each run | 2.3, if the operator agrees to that task | 2.3 does not go on |
| The firewall rule from a test cell on the machine of the factory | Setup step 4, and after each restart | No cell starts |

The card: [sandbox runtime](../capabilities/sandbox-runtime.md).
