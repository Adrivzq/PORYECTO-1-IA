from __future__ import annotations

import argparse
import json
import multiprocessing as mp
import os
import pickle
import sys
import time
from datetime import datetime
from pathlib import Path

for _var in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_var, "2")  # keep every worker light on RAM

import numpy as np  # noqa: E402
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.config import MODELS_DIR, TRAINING_REPORT_PATH  # noqa: E402
from src.evaluation import summarize, validate_routes  # noqa: E402
from src.ml.data import make_example, sample_instance  # noqa: E402
from src.ml.training import export_numpy, pad_groups, ranking_metrics, train_policy  # noqa: E402
from src.solvers.builder import FEATURE_NAMES  # noqa: E402
from src.solvers.neural import NumpyMLP, nearest_scorer, objective, solve_with_policy  # noqa: E402
from src.solvers.ortools_solver import solve_ortools  # noqa: E402

HIDDEN_CONFIGS = [(64, 64), (128, 64, 32), (128, 128, 64)]
EVAL_SIZE = (60, 120)
CACHE_PATH = MODELS_DIR / "labelled_scenarios.pkl"
PARTIAL_PATH = MODELS_DIR / "labelled_partial.pkl"
CHECKPOINT_PATH = MODELS_DIR / "mlp_checkpoints.pkl"
V1_WEIGHTS = MODELS_DIR / "neural_policy_v1.npz"


def reference_solution(seed: int) -> dict:
    inst = sample_instance(seed, EVAL_SIZE)
    started = time.perf_counter()
    routes = solve_ortools(inst, 10.0)
    return {"seed": seed, "routes": routes, "seconds": time.perf_counter() - started}


def split_by_example(examples: list, rng: np.random.Generator) -> tuple:
    order = rng.permutation(len(examples))
    cut_a, cut_b = int(0.70 * len(order)), int(0.85 * len(order))
    pick = lambda ids: [examples[i] for i in ids]  # noqa: E731
    return pick(order[:cut_a]), pick(order[cut_a:cut_b]), pick(order[cut_b:])


def flatten(examples: list) -> tuple:
    groups, labels = [], []
    for example in examples:
        for feats, label in example["decisions"]:
            groups.append(feats)
            labels.append(label)
    return groups, labels


def pointwise(groups: list, labels: list) -> tuple:
    x = np.vstack(groups)
    y = np.concatenate([(np.arange(len(g)) == lab).astype(int) for g, lab in zip(groups, labels)])
    return x, y


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--instances", type=int, default=1800)
    parser.add_argument("--eval-instances", type=int, default=40)
    parser.add_argument("--reuse-labels", action="store_true", help="skip the OR-Tools labelling and reuse the cached scenarios")
    parser.add_argument("--jobs", type=int, default=6, help="parallel OR-Tools workers (each needs ~1 GB of RAM)")
    parser.add_argument("--seed", type=int, default=1000)
    args = parser.parse_args()
    MODELS_DIR.mkdir(exist_ok=True)
    rng = np.random.default_rng(args.seed)

    if args.reuse_labels and CACHE_PATH.exists():
        print("[1/5] Reusing cached OR-Tools scenarios")
        examples, eval_refs, label_seconds = pickle.loads(CACHE_PATH.read_bytes())
    else:
        print(f"[1/5] Solving {args.instances} training scenarios with OR-Tools")
        started = time.perf_counter()
        examples, done, eval_refs = [], 0, None
        if PARTIAL_PATH.exists():
            examples, done = pickle.loads(PARTIAL_PATH.read_bytes())
            print(f"resuming after {done} scenarios")
        with mp.get_context("spawn").Pool(args.jobs) as pool:
            # Work in chunks and checkpoint after each one so that a crash does not lose the labelling
            for start in range(done, args.instances, 150):
                seeds = range(args.seed + start, args.seed + min(start + 150, args.instances))
                examples += [e for e in pool.imap_unordered(make_example, seeds) if e["decisions"]]
                PARTIAL_PATH.write_bytes(pickle.dumps((examples, min(start + 150, args.instances))))
                print(f"labelled {min(start + 150, args.instances)}/{args.instances}", flush=True)
            eval_refs = pool.map(reference_solution, range(9000, 9000 + args.eval_instances))
        label_seconds = time.perf_counter() - started
        CACHE_PATH.write_bytes(pickle.dumps((examples, eval_refs, label_seconds)))
    train_ex, val_ex, test_ex = split_by_example(examples, rng)
    (g_tr, l_tr), (g_va, l_va), (g_te, l_te) = flatten(train_ex), flatten(val_ex), flatten(test_ex)
    multi = lambda g, l: [(a, b) for a, b in zip(g, l) if len(a) > 1]  # noqa: E731
    g_tr, l_tr = map(list, zip(*multi(g_tr, l_tr)))
    g_va, l_va = map(list, zip(*multi(g_va, l_va)))
    stop_share = float(np.mean([lab == len(g) - 1 for g, lab in zip(g_tr, l_tr)]))
    dataset = {
        "scenarios": len(examples), "train_scenarios": len(train_ex), "val_scenarios": len(val_ex),
        "test_scenarios": len(test_ex), "train_decisions": len(g_tr), "val_decisions": len(g_va),
        "test_decisions": len(g_te), "mean_candidates": float(np.mean([len(g) for g in g_tr])),
        "stop_decision_share": stop_share, "labelling_seconds": label_seconds,
    }
    print(dataset)

    print("[2/5] Training neural networks")
    train_t, val_t = pad_groups(g_tr, l_tr), pad_groups(g_va, l_va)
    mlp_results = pickle.loads(CHECKPOINT_PATH.read_bytes()) if CHECKPOINT_PATH.exists() else []
    for hidden in HIDDEN_CONFIGS:
        if any(r["hidden"] == list(hidden) for r in mlp_results):
            print(hidden, "already trained (checkpoint)")
            continue
        result = train_policy(train_t, val_t, hidden=hidden)
        model = result["model"]
        policy = export_numpy(model)
        metrics = ranking_metrics(policy, g_te, l_te)
        mlp_results.append({"hidden": list(hidden), "policy": policy, "metrics": metrics, **{
            k: result[k] for k in ("history", "best_val_loss", "epochs_run", "seconds", "parameters")}})
        CHECKPOINT_PATH.write_bytes(pickle.dumps(mlp_results))  # a crash does not lose finished networks
        print(hidden, result["parameters"], "params", metrics, flush=True)
    best = min(mlp_results, key=lambda r: r["best_val_loss"])
    best["policy"].save()

    print("[3/5] Training classical baselines")
    x_tr, y_tr = pointwise(g_tr, l_tr)
    started = time.perf_counter()
    logistic = LogisticRegression(max_iter=2000, class_weight="balanced").fit(x_tr, y_tr)
    logistic_seconds = time.perf_counter() - started
    started = time.perf_counter()
    forest = RandomForestClassifier(n_estimators=150, max_depth=14, min_samples_leaf=5, n_jobs=-1,
                                    random_state=0).fit(x_tr, y_tr)
    forest_seconds = time.perf_counter() - started
    scorers = {
        "nearest": nearest_scorer,
        "logistic_regression": logistic.decision_function,
        "random_forest": lambda f: forest.predict_proba(f)[:, 1],
        "mlp": best["policy"],
    }
    if V1_WEIGHTS.exists():
        scorers["mlp_v1"] = NumpyMLP.load(V1_WEIGHTS)
    ranking = {name: ranking_metrics(fn, g_te, l_te) for name, fn in scorers.items()}
    ranking["logistic_regression"]["train_seconds"] = logistic_seconds
    ranking["random_forest"]["train_seconds"] = forest_seconds
    print(ranking)

    print("[4/5] Evaluating route quality on unseen scenarios")
    rows = []
    for ref in eval_refs:
        inst = sample_instance(ref["seed"], EVAL_SIZE)
        base = objective(inst, ref["routes"])
        row = {"seed": ref["seed"], "orders": inst.n, "ortools": {"objective": base, "seconds": ref["seconds"],
               **{k: v for k, v in summarize(inst, ref["routes"]).items() if k in ("trips", "km", "fleet")}}}
        runs = {
            "nearest": lambda: solve_with_policy(inst, scorers["nearest"]),
            "logistic_regression": lambda: solve_with_policy(inst, scorers["logistic_regression"]),
            "random_forest": lambda: solve_with_policy(inst, scorers["random_forest"]),
            "mlp": lambda: solve_with_policy(inst, scorers["mlp"]),
            "mlp_x16": lambda: solve_with_policy(inst, scorers["mlp"], samples=16),
        }
        if "mlp_v1" in scorers:
            runs["mlp_v1"] = lambda: solve_with_policy(inst, scorers["mlp_v1"])
            runs["mlp_v1_x16"] = lambda: solve_with_policy(inst, scorers["mlp_v1"], samples=16)
        for name, run in runs.items():
            started = time.perf_counter()
            routes = run()
            seconds = time.perf_counter() - started
            stats = summarize(inst, routes)
            row[name] = {"objective": objective(inst, routes), "gap_pct": 100 * (objective(inst, routes) / base - 1),
                         "seconds": seconds, "valid": not validate_routes(inst, routes),
                         "trips": stats["trips"], "km": stats["km"], "fleet": stats["fleet"]}
        rows.append(row)
    summary = {}
    for name in [k for k in rows[0] if k not in ("seed", "orders", "ortools")]:
        gaps = [r[name]["gap_pct"] for r in rows]
        summary[name] = {"gap_mean": float(np.mean(gaps)), "gap_std": float(np.std(gaps)),
                         "seconds_mean": float(np.mean([r[name]["seconds"] for r in rows])),
                         "trips_mean": float(np.mean([r[name]["trips"] for r in rows])),
                         "valid_share": float(np.mean([r[name]["valid"] for r in rows]))}
    summary["ortools"] = {"gap_mean": 0.0, "gap_std": 0.0,
                          "seconds_mean": float(np.mean([r["ortools"]["seconds"] for r in rows])),
                          "trips_mean": float(np.mean([r["ortools"]["trips"] for r in rows])), "valid_share": 1.0}
    print(json.dumps(summary, indent=1))

    print("[5/5] Writing report")
    report = {
        "created": datetime.now().isoformat(timespec="seconds"), "features": FEATURE_NAMES, "dataset": dataset,
        "mlp_configs": [{k: v for k, v in r.items() if k != "policy"} for r in mlp_results],
        "selected_hidden": best["hidden"], "ranking": ranking,
        "downstream": {"instances": rows, "summary": summary},
    }
    TRAINING_REPORT_PATH.write_text(json.dumps(report, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
