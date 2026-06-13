"""
main.py — Aplicación FastAPI del Digital Twin.

Punto de entrada de la API que orquesta simulación, optimización/ML y CRUD.
    uvicorn app.main:app --reload
"""
from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .routers import optimize, orders, products, scenarios, simulation

app = FastAPI(
    title="Digital Twin — Fábrica de Suelas",
    version="0.1.0",
    description="Simulación SimPy + optimización ML + Event Log para R3F.",
)

# CORS para el frontend Next.js
app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"http://localhost:\d+",
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(orders.router)
app.include_router(simulation.router)
app.include_router(optimize.router)
app.include_router(scenarios.router)
app.include_router(products.router)


@app.get("/health", tags=["meta"])
def health() -> dict:
    return {"status": "ok", "service": "digital-twin-soles"}
