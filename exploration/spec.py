"""Lo que las SPEC y la documentación dicen de OpenF1, para contrastarlo con lo medido."""

SESSION_ENDPOINTS = ("drivers", "laps", "stints", "pit", "race_control", "weather")
ENDPOINTS = ("meetings", "sessions", *SESSION_ENDPOINTS)

# Claves naturales candidatas (SPEC-003, sección 3).
NATURAL_KEYS: dict[str, tuple[str, ...]] = {
    "meetings": ("meeting_key",),
    "sessions": ("session_key",),
    "drivers": ("session_key", "driver_number"),
    "laps": ("session_key", "driver_number", "lap_number"),
    "stints": ("session_key", "driver_number", "stint_number"),
    "pit": ("session_key", "driver_number", "lap_number"),
    "race_control": ("session_key", "date", "message"),
    "weather": ("session_key", "date"),
}

# Campos que nombra SPEC-003 (secciones 3 y 5). Tipo sólo si lo declara el diagrama (sección 5).
SPEC_TYPES: dict[str, dict[str, str | None]] = {
    "meetings": {
        "meeting_key": "int",
        "year": "int",
        "meeting_name": None,
        "circuit_short_name": "string",
        "country_name": None,
        "date_start": None,
    },
    "sessions": {
        "session_key": "int",
        "meeting_key": "int",
        "session_name": None,
        "session_type": "string",
        "date_start": None,
        "date_end": None,
    },
    "drivers": {
        "session_key": "int",
        "driver_number": "int",
        "name_acronym": None,
        "full_name": None,
        "team_name": "string",
    },
    "laps": {
        "session_key": "int",
        "driver_number": "int",
        "lap_number": "int",
        "lap_duration": "double",
        "duration_sector_1": None,
        "duration_sector_2": None,
        "duration_sector_3": None,
        "is_pit_out_lap": "boolean",
        "date_start": None,
    },
    "stints": {
        "session_key": "int",
        "driver_number": "int",
        "stint_number": "int",
        "compound": "string",
        "lap_start": "int",
        "lap_end": "int",
        "tyre_age_at_start": None,
    },
    "pit": {
        "session_key": "int",
        "driver_number": "int",
        "lap_number": "int",
        "pit_duration": "double",
        "date": None,
    },
    "race_control": {
        "session_key": None,
        "date": None,
        "message": None,
        "category": None,
        "flag": None,
        "scope": None,
        "lap_number": None,
    },
    "weather": {
        "session_key": None,
        "date": None,
        "air_temperature": None,
        "track_temperature": None,
        "rainfall": None,
    },
}


def _fields(text: str) -> set[str]:
    return set(text.split())


# Campos de https://openf1.org/docs/ (consultada el 01/12/2026).
DOCUMENTED_FIELDS: dict[str, set[str]] = {
    "meetings": _fields(
        "circuit_key circuit_info_url circuit_image circuit_short_name circuit_type "
        "country_code country_flag country_key country_name date_end date_start gmt_offset "
        "is_cancelled location meeting_key meeting_name meeting_official_name year"
    ),
    "sessions": _fields(
        "circuit_key circuit_short_name country_code country_key country_name date_end "
        "date_start gmt_offset is_cancelled location meeting_key session_key session_name "
        "session_type year"
    ),
    "drivers": _fields(
        "broadcast_name country_code driver_number first_name full_name headshot_url last_name "
        "meeting_key name_acronym session_key team_colour team_name"
    ),
    "laps": _fields(
        "date_start driver_number duration_sector_1 duration_sector_2 duration_sector_3 "
        "i1_speed i2_speed is_pit_out_lap lap_duration lap_number meeting_key "
        "segments_sector_1 segments_sector_2 segments_sector_3 session_key st_speed"
    ),
    "stints": _fields(
        "compound driver_number lap_end lap_start meeting_key session_key stint_number "
        "tyre_age_at_start"
    ),
    "pit": _fields(
        "date driver_number lane_duration lap_number meeting_key pit_duration session_key "
        "stop_duration"
    ),
    "race_control": _fields(
        "category date driver_number flag lap_number meeting_key message qualifying_phase "
        "scope sector session_key"
    ),
    "weather": _fields(
        "air_temperature date humidity meeting_key pressure rainfall session_key "
        "track_temperature wind_direction wind_speed"
    ),
}
