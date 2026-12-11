"""Reglas de confort ambiental del aula (lógica pura, sin dependencias externas).

Umbrales basados en recomendaciones habituales de calidad de aire interior:
CO2 < 800 ppm ideal, > 1000 ppm ventilación insuficiente, > 1500 ppm crítico.
"""
from __future__ import annotations

from dataclasses import dataclass

# metrica: (unidad, min_ok, max_ok, max_critico)
THRESHOLDS = {
    "co2": ("ppm", None, 1000, 1500),
    "temperatura": ("°C", 18, 26, 29),
    "humedad": ("%", 30, 65, 80),
    "ruido": ("dB", None, 65, 75),
}

NIVELES = ("OK", "ADVERTENCIA", "CRITICO")


@dataclass
class Evaluacion:
    metrica: str
    valor: float
    nivel: str
    mensaje: str


def evaluar_metrica(metrica: str, valor: float) -> Evaluacion:
    unidad, minimo, maximo, critico = THRESHOLDS[metrica]
    if critico is not None and valor >= critico:
        return Evaluacion(metrica, valor, "CRITICO", f"{metrica} crítico: {valor:.0f} {unidad} (≥ {critico})")
    if maximo is not None and valor > maximo:
        return Evaluacion(metrica, valor, "ADVERTENCIA", f"{metrica} alto: {valor:.0f} {unidad} (> {maximo})")
    if minimo is not None and valor < minimo:
        return Evaluacion(metrica, valor, "ADVERTENCIA", f"{metrica} bajo: {valor:.0f} {unidad} (< {minimo})")
    return Evaluacion(metrica, valor, "OK", f"{metrica} normal: {valor:.0f} {unidad}")


def con_histeresis(metrica: str, valor: float, nivel_previo: str, margen: float = 0.05) -> str:
    """Evita alertas intermitentes: para BAJAR de nivel, el valor debe alejarse un 5 % del umbral."""
    nivel = evaluar_metrica(metrica, valor).nivel
    if NIVELES.index(nivel) >= NIVELES.index(nivel_previo):
        return nivel
    _, minimo, maximo, critico = THRESHOLDS[metrica]
    if nivel_previo == "CRITICO" and critico is not None and valor >= critico * (1 - margen):
        return "CRITICO"
    if maximo is not None and valor > maximo * (1 - margen):
        return max(nivel, "ADVERTENCIA", key=NIVELES.index)
    if minimo is not None and valor < minimo * (1 + margen):
        return max(nivel, "ADVERTENCIA", key=NIVELES.index)
    return nivel


def evaluar_lectura(lectura: dict) -> list[Evaluacion]:
    """Evalúa todas las métricas conocidas de una lectura de sensor."""
    return [evaluar_metrica(m, float(lectura[m])) for m in THRESHOLDS if m in lectura]


def indice_confort(lectura: dict) -> int:
    """Índice 0–100: 100 = condiciones ideales. Penaliza cada métrica fuera de rango."""
    penal = {"OK": 0, "ADVERTENCIA": 15, "CRITICO": 35}
    score = 100 - sum(penal[e.nivel] for e in evaluar_lectura(lectura))
    co2 = float(lectura.get("co2", 0))
    if co2 > 800:  # penalización suave y continua por CO2
        score -= min(20, (co2 - 800) / 40)
    return max(0, min(100, round(score)))


def nivel_global(evaluaciones: list[Evaluacion]) -> str:
    peor = max((NIVELES.index(e.nivel) for e in evaluaciones), default=0)
    return NIVELES[peor]
