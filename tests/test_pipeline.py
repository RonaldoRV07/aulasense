"""Prueba de integración: simulador -> colector -> BD -> IA (mock) -> bot de reportes."""
from datetime import datetime

import pytest

from aulasense import ai, collector, db, reporter, simulator


def test_simulador_valores_fisicos():
    lecturas = list(simulator.generar_historial(3, fin=datetime(2026, 12, 10, 21, 0)))
    assert len(lecturas) > 500
    for lec in lecturas:
        assert 400 <= lec["co2"] < 5000
        assert 10 < lec["temperatura"] < 40
        assert lec["ocupacion"] >= 0


def test_colector_rechaza_lectura_invalida(tmp_db):
    with pytest.raises(ValueError):
        collector.procesar_lectura({"aula": "A-301"})
    with pytest.raises(ValueError):
        collector.procesar_lectura({"ts": "x", "aula": "Z-999", "temperatura": 20, "humedad": 50,
                                    "co2": 600, "ruido": 40, "ocupacion": 1})


def test_flujo_completo(tmp_db):
    for lec in simulator.generar_historial(4, fin=datetime(2026, 12, 10, 21, 0)):
        collector.procesar_lectura(lec)
    df = db.lecturas_df(horas=4)
    assert set(df["aula"]) == {"A-301", "A-302", "LAB-B105"}
    assert not db.alertas_df().empty  # en horario de clase debe haber alertas de CO2

    analisis = ai.analizar_aula(df[df["aula"] == "LAB-B105"])
    assert analisis["nivel_riesgo"] in {"BAJO", "MEDIO", "ALTO"}
    assert len(analisis["acciones"]) >= 2

    assert reporter.notificar_alertas() > 0
    assert db.alertas_df(solo_pendientes=True).empty
    rep = reporter.generar_reporte(horas=4)
    assert rep["html"].exists() and rep["csv"].exists()
    assert "LAB-B105" in rep["html"].read_text(encoding="utf-8")


def test_extraer_json_con_bloque_markdown():
    assert ai._extraer_json('```json\n{"a": 1}\n```') == {"a": 1}
