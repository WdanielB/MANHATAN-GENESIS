"""
products.py — Catálogo de productos y fórmula (BOM).

GET   /api/products              -> lista productos con su receta
PATCH /api/products/{id}/recipe  -> actualiza la fórmula (material -> kg/unidad)
"""
from __future__ import annotations

from fastapi import APIRouter, HTTPException

from ..db import get_supabase
from ..schemas import Product, ProductRecipeIn

router = APIRouter(prefix="/api", tags=["products"])


@router.get("/products", response_model=list[Product])
def list_products() -> list[Product]:
    client = get_supabase()
    rows = client.table("products").select("*").order("sku").execute().data or []
    return [Product(**r) for r in rows]


@router.patch("/products/{product_id}/recipe", response_model=Product)
def update_recipe(product_id: str, body: ProductRecipeIn) -> Product:
    client = get_supabase()
    res = (
        client.table("products")
        .update({"recipe": body.recipe})
        .eq("id", product_id)
        .execute()
    )
    if not res.data:
        raise HTTPException(404, "Producto no encontrado.")
    return Product(**res.data[0])
