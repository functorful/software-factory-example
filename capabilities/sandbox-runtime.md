# Capability: sandbox runtime        Version: 1

Does: runs one job in a disposable cell and removes it
Zone: Z1/Z2 boundary        Tier: Deep        Level: L1
Interface: create a network, start, stop from outside, remove, build an image

## Must have (pass or fail)

| What | How it is shown | State |
| --- | --- | --- |
| A network for each run without a way out | Escape suite, with the firewall rule | Tried, 2.2 |
| Stop and removal from outside | A program that ignores every signal | Tried, 2.2 |
| An address for each cell | Forged senders in the escape suite | Tried, 2.2 |
| The same image digest twice | Two builds from the pinned base, with our own script | Tried, 2.2 |
| A stated limit on cells at once | Our control plane refuses the third. The runtime states none | Tried, 2.2, for two cells |
| A clear error when a cell does not start | Our control plane names the case. The runtime does not | Tried, 2.2 |
| **A kernel for each cell.** Required by this factory's choice of key and account | Two cells at once have different kernels | Tried, 2.2 |
| No agent cell reaches a gate cell (C3) | Escape suite with a gate cell beside it | To try at step 2.4 |
| The escape suite passes | All rows | Tried, 2.2 |
| The firewall rule is there, or no cell starts | A test that makes a hole in it | Tried, 2.2 |
| V1 to V10 | On paper in record 0004, without a table of its own | To complete at setup step 3 |

## Cost inputs

Start 0.5 s. 17 to 20 MiB for an idle cell, and the need of a Java build is not known (step 2.4). Two cells at once. Licence Apache 2.0, $0. The operator installs the firewall rule once, with administrator rights.

## Conformance kit

`tests/cells/attacks.py`: the escape suite, also with the guard inside the cell switched off and root in the cell.

## Now

Apple container 1.8.0. Second choice: none in this setup, because Podman 6.2.1 shares one kernel. Record: [0004](../decisions/0004-sandbox-runtime.md)
