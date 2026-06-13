"""
event_logger.py — Registrador de eventos del Digital Twin.

Bufferiza eventos en memoria durante la corrida SimPy y los vuelca a
`simulation_event_logs` mediante el cliente Supabase. En modo `persist=False`
solo acumula (lo usa el GA para evaluar fitness sin coste de I/O).
"""
from __future__ import annotations

from typing import Any, Optional


# Tamaño de lote para el bulk insert (Supabase/PostgREST maneja bien ~500-1000)
_BATCH_SIZE = 500


class EventLogger:
    def __init__(self, run_id: Optional[str] = None, persist: bool = True):
        self.run_id = run_id
        self.persist = persist
        self.buffer: list[dict[str, Any]] = []

    def log(
        self,
        sim_timestamp: float,
        entity_id: str,
        process_name: str,
        event_type: str,
        resource_id: Optional[str] = None,
        payload: Optional[dict[str, Any]] = None,
    ) -> None:
        """Registra un evento atómico (ARRIVE/START/FINISH/BLOCKED/DEFECT/REWORK)."""
        self.buffer.append(
            {
                "run_id": self.run_id,
                "sim_timestamp": round(float(sim_timestamp), 3),
                "entity_id": entity_id,
                "process_name": process_name,
                "event_type": event_type,
                "resource_id": resource_id,
                "payload": payload,
            }
        )

    def to_json(self) -> list[dict[str, Any]]:
        """Devuelve los eventos sin los campos internos de DB (para R3F / GA)."""
        return [
            {k: v for k, v in e.items() if k != "run_id"}
            for e in self.buffer
        ]

    def flush(self) -> int:
        """Persiste el buffer en Supabase por lotes. No-op si persist=False."""
        if not self.persist:
            return 0
        if not self.buffer:
            return 0

        from ..db import get_supabase  # import perezoso: evita exigir credenciales en modo JSON

        client = get_supabase()
        inserted = 0
        for i in range(0, len(self.buffer), _BATCH_SIZE):
            chunk = self.buffer[i : i + _BATCH_SIZE]
            client.table("simulation_event_logs").insert(chunk).execute()
            inserted += len(chunk)
        return inserted
