# 0001: First product

Status: **decided by the operator**: product, data classes and limits. The first draft's manual conditions were rejected and replaced
Date: 2026-12-31
Guide step: 1.1. Blueprint: 1.0.0, see [BLUEPRINT.md](../BLUEPRINT.md)

## Decision

The first product is **glacier-backup**, a command-line tool that backs up local folders to cold cloud storage. Looked at in commit `38f9e94916ae0b087bc193a696882b11909f74e3`.

> The first product for this factory should be glacier-backup.

## Options shown

| Option | Agent's view |
| --- | --- |
| ses-monitoring | Recommended: small, low harm |
| ses-to-q | Smallest, but reads whole emails from outsiders |
| New practice product | Closest to what the blueprint measured, proves less |
| **glacier-backup** | Most realistic, but a mistake can lose backups. **Chosen** |

The operator chose against the recommendation. No reason was given.

## What it is

- Public repository, Java 21, four modules, 3,283 lines of product code and 5,218 lines of Java tests.
- 221 of 221 unit tests pass, also in the build tool's offline mode. Run on the operator's machine, not in a cell.
- The integration tests were **not run** in this session. They start a storage emulator in a container, so they need a container service.
- A search found no keys and no personal data.
- **Every merge to the main branch publishes a release,** and the installation script fetches the latest one.

## Data classes and limits (confirmed)

The repository is published, so every folder is Public. The last two columns are ours, because the class alone does not show the harm (F14). Risk levels are those of the blueprint's chapter 4.

| Path | Data class | Risk | Factory may change it |
| --- | --- | --- | --- |
| `docs/`, `README.md`, `CONTRIBUTING.md` | Public | R0 | Yes |
| The `ls` and `restore-status` commands in `cli/` and `application/`: 251 lines that only read | Public | R1 | Yes, while the output format stays the same. A format change is R2 |
| The rest of `cli/` and `application/`, all of `domain/` and `infrastructure/` | Public | R3 | Not yet |
| Tests of the two read-only commands | Public | R1 | As a reviewed test change |
| All other tests | Public | R3 | Not yet |
| `examples/` | Public | R3 | Not yet: people copy these settings to real machines |
| `scripts/`, `Makefile` | Public | Person only | No: they run as administrator on a real storage device |
| `gradle/`, `gradlew*`, `*.gradle.kts`, `gradle.properties` | Public | Person only | No: they run code during the build |
| `.github/` | Public | Person only | No: it publishes releases |
| `LICENSE`, `.gitignore` | Public | Person only | No |

R3 is the default for anything not listed. It is stricter than needed in places, and is loosened when the component map is written. Deleting data is R3 in the blueprint, and the guide keeps R2 and R3 out of the factory until adversary agents and held-out tests exist.

## Testing, release, deployment and monitoring are automatic

The operator's intention, in their words:

> The intention for the factory is that is does the entire SDLC, and even deployments and monitoring.

> I do have a machine, locally on my network where the backups are running and where releases can be deployed and tested.

> All this should be automatic

This is also the blueprint's scope (decision D3, chapter 9). A routine release needs no person after its spec is approved.

| Subject | Rejected draft | What applies instead |
| --- | --- | --- |
| Integration tests | A person runs them before each release | They run by themselves in a closed cell, next to a storage emulator that is already in the image. No outside network is needed. The two test classes that now start their own container must accept an emulator that is already running |
| Release | A person starts each one | Automatic after a merge. Until the factory's own release path exists, the product's present pipeline goes on publishing at each merge, as it does today |
| Deployment | Real machines stay on a version a person tried | The delivery controller installs each release on the operator's machine, checks it, and rolls back by itself. This starts when that controller exists. Until then nothing is installed by the factory |
| Monitoring | Not mentioned | Health checks, alerts and undo run on the machine itself, because the factory's computer can sleep |

**Order.** The guide leaves delivery and the operations kit for later, "in the order your work asks for them". This work asks for them, so they come directly after the first merged change (Part 3, step 12), ahead of the other items that can wait.

**What still needs the operator's signature** (chapter 9, not configurable): the first release to a new environment, a change to infrastructure or a new secret, a data step that cannot be undone, and a change to the list of automatic actions.

**To solve before the first automatic deployment**

1. The machine holds real backups, and today's installer logs in as administrator. The blueprint allows no production credential that can delete data. The factory needs a narrow account that can only install, check and roll back.
2. A new version is first tried beside the running one, against test storage, and never against the real backups.
3. The machine must be able to undo an unconfirmed release on its own timer.

## Cost

- **Money now:** none.
- **Little room at first:** documentation and 251 of 3,283 lines, about 8%.
- **New work for Java:** test integrity (2.5) and the package path (2.9) were measured on other languages and registries.
- **More to build:** delivery, the operations kit and monitoring move forward. Nothing in that chapter was ever built or tested, so expect surprises.

## Risk that stays

A change that passes every gate and also does something hostile (B5) would here sit in a tool with access to backups. With automatic deployment, no person stands between such a change and the machine. What limits it: the factory may change only documentation and two read-only commands, the test storage run comes first, and the delivery account cannot delete data. None of these detects it.
