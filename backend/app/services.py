"""
services.py — Puente entre la base de datos (Supabase) y el motor de simulación.

Convierte filas de `orders` (con due_date absoluta y producto referenciado) al
formato de dicts que consume `FactorySimulation`:
    {order_number, quantity, due_date_sec, material, priority}
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional

from .db import get_supabase


def load_orders(order_numbers: Optional[list[str]] = None) -> list[dict[str, Any]]:
    """Carga pedidos desde Supabase y los normaliza para el motor SimPy.

    `due_date_sec` se calcula como segundos desde AHORA hasta la fecha de
    entrega (>=0), que es el horizonte que el reloj virtual de SimPy debe batir.
    """
    client = get_supabase()
    query = client.table("orders").select(
        "order_number, quantity, due_date, priority, status,"
        " products(material, recipe)"
    )
    if order_numbers:
        query = query.in_("order_number", order_numbers)
    rows = query.execute().data or []

    now = datetime.now(timezone.utc)
    orders: list[dict[str, Any]] = []
    for r in rows:
        due = _parse_ts(r["due_date"])
        product = r.get("products") or {}
        orders.append(
            {
                "order_number": r["order_number"],
                "quantity": r["quantity"],
                "priority": r.get("priority", 3),
                "due_date_sec": max(0.0, (due - now).total_seconds()) if due else 0.0,
                "material": product.get("material", "rubber"),
                "recipe": product.get("recipe") or {},
            }
        )
    return orders


def load_inventory_levels() -> dict[str, float]:
    """Niveles actuales de materia prima (kg) por material."""
    client = get_supabase()
    rows = client.table("inventory").select("material, quantity_kg").execute().data or []
    return {r["material"]: float(r["quantity_kg"]) for r in rows}


def _parse_ts(value: Any) -> Optional[datetime]:
    if isinstance(value, datetime):
        return value
    if isinstance(value, str):
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            return None
    return None
