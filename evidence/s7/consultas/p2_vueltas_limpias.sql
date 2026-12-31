-- P2, vueltas limpias de las carreras secas. Sólo lectura: es todo lo que necesita el ajuste de
-- `src/pitwall/p2.py`. Cambiar la temporada para el contraste de 2026 (decisión D-4), que no entra
-- en la cifra. Ver `evidence/s7/p2.md`.
SELECT session_key, driver_number, lap_number, stint_number, compound, tyre_age, lap_duration,
       season, circuit_short_name
FROM pitwall.gold.fct_clean_laps
WHERE season IN (2024, 2025)
  AND NOT race_is_wet      -- carrera mojada: se excluye entera, no sólo el compuesto (paso 0 §2)
  AND NOT is_wet_compound
  AND compound IN ('SOFT', 'MEDIUM', 'HARD');
