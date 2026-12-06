"""Test necessary daily conditions for a three-meal pathway with licensed factors."""
import argparse
import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import csc_matrix
import menus_v2 as model


def bound(row, rice, seconds):
    dishes, scale, nx, objective, integer, upper, A, lo, hi = model.build(
        row, "basket", None, "feasNE"
    )
    # All remaining conditions depend on daily totals. Drop the fifteen
    # meal-specific rows, retain dish caps, and use one column per dish.
    count = len(dishes)
    columns = np.r_[np.arange(0, nx, 3), np.arange(nx, len(objective))]
    rows = np.r_[np.arange(count), np.arange(count + 15, len(lo))]
    daily = np.zeros((5, len(columns)))
    daily[0, :count] = scale
    daily[1, :count] = model.SVM[dishes, 0] * scale
    daily[2, :count] = model.SVM[dishes, 2] * scale
    daily[3, :count] = (model.IT.role.values[dishes] == 4) * scale
    daily[4, :count] = model.R["center"][dishes, 0] * scale
    constraints = [
        LinearConstraint(csc_matrix(A[rows][:, columns]), lo[rows], hi[rows]),
        LinearConstraint(csc_matrix(daily),
                         [3, 1.5, 2, 0, 0.6 * model.CASE.full_energy[row]],
                         [18, np.inf, np.inf, 3, np.inf]),
    ]
    top = upper[columns].copy()
    top[:count] = model.caps_for(row, "basket", None)[dishes] / scale
    bottom = np.zeros_like(top)
    if rice is not None:
        rice_index = np.flatnonzero(dishes == model.RICE).item()
        bottom[rice_index] = top[rice_index] = rice
    return milp(np.zeros(len(columns)), integrality=integer[columns],
                bounds=Bounds(bottom, top), constraints=constraints,
                options={"time_limit": seconds, "threads": 1})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("row", type=int)
    parser.add_argument("--rice-half-bowls", type=int, choices=range(7))
    parser.add_argument("--seconds", type=int, default=300)
    args = parser.parse_args()
    fit = bound(args.row, args.rice_half_bowls, args.seconds)
    print(args.row, args.rice_half_bowls, fit.status, fit.message)
