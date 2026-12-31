# Blueprint this factory is built from

| | |
| --- | --- |
| Repository | https://github.com/miguelaferreira/software-factory-blueprint |
| Folder | `blueprint/` only |
| Version | 1.0.0, 31 December 2026 |
| Commit | `6d91a070d1a6409d22237869d65379a63e6bd7e884a82e92824ea585b70dff95` |
| Git tree of `blueprint/` at that commit | `f876d8fdb8028196dab3ef2ac5832fd3dd3d56f95b110808d72f31914938ed14` |

The build stays on this commit. Moving to another one is a decision for the operator, with its own record.

`prototypes/` and `factory-prototypes/` are off limits for this build. The commands below never write them to disk.

## Get exactly this version

Run in an empty folder outside this repository:

```bash
git clone --filter=blob:none --no-checkout https://github.com/miguelaferreira/software-factory-blueprint.git blueprint-src
```

```bash
git -C blueprint-src sparse-checkout set --no-cone '/blueprint/'
```

```bash
git -C blueprint-src checkout 6d91a070d1a6409d22237869d65379a63e6bd7e884a82e92824ea585b70dff95
```

This must print the tree hash in the table:

```bash
git -C blueprint-src rev-parse HEAD:blueprint
```
