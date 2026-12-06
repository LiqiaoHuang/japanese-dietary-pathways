"""Further menu sensitivity analyses reported in the note to Supplementary Table 8.

  day_long  one-day model with all conditions (feasNE) solved again with an 1,800 s limit, for every pathway
            combination whose 180 s feasNE run was undetermined
  maincap3  seven-day model with the food-group and structural conditions alone (B), with main dishes allowed three
            servings a week like other dishes, for every combination whose B diagnosis was proven infeasible
  nuts      Flex with nuts and seeds (NHNS food 24) as a ninth matched group, scale 25 g/person/day, counted in the
            summed deviation bound: seven-day B and all conditions, one-day feas and feasNE
  budget    seven-day model with all conditions plus a cap on the seven-day mean GHG emissions (1.267 kg CO2e, the
            highest benchmark covering all GHGs) or mineral P fertilizer use (Springmann et al., 5.62 g P), for every
            combination with a qualifying week

The combinations are read from results/day_week_by_cell.csv and results/week_diagnose.csv. Everything else follows
menus_v2.py and menus_week.py. Needs MENU_FACTORS (see the menu README).

  MENU_FACTORS=... NPROC=8 python menu/solver/sensitivity_extra.py day_long maincap3 nuts budget
      -> $MENU_OUT/sensitivity/<analysis>.csv
"""
import os, sys, time
from pathlib import Path
import numpy as np, pandas as pd
from scipy.optimize import milp, Bounds, LinearConstraint
import menus_v2 as M
import menus_week as MW

RESULTS = Path(__file__).resolve().parents[1] / 'results'
OUT = M.OUT / 'sensitivity'
PATHWAYS = ['Ani-25', 'Ani-50', 'Ani-75', 'Ani-100', 'PSC', 'VGT', 'VGN', 'WSK', 'Flex']
NUT, WNUT = 23, 25.                                       # zero-based index of NHNS food 24 (nuts and seeds), scale in g
BUDGET = {'GHG': 1.267, 'P': 16e12 / 7794798739 / 365}    # kg CO2e and g P per person per day
CFG = dict(nuts=False, main_cap=2)
_build_week, _build_day = MW.build_week, M.build


def add_nut(i, d, sc, f, integ, ub, Am, lo, hi, nx, ndays):
    """Append |nuts - target| / 25 <= 1 as a ninth deviation variable that also enters the summed bound of 2."""
    tgt, c0 = M.A['target_grams'][i][NUT], M.A['bg_grams'][i][NUT]
    nv = Am.shape[1]; coef = np.zeros(nv + 1)
    coef[:nx] = np.repeat(M.GR[d, NUT] * sc / ndays / WNUT, nx // len(d))
    dv = np.zeros(nv + 1); dv[nv] = -1
    Am = np.hstack([Am, np.zeros((Am.shape[0], 1))])
    srow = np.flatnonzero((hi == 2) & (Am[:, nv - 8:nv] == 1).all(1) & (np.abs(Am[:, :nv - 8]).sum(1) == 0))
    assert len(srow) == 1, srow
    Am[srow[0], nv] = 1
    Am = np.vstack([Am, coef + dv, -coef + dv])
    lo = np.r_[lo, -np.inf, -np.inf]; hi = np.r_[hi, (tgt - c0) / WNUT, (c0 - tgt) / WNUT]
    f = np.r_[f, 1. if f[nv - 8:nv].any() else 0.]; integ = np.r_[integ, 0]; ub = np.r_[ub, 1.]
    return f, integ, ub, Am, lo, hi


def build_week(i, layer, pattern, useN=True, useE=True):
    saved = MW.MAIN.copy()
    if CFG['main_cap'] == 3: MW.MAIN[:] = False
    try: d, sc, nx, f, integ, ub, Am, lo, hi = _build_week(i, layer, pattern, useN, useE)
    finally: MW.MAIN[:] = saved
    if CFG['nuts'] and layer == 'basket' and M.CASE.scenario[i] == 'Flex':
        f, integ, ub, Am, lo, hi = add_nut(i, d, sc, f, integ, ub, Am, lo, hi, nx, MW.NDAY)
    return d, sc, nx, f, integ, ub, Am, lo, hi


def build_day(i, layer, pattern, obj):
    d, sc, nx, f, integ, ub, Am, lo, hi = _build_day(i, layer, pattern, obj)
    if CFG['nuts'] and layer == 'basket' and M.CASE.scenario[i] == 'Flex':
        f, integ, ub, Am, lo, hi = add_nut(i, d, sc, f, integ, ub, Am, lo, hi, nx, 1)
    return d, sc, nx, f, integ, ub, Am, lo, hi


MW.build_week, M.build = build_week, build_day


def nut_grams(x, d, sc, nx, ndays):
    return float(x[:nx].reshape(len(d), -1).round().sum(1) * sc @ M.GR[d, NUT] / ndays)


def week(i, useN=True, useE=True, cap=None, tl=600):
    d, sc, nx, f, integ, ub, Am, lo, hi = MW.build_week(i, 'basket', None, useN, useE)
    if cap is not None:
        w = M.A['environment'][:, {'GHG': 0, 'P': 3}[cap]]
        v = np.zeros(Am.shape[1])
        v[:nx] = np.repeat((M.GR[d] @ w) * sc, MW.NDAY * MW.NM) / MW.NDAY
        for t in range(MW.NDAY): v[nx + 2 * t: nx + 2 * t + 2] = w[M.ALC] / MW.NDAY
        Am = np.vstack([Am, v]); lo = np.r_[lo, -np.inf]; hi = np.r_[hi, BUDGET[cap] - M.A['bg_grams'][i] @ w]
    r = milp(f, integrality=integ, bounds=Bounds(np.zeros(len(f)), ub), constraints=LinearConstraint(Am, lo, hi),
             options={'time_limit': tl, 'mip_rel_gap': 1e-3, 'presolve': True})
    if r.x is None: return dict(status='infeasible' if r.status == 2 else 'undetermined')
    s, days = MW.evaluate_week(i, d, sc, r.x, nx)
    be = M.A['base_env'][i]
    return dict(s, menus=days, status='optimal' if r.status == 0 else 'time_limit', nuts_g=nut_grams(r.x, d, sc, nx, MW.NDAY),
                GHG_kg=be[0] * (1 + s['GHG_pct'] / 100), P_g=be[3] * (1 + s['P_pct'] / 100))


def specs(analysis):
    cells = pd.read_csv(RESULTS / 'day_week_by_cell.csv'); cells = cells[cells.scenario.isin(PATHWAYS)]
    if analysis == 'day_long':
        return [('feasNE_1800', 'day', i, {}, dict(obj='feasNE', tl=1800)) for i in sorted(cells[cells.feasNE == '?'].row)]
    if analysis == 'maincap3':
        diag = pd.read_csv(RESULTS / 'week_diagnose.csv')
        rows = sorted(diag[(diag.sets == 'B') & (diag.status == 'infeasible')].row)
        return [('B_main3', 'week', i, dict(main_cap=3), dict(useN=False, useE=False)) for i in rows]
    if analysis == 'nuts':
        rows = sorted(cells[cells.scenario == 'Flex'].row)
        return [s for i in rows for s in (('nuts_week_all', 'week', i, dict(nuts=True), {}),
                                          ('nuts_week_B', 'week', i, dict(nuts=True), dict(useN=False, useE=False)),
                                          ('nuts_day_all', 'day', i, dict(nuts=True), dict(obj='feasNE', tl=180)),
                                          ('nuts_day_B', 'day', i, dict(nuts=True), dict(obj='feas', tl=180)))]
    if analysis == 'budget':
        rows = sorted(cells[cells.wk == 'Y'].row)
        return [(f'cap_{c}', 'week', i, {}, dict(cap=c)) for i in rows for c in ('GHG', 'P')]
    raise SystemExit(f'unknown analysis {analysis}')


def job(spec):
    task, kind, i, cfg, kw = spec
    CFG.update(dict(nuts=False, main_cap=2), **cfg)
    if kind == 'week': r = week(i, **kw)
    else:
        r = M.solve(i, 'basket', None, kw['obj'], tl=kw['tl'])
    c = M.CASE.iloc[i]
    return dict(task=task, row=i, sex=c.sex, age=c.age, scenario=c.scenario, **r)


if __name__ == '__main__':
    from multiprocessing import Pool
    M.require_environment(); OUT.mkdir(parents=True, exist_ok=True)
    for analysis in sys.argv[1:]:
        todo, res, menus = specs(analysis), [], []
        with Pool(int(os.environ.get('NPROC', 1))) as pool:
            for k, r in enumerate(pool.imap_unordered(job, todo)):
                for day in r.pop('menus', []):
                    menus.append(dict(task=r['task'], row=r['row'], sex=r['sex'],
                                      age=r['age'], scenario=r['scenario'], **day))
                res.append(r); print(analysis, k + 1, len(todo), r['task'], r['row'], r['status'], flush=True)
        pd.DataFrame(res).sort_values(['task', 'row']).to_csv(OUT / f'{analysis}.csv', index=False, encoding='utf-8-sig')
        if menus:
            pd.DataFrame(menus).sort_values(['task','row','day']).to_csv(OUT / f'{analysis}_menus.csv', index=False)
    print('DONE')
