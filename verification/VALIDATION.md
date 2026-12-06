# Reproduction checks

Run `python reproduce.py --out output` with Python 3.12.7.

| Check | Result |
|---|---|
| Figure and table data | 44 regenerated CSV files match the reference values at the documented precision. |
| Data S1 | 32,046 cells across 46 worksheets match the source CSVs. The means and ranges in Tables S4 and S6 match the group data. |
| Data S2 | Five worksheets match the archived records, including the 50 successful weekly budget and nut-and-seed runs. Primary single-day statuses across 108 group–pathway combinations are 40 feasible, 63 infeasible and five unresolved. The weekly counts are 66 feasible and 42 infeasible. Table S8 distinguishes original solver statuses from later verified results. |
| Recipe inputs | Nutrients, food-group quantities and Food Guide servings were rebuilt for 406 recipes. |
| Solver | A new seven-day feasibility check reproduces the result for the vegan pathway in women aged 20–29 under the food-group constraints. |

The public workflow uses archived menu solutions. See [inventory inputs](../inventory/README.md) and [menu optimization](../menu/README.md) to run the models with licensed environmental data.
