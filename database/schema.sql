-- ============================================================================
--  Digital Twin — Fábrica de Suelas de Calzado
--  Esquema PostgreSQL para Supabase
--  Ejecutar en: Supabase Dashboard -> SQL Editor
-- ============================================================================

-- Extensiones -----------------------------------------------------------------
create extension if not exists "uuid-ossp";

-- Limpieza idempotente (orden inverso por dependencias) -----------------------
drop table if exists simulation_event_logs cascade;
drop table if exists simulation_runs       cascade;
drop table if exists machine_states         cascade;
drop table if exists inventory              cascade;
drop table if exists orders                 cascade;
drop table if exists products               cascade;

-- ----------------------------------------------------------------------------
--  products : catálogo de modelos de suela
-- ----------------------------------------------------------------------------
create table products (
    id                  uuid primary key default uuid_generate_v4(),
    sku                 text unique not null,
    name                text not null,
    material            text not null,                  -- 'rubber' | 'EVA' | 'polyurethane'
    cycle_time_base_sec numeric not null,               -- tiempo de ciclo teórico de moldeo
    units_per_batch     int  not null default 100,
    created_at          timestamptz default now()
);

-- ----------------------------------------------------------------------------
--  inventory : materia prima (compuestos)
-- ----------------------------------------------------------------------------
create table inventory (
    id                uuid primary key default uuid_generate_v4(),
    material          text unique not null,             -- 'rubber' | 'EVA' | 'polyurethane'
    quantity_kg       numeric not null default 0,
    safety_stock_kg   numeric not null default 0,       -- calculado por ML (inventory_optimizer)
    reorder_point_kg  numeric not null default 0,
    unit_cost         numeric not null default 0,
    updated_at        timestamptz default now()
);

-- ----------------------------------------------------------------------------
--  orders : pedidos entrantes
-- ----------------------------------------------------------------------------
create table orders (
    id                    uuid primary key default uuid_generate_v4(),
    order_number          text unique not null,
    product_id            uuid references products(id),
    quantity              int  not null,
    due_date              timestamptz not null,
    priority              int  not null default 3,      -- 1=alta .. 5=baja
    status                text not null default 'pending',  -- pending|scheduled|in_progress|done|delayed
    predicted_delay_risk  numeric,                       -- salida XGBoost [0..1]
    created_at            timestamptz default now()
);

-- ----------------------------------------------------------------------------
--  machine_states : estaciones / máquinas de la planta
-- ----------------------------------------------------------------------------
create table machine_states (
    id            uuid primary key default uuid_generate_v4(),
    machine_code  text unique not null,                 -- 'MIX-01','INJ-01','DEB-01','QC-01','PACK-01'
    process_name  text not null,
    status        text not null default 'idle',         -- idle|running|down|setup
    pos_x         numeric not null,                     -- coordenadas fijas para R3F
    pos_y         numeric not null,
    pos_z         numeric not null,
    mtbf_hours    numeric,                              -- mean time between failures
    mttr_minutes  numeric,                              -- mean time to repair
    updated_at    timestamptz default now()
);

-- ----------------------------------------------------------------------------
--  simulation_runs : metadatos de cada corrida (agrupa event logs)
-- ----------------------------------------------------------------------------
create table simulation_runs (
    id                 uuid primary key default uuid_generate_v4(),
    label              text,
    scenario           jsonb,                           -- secuencia optimizada + parámetros usados
    makespan_sec       numeric,
    avg_tardiness_sec  numeric,
    status             text not null default 'running', -- running|completed|failed
    created_at         timestamptz default now()
);

-- ----------------------------------------------------------------------------
--  simulation_event_logs : NÚCLEO del Digital Twin
-- ----------------------------------------------------------------------------
create table simulation_event_logs (
    id             bigserial primary key,
    run_id         uuid references simulation_runs(id) on delete cascade,
    sim_timestamp  numeric not null,                    -- segundos de reloj virtual SimPy
    wall_timestamp timestamptz default now(),
    entity_id      text not null,                       -- lote/orden ('BATCH-123')
    process_name   text not null,                       -- estación
    event_type     text not null,                       -- ARRIVE|START|FINISH|BLOCKED|DEFECT|REWORK
    resource_id    text,                                -- machine_code que atiende
    payload        jsonb                                -- defect_rate, queue_len, operator_id...
);

-- Índices ---------------------------------------------------------------------
create index idx_event_run_time on simulation_event_logs (run_id, sim_timestamp);
create index idx_event_entity   on simulation_event_logs (entity_id);
create index idx_orders_status  on orders (status);

-- ============================================================================
--  SEED DATA (datos semilla mínimos para arrancar el Digital Twin)
-- ============================================================================

-- Materia prima
insert into inventory (material, quantity_kg, safety_stock_kg, reorder_point_kg, unit_cost) values
    ('rubber',       5000, 800, 1200, 2.10),
    ('EVA',          3500, 600,  900, 3.40),
    ('polyurethane', 2800, 500,  750, 4.75),
    ('TPR',          4200, 700, 1100, 3.20);

-- Catálogo de productos
insert into products (sku, name, material, cycle_time_base_sec, units_per_batch) values
    ('SOLE-RUB-001', 'Suela Hule Industrial',   'rubber',        45, 100),
    ('SOLE-EVA-002', 'Suela EVA Running',        'EVA',           38, 120),
    ('SOLE-PU-003',  'Suela Poliuretano Confort','polyurethane',  52,  80),
    ('SOLE-TPR-004', 'Suela TPR Premium',       'TPR',           40, 150);

-- Estaciones (coordenadas alineadas con config.STATIONS del backend)
insert into machine_states (machine_code, process_name, pos_x, pos_y, pos_z, mtbf_hours, mttr_minutes) values
    ('MIX-01',  'Mezclado',         0, 0, 0, 80, 25),
    ('INJ-01',  'Moldeo/Inyeccion', 6, 0, 0, 60, 40),
    ('DEB-01',  'Desbarbado',      12, 0, 0, 90, 20),
    ('QC-01',   'Control Calidad', 18, 0, 0, 120,15),
    ('PACK-01', 'Empaque',         24, 0, 0, 150,10);
