"""Évaluation hors échantillon du modèle de prévision des ventes mensuelles.

Reproduction (depuis la racine du dépôt, aucune base de données requise) :
    python src/evaluate_forecast.py

Protocole (fixé AVANT tout calcul, aucun mélange aléatoire) :
  1. Découpage temporel fixe : entraînement sur tous les mois sauf les 12
     derniers, test sur ces 12 derniers mois (horizon 1 à 12 mois).
  2. Validation glissante (rolling origin) sur les 12 derniers mois : pour
     chaque mois t, on réentraîne sur tous les mois < t et on prévoit t
     (horizon 1 mois). 12 origines au total.

Modèles comparés :
  - ridge            : le modèle de production (forecast_model.build_features,
                       Ridge() par défaut, prévisions tronquées à 0).
  - seasonal_naive   : même mois de l'année précédente, y(t-12).
  - moving_average_3 : moyenne des 3 derniers mois connus.

Métriques : MAPE (%) et RMSE (même unité que les ventes, en dollars).
Résultats écrits dans reports/forecast_evaluation.json.
"""
import json
import os

import numpy as np
from sklearn.linear_model import Ridge

# Fonctions de production réutilisées telles quelles (pas de copie divergente)
from forecast_model import build_features, preprocess_data
from load_data import DATA_PATH, REPO_ROOT, read_transactions

# --- Paramètres du protocole, figés avant tout calcul ---
TEST_MONTHS = 12          # les 12 derniers mois servent de test
SEASON = 12               # période saisonnière (mensuelle -> 12)
MA_WINDOW = 3             # fenêtre de la moyenne mobile
OUTPUT_PATH = os.path.join(REPO_ROOT, "reports", "forecast_evaluation.json")


def mape(y_true, y_pred):
    """Erreur absolue moyenne en pourcentage (aucun mois à 0 dans les données)."""
    y_true, y_pred = np.asarray(y_true, float), np.asarray(y_pred, float)
    return float(np.mean(np.abs(y_true - y_pred) / np.abs(y_true)) * 100)


def rmse(y_true, y_pred):
    """Racine de l'erreur quadratique moyenne."""
    y_true, y_pred = np.asarray(y_true, float), np.asarray(y_pred, float)
    return float(np.sqrt(np.mean((y_true - y_pred) ** 2)))


def ridge_forecast(train, future):
    """Entraîne Ridge comme en production et prévoit les mois de `future`."""
    X_train = build_features(train, is_training=True)
    model = Ridge()  # mêmes hyperparamètres que forecast_model.py (alpha=1.0)
    model.fit(X_train, train["y"])
    # La tendance continue après le dernier index d'entraînement
    X_future = build_features(future, is_training=False, total_hist_len=len(train))
    return np.maximum(0, model.predict(X_future))  # même troncature qu'en production


def seasonal_naive_forecast(history, n_ahead):
    """y(t) = y(t-12). Valable tant que n_ahead <= SEASON."""
    assert n_ahead <= SEASON
    return history["y"].iloc[-SEASON:].to_numpy()[:n_ahead]


def moving_average_forecast(history, n_ahead):
    """Moyenne des MA_WINDOW derniers mois connus, répétée sur l'horizon."""
    return np.repeat(history["y"].iloc[-MA_WINDOW:].mean(), n_ahead)


def score(y_true, preds):
    """MAPE et RMSE pour chaque modèle."""
    return {name: {"mape_pct": round(mape(y_true, p), 2),
                   "rmse": round(rmse(y_true, p), 2)}
            for name, p in preds.items()}


def main():
    # 1. Mêmes données et même agrégation mensuelle que le pipeline
    ts = preprocess_data(read_transactions(DATA_PATH)[["order_date", "total_revenue"]])
    n = len(ts)
    print(f"Données : {n} mois, de {ts['ds'].min():%Y-%m} à {ts['ds'].max():%Y-%m}")

    # 2. Découpage temporel fixe : passé = entraînement, 12 derniers mois = test
    train, test = ts.iloc[: n - TEST_MONTHS], ts.iloc[n - TEST_MONTHS:]
    print(f"Train : {train['ds'].min():%Y-%m} -> {train['ds'].max():%Y-%m} ({len(train)} mois)")
    print(f"Test  : {test['ds'].min():%Y-%m} -> {test['ds'].max():%Y-%m} ({len(test)} mois)")

    fixed_preds = {
        "ridge": ridge_forecast(train, test),
        "seasonal_naive": seasonal_naive_forecast(train, TEST_MONTHS),
        "moving_average_3": moving_average_forecast(train, TEST_MONTHS),
    }
    fixed = score(test["y"], fixed_preds)

    # 3. Validation glissante : une origine par mois de test, horizon 1 mois
    rolling_preds = {k: [] for k in fixed_preds}
    for t in range(n - TEST_MONTHS, n):
        hist, target = ts.iloc[:t], ts.iloc[t:t + 1]   # uniquement le passé de t
        rolling_preds["ridge"].append(ridge_forecast(hist, target)[0])
        rolling_preds["seasonal_naive"].append(seasonal_naive_forecast(hist, 1)[0])
        rolling_preds["moving_average_3"].append(moving_average_forecast(hist, 1)[0])
    rolling = score(test["y"], rolling_preds)

    # 4. Verdict : Ridge contre la MEILLEURE baseline (sur la MAPE)
    def verdict(scores):
        best = min(("seasonal_naive", "moving_average_3"),
                   key=lambda k: scores[k]["mape_pct"])
        return {"best_baseline": best,
                "ridge_beats_best_baseline_mape": scores["ridge"]["mape_pct"] < scores[best]["mape_pct"],
                "ridge_beats_best_baseline_rmse": scores["ridge"]["rmse"] < scores[best]["rmse"]}

    results = {
        "data": {"source": "data/train.csv", "n_months": n,
                 "start": f"{ts['ds'].min():%Y-%m}", "end": f"{ts['ds'].max():%Y-%m}"},
        "protocol": {"test_months": TEST_MONTHS, "shuffle": False,
                     "train_period": [f"{train['ds'].min():%Y-%m}", f"{train['ds'].max():%Y-%m}"],
                     "test_period": [f"{test['ds'].min():%Y-%m}", f"{test['ds'].max():%Y-%m}"],
                     "ridge": "sklearn Ridge(alpha=1.0) on linear trend + 12 month indicators",
                     "rolling_origin": "12 origins, refit at each, 1-month-ahead"},
        "fixed_split_horizon_1_to_12": {"scores": fixed, **verdict(fixed)},
        "rolling_origin_1_step": {"scores": rolling, **verdict(rolling)},
        "monthly_detail_fixed_split": [
            {"month": f"{d:%Y-%m}", "actual": round(float(y), 2),
             **{k: round(float(v[i]), 2) for k, v in fixed_preds.items()}}
            for i, (d, y) in enumerate(zip(test["ds"], test["y"]))],
    }

    # 5. Affichage + sauvegarde JSON (commitée pour être citée par le README)
    for label, block in (("Découpage fixe (12 derniers mois)", results["fixed_split_horizon_1_to_12"]),
                         ("Validation glissante (1 mois)", results["rolling_origin_1_step"])):
        print(f"\n{label}")
        for name, s in block["scores"].items():
            print(f"  {name:<17} MAPE = {s['mape_pct']:6.2f} %   RMSE = {s['rmse']:>10,.2f}")
        print(f"  -> meilleure baseline : {block['best_baseline']} | "
              f"Ridge la bat (MAPE) : {block['ridge_beats_best_baseline_mape']}")

    os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)
    with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    print(f"\nRésultats écrits dans {os.path.relpath(OUTPUT_PATH, REPO_ROOT)}")


if __name__ == "__main__":
    main()
