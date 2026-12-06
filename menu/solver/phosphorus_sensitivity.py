"""Recalculate phosphorus in fixed weekly menus and their corresponding 2019 diets."""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd

import menus_v2 as model
from check_schedules import quantities


def calculate(factor_path):
    factors = pd.read_csv(factor_path).set_index('FoodID', verify_integrity=True)
    ids = list(range(1, 99))
    if sorted(factors.index) != ids:
        raise ValueError('Expected one coefficient for each of the 98 food categories')
    columns = ['identified_feed', 'IDEA_original_trace']
    coeff = factors.loc[ids, columns].to_numpy()
    if not np.isfinite(coeff).all() or (coeff < 0).any():
        raise ValueError('Invalid mineral phosphorus input in g P per g of food')
    folder = Path(__file__).resolve().parents[1] / 'results'
    records = pd.read_csv(folder / 'week_menus.csv')
    saved = pd.read_csv(folder / 'week_summary.csv').set_index('row')
    rows = []
    for row, dishes in records.groupby('row'):
        if len(dishes) != 7 or sorted(dishes.day) != list(range(1, 8)):
            raise ValueError(f'Expected a complete seven-day menu for row {row}')
        grams, _, _, _ = quantities(row, dishes)
        baseline = model.A['base_grams'][row] @ coeff
        change = 100 * ((grams.mean(axis=0) @ coeff) / baseline - 1)
        np.testing.assert_allclose(change[0], saved.loc[row, 'P_pct'], atol=.00501, rtol=0)
        rows.append((model.CASE.scenario[row], change[0] > 1e-6, change[1] > 1e-6))
    matched = pd.DataFrame(rows, columns=['scenario', 'origin_adjusted_above', 'original_IDEA_above'])
    return matched.groupby('scenario', as_index=False).agg(
        saved_weeks=('scenario', 'size'), origin_adjusted_above=('origin_adjusted_above', 'sum'),
        original_IDEA_above=('original_IDEA_above', 'sum'))


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('factors', type=Path, help='Licensed importP_g_per_g.csv from inventory/run.py origin-p')
    cli.add_argument('--out', type=Path, required=True)
    args = cli.parse_args()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    calculate(args.factors).to_csv(args.out, index=False)
