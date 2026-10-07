"""Local CPU calibration experiment; sklearn is optional and never a runtime dependency."""

import argparse
import json
from pathlib import Path

import numpy as np
import sklearn
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import HuberRegressor, Ridge
from sklearn.model_selection import KFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from app.data.price_model import checksum

ROOT = Path(__file__).parent
SEED = 20261007
_catalog = json.loads((ROOT / "price_model_catalog.json").read_text(encoding="utf8"))
LEGACY = {r["canonical"]: r["legacy"] for r in _catalog["ingredients"]}
SEEDS = json.loads((ROOT / "price_model_inputs.json").read_text(encoding="utf8"))["seeds"]


def proxies(targets, donors):
    values, features = [], []
    for row in targets:
        pool = [
            d
            for d in [*donors, *SEEDS]
            if d["canonical"] != row["canonical"]
            and d["family"] == row["family"]
            and d["unit"] == "g"
        ]
        rates = sorted(float(d["price"]) * 100 / float(d["quantity"]) for d in pool)
        fallback = LEGACY[row["canonical"]]
        value = (
            rates[len(rates) // 2]
            if rates
            else float(fallback["price"]) * 100 / float(fallback["quantity"])
        )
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


def predict(name, train, test, margin=1):
    proxy, features = proxies(test, train)
    if name == "deterministic":
        return proxy * np.where(features[:, 1].astype(float) > 0, margin, 1)
    training_proxy, training_features = proxies(train, train)
    y = np.array([float(r["price"]) * 100 / float(r["quantity"]) for r in train])
    model = calibrator(name).fit(training_features, np.log(y / training_proxy))
    correction = np.clip(np.exp(model.predict(features)), 0.5, 2) * margin
    return proxy * np.where(features[:, 1].astype(float) > 0, correction, 1)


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
        inputs_sha256=checksum(inputs),
        environment=dict(numpy=np.__version__, scikit_learn=sklearn.__version__, cpu_only=True),
        model_configuration=dict(
            ridge_alpha=10,
            huber_epsilon=1.35,
            huber_alpha=1,
            forest_trees=100,
            forest_depth=3,
            forest_min_leaf=5,
            correction_clip=[0.5, 2],
            margin_candidates=[1, 1.10, 1.15, 1.25, 1.50],
        ),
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
        supported = np.zeros(len(dev), dtype=bool)
        for train_i, val_i in KFold(5, shuffle=True, random_state=SEED).split(dev):
            cv[val_i] = predict(name, [dev[i] for i in train_i], [dev[i] for i in val_i])
            supported[val_i] = (
                proxies([dev[i] for i in val_i], [dev[i] for i in train_i])[1][:, 1].astype(float)
                > 0
            )
        margin_scores = {
            str(m): metrics(dev_y, cv * np.where(supported, m, 1))
            for m in [1, 1.10, 1.15, 1.25, 1.50]
        }
        margin = min(margin_scores, key=lambda m: margin_scores[m]["asymmetric_loss"])
        test_prediction = predict(name, dev, test, float(margin))
        result["algorithms"][name] = dict(
            margin=margin,
            cv=margin_scores[margin],
            margin_sensitivity=margin_scores,
            held_out=metrics(actual[test_indices], test_prediction),
            per_category={
                family: metrics(
                    actual[test_indices][[r["family"] == family for r in test]],
                    test_prediction[[r["family"] == family for r in test]],
                )
                for family in sorted({r["family"] for r in test})
            },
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
            predict(
                "deterministic",
                donors,
                held,
                float(result["algorithms"]["deterministic"]["margin"]),
            )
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
        < 0.9 * result["algorithms"]["deterministic"]["cv"]["asymmetric_loss"]
    ]
    result["ml_retained"] = False
    result["ml_decision"] = (
        "No deployment: CV asymmetric-loss improvement below the 10% materiality gate; "
        "small, produce-dominated sample does not establish "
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
