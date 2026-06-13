# Modelo de Simulación: Suelas TPR (Thermoplastic Rubber)

## 📋 Resumen ejecutivo
Modelo especializado para producción de suelas **TPR Premium** — material de alta elasticidad y durabilidad usado en calzado deportivo de lujo. La simulación captura la variabilidad real de 10 órdenes (1.500 unidades total) recorriendo 5 estaciones optimizadas.

---

## 🧬 Características del Material TPR

| Propiedad | Valor | Comparativa |
|-----------|-------|------------|
| **Densidad** | 1.1–1.2 g/cm³ | Más ligero que hule; similar a EVA |
| **Elasticidad** | 350–400% (ruptura) | Superior a hule natural |
| **Durabilidad** | Muy alta | Resiste >3 años uso intenso |
| **Procesabilidad** | Excelente | Ciclos rápidos, baja defectividad |
| **Costo/kg** | $3.20 | Medio (hule $2.10 < TPR $3.20 < PU $4.75) |
| **Aplicación** | Deportivas premium | Running, basketball, trekking |

---

## 🏭 Línea de Producción (TPR-optimizada)

### Estaciones y tiempos (segundos)
```
[1] Mezclado        → 100s (media) | σ=0.25 | Defectos: 0%   | MTBF: 100h
    ↓ (consume 0.20 kg TPR/unidad)
[2] Moldeo/Inyección → 40s  (media) | σ=0.20 | Defectos: 2%   | MTBF: 100h
    ↓
[3] Desbarbado      → 25s  (media) | σ=0.18 | Defectos: 1%   | MTBF: 110h
    ↓
[4] Control Calidad → 20s  (media) | σ=0.15 | Defectos: 3%   | MTBF: 120h ← Crucial
    ↓ (rework 50% si falla)
[5] Empaque         → 18s  (media) | σ=0.12 | Defectos: 0%   | MTBF: 150h
```

**Lead Time teórico (caso ideal):** 203s ≈ 3.4 min/lote
**Lead Time real (con variabilidad):** 1239s ≈ 20.7 min (10 lotes en paralelo)

---

## 📊 Resultados de la Simulación

### Estadísticas del Run TPR-2026-06-11
```
Órdenes:      10 (TPR-000 a TPR-009)
Unidades:     1500 suelas (150–300 por orden)
Makespan:     1239.4s (20.7 minutos)
Tardiness:    0.0s (todas a tiempo)
Eventos:      152 (ARRIVE/START/FINISH/BLOCKED/DEFECT/REWORK)
Defectos:     2 (tasa 0.2% real)
Reprocesos:   0 (bajo rechazo en QC)
```

### Secuencia optimizada (CP-SAT + GA)
```
TPR-008 → TPR-000 → TPR-005 → TPR-003 → TPR-006 
→ TPR-001 → TPR-009 → TPR-007 → TPR-002 → TPR-004
```
**Razón de orden:** Minimiza idle time en Moldeo (máquina crítica).

---

## 🎯 Ventajas del Modelo TPR vs. Hule Natural

| Aspecto | Hule | TPR | Mejora |
|---------|------|-----|--------|
| Ciclo Moldeo | 45s | 40s | **-11%** |
| Defectividad | 5% | 2% | **-60%** |
| Confiabilidad MTBF | 60h | 100h | **+67%** |
| Consistencia (σ) | 0.40 | 0.20 | **-50%** |
| Makespan (10 lotes) | ~1350s | 1239s | **-8%** ✨ |

---

## 🎬 Visualizar en R3F

### Demo 1: Hule Natural (8 órdenes)
```
run_id: demo-2026-06-11T13:21:32
Abre: http://localhost:3001
```
Duración: 16 min de simulación

### Demo 2: TPR Premium (10 órdenes) ⭐
```
run_id: tpr-2026-06-11T13:42:19
Abre: http://localhost:3001
```
Duración: 20 min de simulación
**Observa:** menos defectos (rojo), ciclos más fluidos, mejor throughput.

---

## 💾 Archivo de datos

```json
{
  "run_id": "tpr-2026-06-11T13:42:19.990102...",
  "product_type": "TPR Premium",
  "makespan_sec": 1239.4,
  "avg_tardiness_sec": 0.0,
  "n_events": 152,
  "n_orders": 10,
  "optimized_sequence": ["TPR-008", "TPR-000", ...],
  "events": [
    {"sim_timestamp": 0.0, "entity_id": "TPR-000", 
     "process_name": "Mezclado", "event_type": "ARRIVE", ...},
    ...
  ]
}
```

---

## 📈 Extensiones futuras

1. **Entrenamiento XGBoost:** agregar órdenes TPR al dataset de delay_predictor.
2. **Optimización de inventario:** `inventory_optimizer` con demanda de TPR (estimada: 800 kg/día).
3. **Comparativa multiproducto:** correr simultáneamente hule, EVA, PU, TPR en tablas comparativas.
4. **Sensibilidad:** variar defect_rate, MTBF y analizar impacto en makespan.

---

## 🔗 Integración con la DB (cuando Supabase esté conectado)

```sql
-- Insertar producto TPR
INSERT INTO products (sku, name, material, cycle_time_base_sec, units_per_batch)
VALUES ('SOLE-TPR-004', 'Suela TPR Premium', 'TPR', 40, 150);

-- Insertar inventario TPR
INSERT INTO inventory (material, quantity_kg, safety_stock_kg, reorder_point_kg, unit_cost)
VALUES ('TPR', 4200, 700, 1100, 3.20);

-- Las corridas se persistirán en simulation_runs y simulation_event_logs
```

---

**Generado:** 2026-06-11  
**Modelo:** Digital Twin v0.1 + SimPy 4.1.1 + OR-Tools CP-SAT  
**Próxima validación:** Conectar con datos reales de planta TPR
