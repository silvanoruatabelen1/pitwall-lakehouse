-- Parámetros del modelo de Gold: el único lugar donde viven los umbrales y la corrección por combustible.
-- Cualquier otro SQL de Gold los lee de aquí; no repite números.
CREATE OR REPLACE TABLE pitwall.gold.model_params AS
SELECT * FROM VALUES
  -- Plausibilidad de la duración de una vuelta (SPEC-003 DQ-03, umbral global provisional).
  ('lap_duration_min_s', 60.0D, 's', 'regla',
   'SPEC-003 DQ-03: una vuelta de menos de 60 s no es plausible'),
  ('lap_duration_max_s', 200.0D, 's', 'regla',
   'SPEC-003 DQ-03: una vuelta de más de 200 s no es una vuelta de carrera'),
  -- Paso por boxes largo (contrato de datos H9): se marca, no se descarta por esto solo.
  ('lane_duration_long_s', 60.0D, 's', 'regla',
   'Contrato de datos H9: paso por el carril de más de 60 s'),
  -- Mínimo de vueltas limpias de referencia para calcular la pérdida de una parada.
  ('min_baseline_laps', 3.0D, 'vueltas', 'regla',
   'Con menos vueltas limpias en los stints adyacentes la mediana no es una referencia'),
  -- Una celda de degradación (compuesto x circuito x temporada) es confiable con al menos estas
  -- vueltas y stints. Umbrales de partida, sin sustento estadístico fino: con 5 stints la
  -- pendiente todavía varía mucho de una celda a otra (ver el error estándar publicado).
  ('degradation_min_laps', 60.0D, 'vueltas', 'regla',
   'Celda de agg_degradation con menos vueltas: no confiable'),
  ('degradation_min_stints', 5.0D, 'stints', 'regla',
   'Celda de agg_degradation con menos stints: no confiable'),
  -- Una carrera es mojada si usa INTERMEDIATE o WET, o si al menos esta fracción de sus vueltas
  -- arranca con lluvia. Una sola medición con lluvia (Catalunya 2024: 20 de 1206 vueltas; Miami 2025:
  -- 30 de 465) no alcanza. Umbral de partida sin sustento fino: está en la tabla para poder moverlo.
  ('wet_rain_laps_share', 0.1D, 'fracción', 'supuesto',
   'Umbral de partida: Catalunya 2024 y Miami 2025 (secas) tienen 2 % y 6 % de vueltas con lluvia'),
  -- Una parada queda marcada (`baseline_drift`) si la referencia del stint difiere del ritmo de las
  -- vueltas limpias que la rodean en más de esto. Sólo marca: no cambia la cifra principal.
  ('baseline_drift_max_s', 2.0D, 's', 'supuesto',
   'Umbral de partida: 9 de 1011 paradas de la muestra principal lo superan (evidence/s5/minimo_perdida.md)'),
  -- Temporadas de la cifra de `agg_pit_loss`. `fct_pit_loss` conserva todas; la cifra publicada es la
  -- que se midió y verificó en S5 (2024-2025). Sumar una temporada es una decisión: cargar datos
  -- nuevos no debe mover la cifra sin que nadie lo decida.
  ('pit_loss_first_season', 2024.0D, 'año', 'regla',
   'Primera temporada de la cifra de agg_pit_loss (S5 midió 2024 y 2025)'),
  ('pit_loss_last_season', 2025.0D, 'año', 'regla',
   'Última temporada de la cifra de agg_pit_loss (S5 midió 2024 y 2025)'),
  -- Corrección por combustible: segundos que se gana por vuelta al quemar combustible.
  -- SUPUESTO sin fuente verificada en este repositorio: ver ADR-005. Con 0 no se corrige.
  ('fuel_effect_s_per_lap', 0.0D, 's/vuelta', 'supuesto',
   'ADR-005: pendiente de fuente pública; 0 = sin corrección')
AS t(name, value, unit, status, source);
