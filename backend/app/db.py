"""
db.py — Cliente Supabase singleton.

Lazy init: no se conecta hasta el primer uso, de modo que el motor SimPy y el
optimizador puedan ejecutarse en modo "sin DB" (JSON puro) sin credenciales,
algo crítico para correr el GA con cientos de evaluaciones de fitness.
"""
from __future__ import annotations

from functools import lru_cache
from supabase import create_client, Client

from .config import settings


@lru_cache(maxsize=1)
def get_supabase() -> Client:
    """Devuelve un cliente Supabase reutilizable.

    Lanza un error claro si faltan credenciales — solo se invoca cuando se
    requiere persistencia real.
    """
    if not settings.SUPABASE_URL or not settings.SUPABASE_KEY:
        raise RuntimeError(
            "Faltan SUPABASE_URL / SUPABASE_KEY en el entorno (.env). "
            "Son necesarias para persistir corridas; el motor puede correr "
            "en modo JSON sin ellas."
        )
    return create_client(settings.SUPABASE_URL, settings.SUPABASE_KEY)
