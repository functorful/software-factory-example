# 0004: Sandbox runtime

Status: **decided by the operator**, not confirmed (no presence key yet), not tested here
Date: 2026-12-31
Guide step: 1.4. Blueprint: 1.0.0, see [BLUEPRINT.md](../BLUEPRINT.md)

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

## Why

A kernel per cell is what the guide prefers and what chapter 1 asks for cells that read untrusted content. It also keeps gate cells apart from agent cells, which is the designed answer to attack path C3. C3 stays on the open list until a test shows it.

## Trust

- Open source, Apache 2.0. 1.8.0 was published on 15 December 2026 and was the latest release on the day of this decision.
- Ten security advisories were published in 2026. The version ranges of all ten end at or before 1.8.0.
- One of them let a container run commands on the host through the Kubernetes add-on. The factory does not use that add-on.

## Rules that follow

1. The host firewall rule is required. The operator installs it with administrator rights, and again after each restart. Without it the factory starts no cell.
2. The version does not update itself. A new one repeats the escape suite first.
3. Never used: published ports, forwarded login agents, host folders beyond what a cell needs, the Kubernetes add-on.

## Cost

$0. A Mac for every operator. Moving to another operating system means a new runtime.

## Still owed

| Check | When |
| --- | --- |
| Escape suite, also with the guard inside the cell switched off | 2.2 |
| Capabilities 4, 5 and 6 | 2.2, and Part 3 step 3 |
| Memory of a cell that builds and tests a Java product | 2.4 |

**Look again when:** an advisory touches the pinned version, a second operator has no Mac, or the escape suite fails.
