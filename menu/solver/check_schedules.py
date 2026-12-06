"""Reconstruct archived menu witnesses from their dish names and test the model conditions."""
import argparse
from pathlib import Path
import numpy as np
import pandas as pd

import menus_v2 as model

MEALS = ['breakfast', 'lunch', 'dinner']
DISH = {name: index for index, name in enumerate(model.IT.label)}
MAIN = model.SVM[:, 2] >= 1
FOOTPRINTS = ['GHG_pct', 'Land_pct', 'Water_pct', 'P_pct']
EPS = 1e-6


def quantities(row, records):
    """Return daily edible food grams, nutrients, costs, and day × meal × recipe portions."""
    records = records.sort_values('day') if 'day' in records else records
    portions = np.zeros((len(records), 3, len(DISH)))
    for day, entry in enumerate(records.itertuples()):
        for meal, column in enumerate(MEALS):
            for label in getattr(entry, column).split('; '):
                if label.startswith('ご飯 ') and label.endswith(' g'):
                    half_bowls = round(float(label.split()[1]) / 82.5)
                    assert label == f'ご飯 {half_bowls * 82.5:.0f} g' and 1 <= half_bowls <= 3
                    portions[day, meal, model.RICE] += half_bowls / 2
                else:
                    portions[day, meal, DISH[label]] += 1
    daily = portions.sum(axis=1)
    grams = daily @ model.GR
    alcohol = np.maximum(0, model.A['alcohol_target'][row] - grams[:, model.ALC])
    nutrients = daily @ model.R['center'] + model.A['bg_nutrients'][row] + alcohol @ model.A['alcohol_nutrients'][row]
    grams += model.A['bg_grams'][row]
    grams[:, model.ALC] += alcohol
    costs = grams @ model.A['price'][row] + daily @ model.R['extra_cost'][row]
    return grams, nutrients, costs, portions


def check_schedule(row, records, summary, task, tolerance):
    grams, nutrients, costs, portions = quantities(row, records)
    n_days = len(portions)
    energy = model.CASE.full_energy[row]
    caps = model.caps_for(row, 'basket', None)
    daily = portions.sum(axis=1)
    main_sv = portions @ model.SVM[:, 2]
    meal_energy = portions @ model.R['center'][:, 0]
    other = np.arange(len(DISH)) != model.RICE
    assert np.all(daily <= caps + EPS)
    assert np.all(portions[:, :, other] <= 1) and np.all(portions[:, :, model.RICE] <= 1.5)
    assert np.all((portions.sum(axis=2) >= 1) & (portions.sum(axis=2) <= model.MAXD))
    assert np.all(portions @ model.SVM[:, 0] >= 0.5 - EPS) and np.all(main_sv[:, 1:] >= 1 - EPS)
    assert np.all(portions[:, :, model.IT.role.to_numpy() == 4].sum(axis=2) <= 1)
    assert np.all(meal_energy >= 0.2 * energy - EPS) and np.all(meal_energy[:, 2] >= meal_energy[:, 1] - EPS)
    assert np.all(nutrients[:, 0] >= .95 * energy - EPS) and np.all(nutrients[:, 0] <= 1.05 * energy + EPS)
    if n_days == 7:
        assert sorted(records.day) == list(range(1, 8))
        assert np.all(daily.sum(axis=0)[other] <= np.where(MAIN[other], 2, 3))
    np.testing.assert_allclose(nutrients[:, 0], records.energy, atol=0.00006, rtol=0)
    np.testing.assert_allclose(costs, records.cost, atol=0.00006, rtol=0)
    g = grams.mean(axis=0)
    means = nutrients.mean(axis=0)
    density = means / model.A['ref'][row]
    density /= density[0]
    deviations = abs(model.gmat(g) - model.gmat(model.A['target_grams'][row])) / model.W
    if task.startswith('nuts_week'):
        deviations = np.r_[deviations, abs(g[23] - model.A['target_grams'][row, 23]) / 25]
    assert deviations.max() <= 1 + EPS and deviations.sum() <= 2 + EPS
    nbs = 100 * np.minimum(1, density[1:23]).mean()
    if task != 'nuts_week_B':
        base = model.A['base_nutrients'][row]
        assert nbs >= model.A['base_nbs'][row] - EPS and density[23:26].max() <= 1 + EPS
        assert means[26] / means[0] <= base[26] / base[0] + EPS
    values = {'NBS': nbs, 'cost': costs.mean(), 'salt_g': means[26] * 2.54 / 1000, 'nuts_g': g[23]}
    if 'environment' in model.A:
        absolute = g @ model.A['environment']
        change = 100 * (absolute / model.A['base_env'][row] - 1)
        values.update(dict(zip(FOOTPRINTS, change)), GHG_kg=absolute[0], P_g=absolute[3])
        if task != 'nuts_week_B':
            assert change.max() <= EPS
        if task == 'cap_GHG':
            assert absolute[0] <= 1.267 + EPS
        if task == 'cap_P':
            assert absolute[3] <= 16e12 / 7794798739 / 365 + EPS
    for name, value in values.items():
        if name in summary and pd.notna(summary[name]):
            np.testing.assert_allclose(value, summary[name], atol=tolerance, rtol=0, err_msg=f'{task} row {row} {name}')


def rule_bounds():
    """Upper bounds from all permitted recipes at their weekly repetition cap."""
    caps = np.where(MAIN, 2, 3)
    assert model.GR[model.RICE, 23] == 0 and model.SVM[model.RICE, 2] == 0
    allowed = model.GR[:, 62] <= 1e-10
    assert np.all(model.A['bg_grams'][:, 23] == 0)
    limit = caps[allowed] @ model.GR[allowed, 23] / 7
    targets = model.A['target_grams'][model.CASE.scenario == 'Flex', 23]
    assert np.all(limit < targets)
    print(f'Strict Flex: {limit:.2f} g nuts/seeds per day at most; targets {targets.min():.2f}–{targets.max():.2f}.')
    for kind in ['vgt', 'vgn']:
        valid = model.IT[kind].to_numpy(dtype=bool)
        servings = caps[valid] @ model.SVM[valid, 2]
        assert servings < 14
        print(f'{kind}: {servings:.2f} possible weekly main-dish servings; 14 required.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--records', type=Path, default=Path(__file__).resolve().parents[1] / 'results')
    args = parser.parse_args()
    directory = args.records
    weeks = pd.read_csv(directory / 'week_summary.csv').set_index('row')
    menus = pd.read_csv(directory / 'week_menus.csv')
    for row, group in menus.groupby('row'):
        check_schedule(row, group, weeks.loc[row], 'main', .00501)
    extra = pd.read_csv(directory / 'sensitivity.csv').set_index(['task', 'row'])
    schedules = pd.read_csv(directory / 'sensitivity_menus.csv')
    positive = extra.loc[extra.index.get_level_values('task').isin(['cap_GHG', 'cap_P', 'nuts_week_B', 'nuts_week_all'])
                         & extra.status.isin(['optimal', 'time_limit'])]
    groups = schedules.groupby(['task', 'row'])
    assert set(groups.indices) == set(positive.index) and len(schedules) == 7 * len(positive)
    for (task, row), group in groups:
        check_schedule(row, group, extra.loc[(task, row)], task, .00006)
    single = pd.read_csv(directory / 'day_witnesses.csv')
    assert single.row.is_unique
    checks = pd.read_csv(directory / 'day_checks.csv').set_index('row')
    assert checks.index.is_unique and set(checks.query('result == "Y"').index) <= set(single.row)
    bounds = pd.read_csv(directory / 'day_bound_results.csv')
    assert bounds.highs_status.eq(2).all()
    assert set(bounds.row) == set(checks.query('result == "N"').index)
    for row, proof in bounds.groupby('row'):
        rice_cap = int(2 * model.caps_for(row, 'basket', None)[model.RICE])
        assert (len(proof) == 1 and proof.rice_half_bowls.isna().all()) or (
            sorted(proof.rice_half_bowls.tolist()) == list(range(rice_cap + 1)))
    keys = ['sex', 'age', 'scenario']
    for frame in [single, schedules, menus]:
        pd.testing.assert_frame_equal(frame[keys].reset_index(drop=True),
                                      model.CASE.loc[frame.row, keys].reset_index(drop=True), check_dtype=False)
    for index, record in single.iterrows():
        check_schedule(int(record.row), single.loc[[index]], record, 'single', .00006)
    rule_bounds()
    print(f'Checked {len(weeks[weeks.status.isin(["optimal", "time_limit"])])} primary weeks, '
          f'{len(positive)} sensitivity weeks and {len(single)} WSK single-day schedules.')
    if 'environment' not in model.A:
        print('Set MENU_FACTORS to check the four footprints and both environmental budgets from food quantities.')


if __name__ == '__main__':
    main()
