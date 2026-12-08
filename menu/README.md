# Recipe-menu reproduction

From the release root, rebuild the published results with Python:

```sh
python menu/scripts/reproduce.py --out output/menu
python menu/solver/smoke_solver.py
```

The first command reconstructs the 108 pathway-by-demographic cells from the one-day and weekly solver archives, checks them against the published cell data, draws Fig. 4 and exports Supplementary Tables 8–9 and the five data sheets of Supplementary Data 2. It checks every menu sheet against the distributed workbook. The second command checks a seven-day food-group infeasibility result without any private input. The reproduction dependencies are NumPy, pandas, SciPy, Matplotlib and openpyxl. The solver also needs SciPy with HiGHS MILP support (SciPy 1.9 or later). Use Python 3.12, NumPy 1.26.4, pandas 2.2.2, Matplotlib 3.9.2 and Arial for the reference layout. Without Arial the plot falls back to DejaVu Sans. The released per-menu footprint changes are rounded to the two decimals printed in Supplementary Data 2. Compared with the original high-precision drawing, panel a is identical; shifts of plotted values in b,c are below 0.005 percentage point. Numerical tables and published counts reproduce at their displayed precision.

| Publication item | Source files within this directory | Reconstructed outputs |
|---|---|---|
| Fig. 4a | `results/all.csv`, `results/day_checks.csv`, `results/week_summary.csv` → `results/day_week_by_cell.csv` | `Figure_4.png`, PDF, SVG, `Figure_4_source_data.csv`; `NE_initial` is the initial one-day classification, `NE` is the best-known one-day status, and `wk` is weekly status. |
| Fig. 4b,c | Weekly feasibility (`wk=Y`) and group-level footprint, NBS and cost columns in the same cell file, plus the 12 comparison weeks in `results/week2019_summary.csv` | Points and medians for 66 weekly menus and the `2019 food groups` row (comparison menus planned with each group's 2019 food group intakes as targets). `NBS − NBS2019` is in score points; cost change is `100 × (cost / cost2019 − 1)`. `Figure_4_comparison_differences.csv` gives, for each pathway, the median difference from the comparison menu of the same group (percentage points; NBS in points). |
| Supplementary Table 8 | Day/week cell file, `results/tol_0.5.csv`, `results/tol_2.csv`, `results/week_diagnose.csv`, `results/sensitivity.csv`, `results/sensitivity_checks.csv` | `Table_S8.csv`, tolerance counts by day/week/status, weekly diagnostics and the further sensitivity counts in `Table_S8_sensitivity.csv`. `B` means food-group targets with meal structure and variety, `BN` adds nutrition and `BE` adds the four footprints. |
| Supplementary Table 9 | `results/all.csv`: dietary-exclusions-only (`pattern`) runs with the `envmin` objective | `Table_S9.csv`. Largest change is the maximum of the four footprint percentage changes for the selected menu. |
| Supplementary Data 2 | `results/week_menus.csv`, `week_summary.csv`, `all.csv`, `day_week_by_cell.csv`, `week2019_summary.csv`, `day_witnesses.csv`, `sensitivity_menus.csv` | `Data2_*.csv` reproduces the five data sheets of `Supplementary_Data_2_menus.xlsx`. |

The ready-to-use figure/table source CSVs are in `source_data/`. For each status, `Y` means a feasible incumbent was found, `N` is solver-proven infeasibility, and `?` means the solver did not decide within the time limit. Day and week are separate models. A one-day cell is counted as infeasible when any run that carries a subset of its conditions is proven infeasible, including the cost-minimization run, which has the same nutritional and environmental conditions as the feasibility run. Under Flex, dishes that contain any food the pathway removes from the eight menu food groups (processed meat) are excluded from the library, so every Flex menu is free of processed meat. Women aged ≥70 under PSC had a feasible single day and a proven-infeasible week. The 12 rows marked `2019` in the historical day/week file are bookkeeping for the one-day baseline, not pathway results. Baseline weekly values come from the separate 12-row comparison file. Japanese dish titles are identifiers; these files contain no recipe text, photographs or cooking directions.

## Rebuild the dish inputs

```sh
python menu/scripts/prepare_recipes.py --out output/recipe_inputs.npz
```

This reconstructs the 406 × 27 per-serving nutrient matrix, 406 × 98 food-group gram matrix, five Food Guide serving counts and group-specific dashi cost adjustment from the 3,495 coded ingredient rows. The numerical coding file gives whole-recipe mass, edible fraction, food-state multiplier, stated portions, selected composition profile and Food Guide rule. The food assignment file supports split food groups and uses the author's edible gram basis per serving. The dry food table supplies dry and eaten-state water contents from the Japanese composition tables for dried daikon, shiitake and azuki; dried seaweeds retain their original pricing basis. Granulated dashi is repriced from category 97 to 98. Nutrition profiles include central author-assigned proxy values. Per-dish totals reproduce the solver inputs to numerical precision. The starting observations are the authors’ numeric coding of ingredient amounts and selected matches. The 388-recipe base library is documented in [Long et al.](https://doi.org/10.1038/s41597-023-02702-1) and its [version 3 source dataset](https://doi.org/10.6084/m9.figshare.22581394.v3). The per-dish source index gives Ajinomoto recipe card links; recipe instructions, images and copied ingredient prose are excluded. Annotations such as what counts as a main ingredient or a condiment are encoded in the Food Guide rule field, with quantities for executing that rule.

## Optional complete optimization with locally licensed factors

The published-results commands above use archived solutions and need no inventory license. An independent environmental-constrained optimization uses the four study-specific coefficients per gram of edible food in a local CSV. Each row corresponds to a 2019 NHNS category; IDs and names are in `inputs/foods.csv`. Supply `food_id,GHG,Land,Water,P_origin` for IDs 1–98. Units per edible gram are kg CO₂e including land-use change, m²·yr cropland, m³ blue water, and g mineral P respectively. These are calculated from the study's IDEA/ecoinvent inventory mapping and origin-adjusted phosphorus model. A database license alone does not supply this aligned CSV. In the authors’ two intermediate CSV formats, the equivalent command is:

```sh
python menu/solver/prepare_factors.py /local/site_food_groups.csv /local/origin_adjusted_P.csv /local/menu_factors.csv
export MENU_FACTORS=/local/menu_factors.csv
python menu/solver/smoke_solver.py
MENU_OUT="$PWD/output/full-menu-run" python menu/solver/run_full.py
```

The smoke test checks the public food-group result plus two all-constraint cases with those factors. Full runs start in an empty output directory and write all one-day, seven-day, 2019 comparison, diagnostic and two tolerance result sets. To tabulate an independent run, use `python menu/scripts/reproduce.py --results "$PWD/output/full-menu-run" --out "$PWD/output/full-menu-tables"`. Write these full-precision independent-solve outputs in your local work area. The scripts default to one process; `NPROC` controls parallelism. A worker building a dense weekly model can use substantial RAM. The original runs used up to ten workers, 180 s for one-day feasibility, 120 s for one-day optimization, 600 s for most weeks and 300 s for isolated constraint diagnoses. For tolerance sensitivity the seven-day objective is feasibility. At the published time limits some models had a feasible incumbent without proof of optimality; a fresh solve can return different menus, different medians or an undetermined case on another machine. All 66 feasible pathway weeks in the central archive were time-limited incumbents. Use the archived records to reproduce the figure data.

### Further sensitivity analyses

`solver/sensitivity_extra.py` reruns the four sets of models reported in the note to Supplementary Table 8 with the locally supplied factors. `day_long` solves the one-day model with all conditions again with an 1,800 s limit for the 13 pathway combinations whose 180 s run was undetermined. `maincap3` solves the seven-day model with the food-group and structural conditions alone for the 33 combinations proven infeasible under them, allowing main dishes three servings a week like other dishes. `nuts` adds nuts and seeds (NHNS food 24) to the Flex targets as a ninth group with a 25 g scale that also enters the summed deviation bound, for the seven-day and one-day models with and without the nutritional and environmental conditions. `budget` caps the seven-day mean GHG emissions at 1.267 kg CO₂e or mineral P fertilizer use at 5.62 g P per person per day for the 66 combinations with a qualifying week. Run them with `MENU_FACTORS=/local/menu_factors.csv NPROC=8 python menu/solver/sensitivity_extra.py day_long maincap3 nuts budget`. The archived statuses and summary outcomes are in `results/sensitivity.csv`, with task names `feasNE_1800`, `B_main3`, `nuts_week_all`, `nuts_week_B`, `nuts_day_all`, `nuts_day_B`, `cap_GHG` and `cap_P`, and `scripts/reproduce.py` tabulates them as `Table_S8_sensitivity.csv`. These runs are time-limited, so a fresh solve on another machine can resolve a different set of undetermined cases.

The archived time-limited statuses remain in `results/all.csv` and `results/sensitivity.csv`. The primary one-day classification for the 108 group–pathway combinations initially yielded 37 feasible, 61 infeasible and ten unresolved. Independent WSK menu and infeasibility checks, including the 1,800-second runs, resolve five more cells. The best-known totals are 40 feasible, 63 infeasible and five unresolved, including eight feasible and four infeasible WSK cases.

The food-group-only one-day nut test for women aged 40–49 under Flex also reached proven infeasibility in a repeat run. In `Table_S8_sensitivity.csv`, `Y`, `N` and `?` retain the original run statuses. The three `best_` columns include independent checks of the same condition set. The climate and phosphorus caps were tested separately: among the 66 combinations the counts (feasible, infeasible, unresolved) are (1, 63, 2) and (31, 31, 4), respectively.

`python menu/solver/check_schedules.py` rebuilds dish portions, food quantities, nutrients and costs from the 66 primary weekly menus, 50 sensitivity weeks, and eight single-day WSK witnesses. Set `MENU_FACTORS` to check the footprint ceilings as well. The script also derives the maximum nuts and seeds supply under strict Flex and the vegetarian and vegan upper bounds on main-dish servings under the original weekly repetition limits. To repeat the infeasibility checks for the two WSK groups, provide the local factors and run:

```sh
python menu/solver/day_bounds.py 69
for half_bowls in 0 1 2 3 4 5 6; do
    python menu/solver/day_bounds.py 99 --rice-half-bowls "$half_bowls"
done
```

The daily relaxation retains necessary conditions of the three-meal model. A solver status of 2 for the unrestricted daily relaxation or for every allowed rice total rules out the original case. The reference statuses are in `results/day_bound_results.csv`.

### Non-inventory model arrays

| File | Contents and units |
|---|---|
| `inputs/cases.csv` | 120 zero-based rows (12 groups × baseline and nine pathways), sex (女 women, 男 men), age, scenario, and the group's 2019 daily energy in kcal. |
| `inputs/dishes.csv` | 406 indexed dishes, original Japanese title, role code and dietary exclusion flags. Roles 0–7 correspond to staple, main, rice/noodle dish, side, soup, dessert, tofu/natto main, and other single foods. |
| `inputs/recipe_inputs.npz` | `center` per-serving nutrient quantities, 406 × 27; `servings` Japanese Food Guide staple, side, main, milk and fruit servings; `grams` corrected edible masses, 406 × 98; `extra_cost` case-by-dish dashi cost adjustments (JPY). |
| `inputs/pathway_inputs.npz` | Group and scenario food masses (`base_grams`, `target_grams`, `bg_grams`; g/day), baseline and background nutrients (order in `nutrients`), nutrition reference values (`ref`), baseline/target NBS, alcohol top-up masses and nutrient quantities per gram, prices in JPY/g, and baseline/target total daily costs. The solver recalculates environmental baselines and targets from edible food masses when locally supplied factors are available. |
| `results/week_todo_2019.csv` | The 12 distinct comparison row IDs for the weekly model. |

Only the published one-day incumbents carry footprint percentages in the public solver archive. Status and non-environmental values are retained across runs. For Table 9, the one-decimal maximum was rounded directly during release preparation to avoid double rounding from the two-decimal percentages. All data comparisons were made using the published group or case keys. Supplementary Data 2 contains 462 week-day rows, 66 weekly summaries, 64 single-day rows (40 pathway and 24 dietary-exclusions-only), 12 comparison menu summaries and 350 day records for the 50 successful weekly runs in the separate budget and nut-and-seed tests. The README in this packaged copy uses the final Table 9 number and explains the cost-objective label.
