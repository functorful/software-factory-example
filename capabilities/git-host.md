# Capability: git host        Version: 1

Does: keeps the factory's records and its products, and runs the routines
Zone: outside the operators' machines, an allowed remote        Tier: Deep        Level: L1
Interface: fetch, push, rules on branches, workflow runs, a list of who has access

## Must have (pass or fail)

| What | How it is shown | State |
| --- | --- | --- |
| A credential limited to one repository | The separation test | Documented. To try before step 2.3 |
| A routine's credential writes only the notes (SR2) | Separation test, tries 1 to 3 | To try before step 2.3 |
| A proposal starts no job (SR3) | Separation test, try 4a | To try before step 2.3 |
| A pull request from outside starts no job without an approval | Separation test, try 4b, with an outside account | To try before step 2.3, or before setup step 12 if there is no such account |
| Normal work cannot read the private eval set (SR8) | Separation test, try 5 | To try before step 2.3 |
| A credential that can only read sees the host's rules | Separation test, try 6a | To try before step 2.3 |
| On the product's main branch: no force-push or deletion, one merge identity, signed commits only (SR7) | An unsigned push is refused | Documented. To try at setup step 2 |
| A removed rule is noticed (K6) | Remove a rule on a scratch repository | To try at step 2.8 |
| SR1, SR4, SR5, SR6 | The factory's own checks and the layout | To try at setup step 7 |
| V1 to V10 | On paper in record 0002, without a table of its own | To complete before setup step 6 |

## Cost inputs

$0 on the Free plan: standard runners are free in public repositories. Workflow budget of $0, set to stop.

## Conformance kit

The separation test of the blueprint's chapter 3, on the exact host, plan and layout, with scratch repositories. It is repeated when one of the three changes. The exit drill copies all records to another host, before setup step 12.

## Now

GitHub, Free plan. Second choice: none adopted. Records: [0002](../decisions/0002-git-host-and-plan.md) and [0003](../decisions/0003-record-layout.md)
