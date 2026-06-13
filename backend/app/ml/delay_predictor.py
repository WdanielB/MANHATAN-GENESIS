"""
delay_predictor.py — Predictor de demoras (XGBoost).

Aprende de las corridas históricas de SimPy (`simulation_event_logs`) para
predecir, ANTES de que un pedido entre a la línea, la probabilidad de que
incumpla su fecha de entrega.

Pipeline:
  build_training_frame()  -> features + label por entity_id desde el Event Log
  train()                 -> XGBClassifier (riesgo) [+ persistencia opcional]
  predict()               -> riesgo [0..1] por pedido

El modelo se entrena offline y la inferencia alimenta `orders.predicted_delay_risk`.
Si xgboost no está instalado, degrada a una heurística basada en holgura (slack).
"""
from __future__ import annotations

import os
from typing import Any, Optional

import numpy as np
import pandas as pd

from ..config import STATIONS

_MODEL_PATH = os.path.join(os.path.dirname(__file__), "_delay_model.json")
_FEATURES = ["quantity", "priority", "slack_sec", "n_stations", "inv_ratio"]


# --------------------------------------------------------------------------- #
#  Construcción del dataset desde el Event Log
# --------------------------------------------------------------------------- #
def build_training_frame(
    events: list[dict[str, Any]],
    orders: list[dict[str, Any]],
) -> pd.DataFrame:
    """Agrega el Event Log por entity_id y arma features + label.

    Label: 1 si el lead time real (último FINISH) supera la due_date del pedido.
    """
    ev = pd.DataFrame(events)
    ords = {o["order_number"]: o for o in orders}
    rows = []
    if ev.empty:
        return pd.DataFrame(columns=_FEATURES + ["label"])

    for entity, grp in ev.groupby("entity_id"):
        order = ords.get(entity)
        if not order:
            continue
        lead_time = grp["sim_timestamp"].max()
        due = order.get("due_date_sec", lead_time)
        rows.append(
            {
                "quantity": order["quantity"],
                "priority": order.get("priority", 3),
                "slack_sec": due - grp["sim_timestamp"].min(),
                "n_stations": grp["process_name"].nunique(),
                "inv_ratio": order.get("inv_ratio", 1.0),
                "label": int(lead_time > due),
            }
        )
    return pd.DataFrame(rows)


# --------------------------------------------------------------------------- #
#  Entrenamiento
# --------------------------------------------------------------------------- #
def train(df: pd.DataFrame, save: bool = True) -> Optional[Any]:
    """Entrena un XGBClassifier sobre el frame de features. Devuelve el modelo."""
    if df.empty or df["label"].nunique() < 2:
        return None  # sin señal suficiente para entrenar
    try:
        from xgboost import XGBClassifier
    except ImportError:
        return None

    X, y = df[_FEATURES], df["label"]
    model = XGBClassifier(
        n_estimators=120, max_depth=4, learning_rate=0.1,
        subsample=0.9, eval_metric="logloss",
    )
    model.fit(X, y)
    if save:
        model.save_model(_MODEL_PATH)
    return model


# --------------------------------------------------------------------------- #
#  Inferencia
# --------------------------------------------------------------------------- #
def predict(orders: list[dict[str, Any]]) -> dict[str, float]:
    """Devuelve order_number -> riesgo de retraso [0..1]."""
    feats = pd.DataFrame(
        [
            {
                "quantity": o["quantity"],
                "priority": o.get("priority", 3),
                "slack_sec": o.get("due_date_sec", 0) - o.get("release_sec", 0),
                "n_stations": len(STATIONS),
                "inv_ratio": o.get("inv_ratio", 1.0),
            }
            for o in orders
        ]
    )

    model = _load_model()
    if model is not None:
        proba = model.predict_proba(feats[_FEATURES])[:, 1]
    else:
        # Heurística de respaldo: menor holgura -> mayor riesgo (sigmoide)
        slack = feats["slack_sec"].to_numpy(dtype=float)
        proba = 1.0 / (1.0 + np.exp(slack / 1800.0))

    return {o["order_number"]: float(round(p, 4)) for o, p in zip(orders, proba)}


def _load_model() -> Optional[Any]:
    if not os.path.exists(_MODEL_PATH):
        return None
    try:
        from xgboost import XGBClassifier
        m = XGBClassifier()
        m.load_model(_MODEL_PATH)
        return m
    except Exception:
        return None
