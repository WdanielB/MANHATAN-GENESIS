# Digital Twin — Fábrica de Suelas de Calzado

Plataforma desacoplada de **simulación y optimización** para una planta de suelas.
El "cerebro" (SimPy) corre simulaciones estocásticas, un módulo de **ML** optimiza
las decisiones logísticas/productivas, y un frontend **React Three Fiber** reproduce
visualmente los eventos de la planta.

```
Pedidos (Supabase) → Optimizador ML (CP-SAT+GA) → SimPy (Event Log) → R3F (3D)
```

## Arquitectura

| Capa | Stack | Carpeta |
|------|-------|---------|
| Simulación + API | Python · FastAPI · SimPy | `backend/` |
| ML / Optimización | OR-Tools (CP-SAT) · DEAP (GA) · XGBoost | `backend/app/ml/` |
| Base de datos | Supabase (PostgreSQL) | `database/schema.sql` |
| Visualización 3D | Next.js · React Three Fiber · Tailwind | `frontend/` |

### Flujo de datos
1. **Ingesta** — los pedidos se registran en `orders`.
2. **Optimización** — `POST /api/optimize/schedule`: CP-SAT genera un warm-start
   determinista; el GA lo refina evaluándolo contra réplicas SimPy estocásticas.
3. **Simulación** — `POST /api/simulate`: SimPy corre la secuencia óptima y emite
   eventos (`ARRIVE/START/FINISH/BLOCKED/DEFECT/REWORK`).
4. **Persistencia** — el Event Log se vuelca a `simulation_event_logs` (agrupado por
   `run_id` en `simulation_runs`).
5. **Predicción** — `POST /api/predict/delays`: XGBoost estima el riesgo de retraso
   por pedido → `orders.predicted_delay_risk`.
6. **Render** — el frontend lee los eventos por `run_id` y un reloj virtual interpola
   la posición X,Y,Z de cada lote entre estaciones.

## Puesta en marcha

### 1. Base de datos (Supabase)
Crea un proyecto en Supabase y ejecuta `database/schema.sql` en el **SQL Editor**
(crea tablas + índices + datos semilla).

### 2. Backend
```bash
cd backend
python -m venv .venv && .venv\Scripts\activate   # Windows
pip install -r requirements.txt
copy .env.example .env        # rellena SUPABASE_URL / SUPABASE_KEY
uvicorn app.main:app --reload # http://localhost:8000/docs
```

Verificación del motor SimPy sin DB:
```bash
python -m app.simulation.simulation_engine
```

### 3. Frontend
```bash
cd frontend
npm install
copy .env.local.example .env.local   # NEXT_PUBLIC_API_BASE=http://localhost:8000
npm run dev                          # http://localhost:3000
```

### Docker (todo junto)
```bash
docker compose up --build
```

## Endpoints principales
| Método | Ruta | Descripción |
|--------|------|-------------|
| POST | `/api/orders` | Crear pedido |
| POST | `/api/optimize/schedule` | Secuencia óptima (CP-SAT + GA) |
| POST | `/api/simulate` | Correr SimPy y persistir Event Log |
| GET  | `/api/simulations/{run_id}/events` | Eventos cronológicos (R3F) |
| POST | `/api/predict/delays` | Riesgo de retraso por pedido (XGBoost) |
| POST | `/api/optimize/inventory` | Safety stock dinámico |

## Componente de ML
- **Secuenciación (Job-Shop):** híbrido **CP-SAT + GA**. CP-SAT minimiza el makespan
  teórico (warm-start); el GA optimiza contra la variabilidad real usando SimPy como
  función de fitness (`SIM_REPLICATIONS` réplicas).
- **Predictor de demoras:** **XGBoost** entrenado sobre el histórico del Event Log.
- **Inventario:** safety stock dinámico con `σ_LT` estimada de las corridas SimPy.

Parámetros industriales centralizados en `backend/app/config.py`.
