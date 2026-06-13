// supabaseClient.ts — Cliente Supabase para el frontend (lectura directa opcional).
// El flujo principal pasa por la API FastAPI, pero este cliente permite suscripciones
// realtime o lecturas directas de catálogos desde el dashboard si se desea.

import { createClient } from "@supabase/supabase-js";

const url = process.env.NEXT_PUBLIC_SUPABASE_URL ?? "";
const anonKey = process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY ?? "";

export const supabase = createClient(url, anonKey);
