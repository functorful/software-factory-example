# Blueprint this factory is built from

| | |
| --- | --- |
| Repository | https://github.com/functorful/software-factory-blueprint |
| Folder | `blueprint/` only |
| Version | 1.3.0, 1 January 2027 |
| Commit | `3be3f9d0927a8cffc027916333a0b9b04b7d596845a4e5bc85de4849d8dd6a9d` |
| Git tree of `blueprint/` at that commit | `f1e60a348d529828b3b9c284131e1d22d8fe2f6a3d6a0152fec3a5a2de5cdf23` |

The build stays on this commit. Moving to another one is a decision for the operator, with its own record.

| Version | Commit | In use | Record |
| --- | --- | --- | --- |
| 1.0.0 | `6d91a070d1a6409d22237869d65379a63e6bd7e884a82e92824ea585b70dff95` | Until 2027-01-02, for Part 1 and steps 2.1 and 2.2 | – |
| 1.3.0 | `3be3f9d0927a8cffc027916333a0b9b04b7d596845a4e5bc85de4849d8dd6a9d` | Since 2027-01-02 | [0008](decisions/0008-blueprint-1.3.0.md) |

The repository moved to another owner on the host. The address used before still leads there.

`prototypes/` and `factory-prototypes/` are off limits for this build. The commands below never write them to disk.

## Get exactly this version

Run in an empty folder outside this repository:

```bash
git clone --filter=blob:none --no-checkout https://github.com/functorful/software-factory-blueprint.git blueprint-src
```

```bash
git -C blueprint-src sparse-checkout set --no-cone '/blueprint/'
```

```bash
git -C blueprint-src checkout 3be3f9d0927a8cffc027916333a0b9b04b7d596845a4e5bc85de4849d8dd6a9d
```

This must print the tree hash in the table:

```bash
git -C blueprint-src rev-parse HEAD:blueprint
```
