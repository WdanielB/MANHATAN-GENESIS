"""
orders.py — CRUD básico de pedidos.

GET  /api/orders        -> lista pedidos
POST /api/orders        -> crea pedido
"""
from __future__ import annotations

from fastapi import APIRouter, HTTPException

from ..db import get_supabase
from ..schemas import Order, OrderIn

router = APIRouter(prefix="/api", tags=["orders"])


@router.get("/orders", response_model=list[Order])
def list_orders() -> list[Order]:
    client = get_supabase()
    rows = client.table("orders").select("*").order("created_at").execute().data or []
    return [Order(**r) for r in rows]


@router.post("/orders", response_model=Order, status_code=201)
def create_order(order: OrderIn) -> Order:
    client = get_supabase()
    payload = order.model_dump(mode="json")
    res = client.table("orders").insert(payload).execute()
    if not res.data:
        raise HTTPException(400, "No se pudo crear el pedido.")
    return Order(**res.data[0])
