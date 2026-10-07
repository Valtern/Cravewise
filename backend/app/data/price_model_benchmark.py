"""Local CPU calibration experiment; sklearn is optional and never a runtime dependency."""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import HuberRegressor, Ridge
from sklearn.model_selection import KFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

ROOT = Path(__file__).parent
SEED = 20261007


def proxies(targets, donors):
    values, features = [], []
    for row in targets:
        pool = [d for d in donors if d["canonical"] != row["canonical"]]
        family = [d for d in pool if d["family"] == row["family"] and d["kind"] == row["kind"]]
        pool = family or [d for d in pool if d["kind"] == row["kind"]] or pool
        rates = sorted(float(d["price"]) * 100 / float(d["quantity"]) for d in pool)
        value = rates[len(rates) // 2]
        values.append(value)
        features.append([np.log(value), np.log1p(len(pool)), row["family"], row["kind"]])
    return np.array(values), np.array(features, dtype=object)


def calibrator(name):
    transform = ColumnTransformer(
        [
            ("numeric", StandardScaler(), [0, 1]),
            ("category", OneHotEncoder(handle_unknown="ignore", sparse_output=False), [2, 3]),
        ]
    )
    model = {
        "ridge": Ridge(alpha=10),
        "huber": HuberRegressor(epsilon=1.35, alpha=1, max_iter=1000),
        "forest": RandomForestRegressor(
            n_estimators=100, max_depth=3, min_samples_leaf=5, random_state=SEED, n_jobs=1
        ),
    }[name]
    return make_pipeline(transform, model)


def predict(name, train, test):
    proxy, features = proxies(test, train)
    if name == "deterministic":
        return proxy
    training_proxy, training_features = proxies(train, train)
    y = np.array([float(r["price"]) * 100 / float(r["quantity"]) for r in train])
    model = calibrator(name).fit(training_features, np.log(y / training_proxy))
    return proxy * np.clip(np.exp(model.predict(features)), 0.5, 2)


def metrics(actual, predicted):
    error = predicted - actual
    percentage = np.abs(error) / actual
    return dict(
        n=len(actual),
        mae=float(np.mean(np.abs(error))),
        median_absolute_error=float(np.median(np.abs(error))),
        mape=float(np.mean(percentage)),
        median_percentage_error=float(np.median(percentage)),
        rmse=float(np.sqrt(np.mean(error**2))),
        underestimation_rate=float(np.mean(error < 0)),
        overestimation_rate=float(np.mean(error > 0)),
        large_miss_rate=float(np.mean(percentage > 0.5)),
        large_underestimate_rate=float(np.mean(error / actual < -0.5)),
        asymmetric_loss=float(np.mean(np.where(error < 0, -2 * error, error))),
    )


def evaluate():
    inputs_bytes = (ROOT / "price_model_inputs.json").read_bytes()
    inputs = json.loads(inputs_bytes)
    rows = inputs["anchors"]
    catalog = json.loads((ROOT / "price_model_catalog.json").read_text(encoding="utf8"))
    legacy = {r["canonical"]: r["legacy"] for r in catalog["ingredients"]}
    actual = np.array([float(r["price"]) * 100 / float(r["quantity"]) for r in rows])
    indices = np.random.default_rng(SEED).permutation(len(rows))
    test_indices, dev_indices = indices[:12], indices[12:]
    dev, test = [rows[i] for i in dev_indices], [rows[i] for i in test_indices]
    dev_y = actual[dev_indices]
    result = dict(
        seed=SEED,
        inputs_sha256=hashlib.sha256(inputs_bytes).hexdigest(),
        training_n=len(dev),
        test_n=len(test),
        truth="54 compatible Taiwan direct mass references; not universal retail checkout truth",
        validation=(
            "Five ingredient-disjoint folds within 42 development ingredients; "
            "12 final ingredients untouched by fitting or margin selection"
        ),
        development_ingredients=[r["canonical"] for r in dev],
        test_ingredients=[r["canonical"] for r in test],
        features=["log donor estimate", "log donor count", "reviewed family", "reference kind"],
        algorithms={},
    )
    for name in ["deterministic", "ridge", "huber", "forest"]:
        cv = np.zeros(len(dev))
        for train_i, val_i in KFold(5, shuffle=True, random_state=SEED).split(dev):
            cv[val_i] = predict(name, [dev[i] for i in train_i], [dev[i] for i in val_i])
        margin_scores = {str(m): metrics(dev_y, cv * m) for m in [1, 1.10, 1.15, 1.25, 1.50]}
        margin = min(margin_scores, key=lambda m: margin_scores[m]["asymmetric_loss"])
        test_prediction = predict(name, dev, test) * float(margin)
        result["algorithms"][name] = dict(
            margin=margin,
            cv=margin_scores[margin],
            margin_sensitivity=margin_scores,
            held_out=metrics(actual[test_indices], test_prediction),
            test_rows=[
                dict(
                    canonical=r["canonical"],
                    actual=float(actual[i]),
                    predicted=float(p),
                    family=r["family"],
                )
                for r, i, p in zip(test, test_indices, test_prediction, strict=True)
            ],
        )
    fallback = np.array(
        [
            float(legacy[r["canonical"]]["price"]) * 100 / float(legacy[r["canonical"]]["quantity"])
            for r in test
        ]
    )
    result["legacy_held_out"] = metrics(actual[test_indices], fallback)
    history = inputs["historical"]
    current = {r["canonical"]: actual[i] for i, r in enumerate(rows)}
    hy = np.array([current[r["canonical"]] for r in history])
    hp = np.array(
        [
            float(r["price"]) * float(inputs["inflation"]["new_index"]) / float(r["index"])
            for r in history
        ]
    )
    result["historical_temporal"] = dict(
        n=len(history),
        adjusted=metrics(hy, hp),
        unadjusted=metrics(hy, np.array([float(r["price"]) for r in history])),
        decision="Seasonal produce CPI transfer is diagnostic only; not deployed",
    )
    stress_y, stress_p = [], []
    for family in sorted({r["family"] for r in rows}):
        held = [r for r in rows if r["family"] == family]
        donors = [r for r in rows if r["family"] != family]
        stress_y.extend(float(r["price"]) * 100 / float(r["quantity"]) for r in held)
        stress_p.extend(
            predict("deterministic", donors, held)
            * float(result["algorithms"]["deterministic"]["margin"])
        )
    result["leave_family_out"] = metrics(np.array(stress_y), np.array(stress_p))
    base = result["algorithms"]["deterministic"]["held_out"]
    winners = [
        n
        for n, r in result["algorithms"].items()
        if n != "deterministic"
        and r["held_out"]["mae"] < 0.9 * base["mae"]
        and r["held_out"]["underestimation_rate"] <= base["underestimation_rate"]
        and r["held_out"]["large_underestimate_rate"] <= base["large_underestimate_rate"]
        and r["cv"]["asymmetric_loss"]
        < result["algorithms"]["deterministic"]["cv"]["asymmetric_loss"]
    ]
    result["ml_retained"] = False
    result["ml_decision"] = (
        "No deployment: small, produce-dominated sample does not establish "
        "calibration transfer to packaged foods/cuts. Numeric gate candidates: " + str(winners)
    )
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.write_text(
        json.dumps(evaluate(), ensure_ascii=False, indent=2) + "\n", encoding="utf8"
    )
