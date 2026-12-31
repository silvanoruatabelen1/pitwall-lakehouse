-- P4 y P5: todo lo que necesitan los cálculos. Sólo lectura (SELECT). Cada bloque se corre con
-- `consulta_solo_lectura.py <warehouse> <archivo.sql> <salida.json>` y los JSON los lee
-- `p4_p5_calculo.py`. Ver `evidence/s7/p4.md` y `evidence/s7/p5.md`.

-- d_clean.json: vueltas limpias de carreras secas (la misma consulta de P2).
SELECT session_key, driver_number, lap_number, stint_number, compound, tyre_age, lap_duration, season, circuit_short_name
FROM pitwall.gold.fct_clean_laps
WHERE season IN (2024, 2025) AND NOT race_is_wet AND NOT is_wet_compound AND compound IN ('SOFT','MEDIUM','HARD');

-- d_stops.json: todas las paradas con el régimen por instante de entrada y el período que lo contiene.
SELECT p.session_key, p.driver_number, p.lap_number, p.season, p.circuit_key, p.circuit_short_name,
       p.pit_date, p.lane_duration, p.in_lap_duration, p.out_lap_duration, p.pit_loss_s, p.exclusion_reason,
       p.is_valid, p.race_is_wet, p.under_red, p.neutralization_window, p.neutralization_at_entry,
       p.in_main_figure, p.is_consecutive, p.has_tyre_change,
       r.start_ts AS period_start, r.period_type AS period_type_entry
FROM pitwall.gold.fct_pit_loss p
LEFT JOIN pitwall.gold.race_control_periods r
  ON r.session_key = p.session_key
 AND (p.pit_date - make_interval(0,0,0,0,0,0,p.lane_duration)) >= r.start_ts
 AND (p.pit_date - make_interval(0,0,0,0,0,0,p.lane_duration)) < r.end_ts
 AND r.period_type = p.neutralization_at_entry;

-- d_laps2024.json, d_laps2025.json, d_laps2026.json: todas las vueltas de carrera (una consulta por temporada).
SELECT l.session_key, l.driver_number, l.lap_number, l.lap_duration, l.is_pit_out_lap, l.date_start, l.season
FROM pitwall.silver.laps l JOIN pitwall.silver.sessions s ON s.session_key = l.session_key
WHERE l.season = 2024 AND s.session_name = 'Race';

-- d_stints.json
SELECT st.session_key, st.driver_number, st.stint_number, st.compound, st.lap_start, st.lap_end,
       st.tyre_age_at_start, st.season
FROM pitwall.silver.stints st JOIN pitwall.silver.sessions s ON s.session_key = st.session_key
WHERE s.session_name = 'Race';

-- d_periods.json
SELECT session_key, period_type, start_ts, end_ts FROM pitwall.gold.race_control_periods;

-- d_rc2026.json: carreras de 2026 con arranque o relanzamiento detrás del auto de seguridad (P4-E).
SELECT DISTINCT rc.session_key, s.circuit_short_name, rc.season, rc.message
FROM pitwall.silver.race_control rc JOIN pitwall.silver.sessions s ON s.session_key = rc.session_key
WHERE rc.season = 2026 AND s.session_name = 'Race'
  AND (rc.message RLIKE 'DELAYED START' OR rc.message RLIKE 'SAFETY CAR LIGHTS ON'
       OR rc.message RLIKE 'FORMATION LAP' OR rc.message RLIKE 'EXTRA FORMATION LAP');
