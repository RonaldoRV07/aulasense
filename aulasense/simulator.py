"""Simulador de sensores IoT (ESP32 + SCD30/DHT22/micrófono) que publica por MQTT.

Cada aula tiene un modelo físico sencillo:
  * La ocupación sigue el horario de clases.
  * El CO2 sube con las personas y baja con la ventilación (ventanas abiertas o no).
  * La temperatura y el ruido aumentan con la ocupación.

Uso:
  python -m aulasense.simulator              # publica por MQTT en tiempo (acelerado)
  python -m aulasense.simulator --direct     # escribe directo en la BD (sin broker)
  python -m aulasense.simulator --seed 8     # genera 8 horas de historial y termina
"""
from __future__ import annotations

import argparse
import json
import math
import random
import time
from datetime import datetime, timedelta

from . import config

CO2_EXTERIOR = 420.0
# Bloques de clase (hora inicio, hora fin)
HORARIO = [(8, 10), (10, 12), (14, 16), (18, 20), (20, 22)]


class SensorAula:
    def __init__(self, aula_id: str, aforo: int, seed: int | None = None):
        self.aula = aula_id
        self.aforo = aforo
        self.rng = random.Random(seed)
        self.co2 = CO2_EXTERIOR + 30
        self.temp = 21.0
        self.ventanas_abiertas = False
        # Cada aula ventila de forma distinta (el laboratorio ventila peor)
        self.ventilacion_base = 1.6 if "LAB" in aula_id else 2.5  # renovaciones/hora

    def ocupacion(self, t: datetime) -> int:
        h = t.hour + t.minute / 60
        for ini, fin in HORARIO:
            if ini <= h < fin:
                # Llegan los primeros 10 min y se van los últimos 5 min
                llenado = min(1.0, (h - ini) * 6) * min(1.0, (fin - h) * 12)
                base = 0.65 + 0.3 * math.sin(ini)  # cada bloque tiene asistencia distinta
                return max(0, round(self.aforo * base * llenado + self.rng.uniform(-2, 2)))
        return 0

    def paso(self, t: datetime, dt_seg: float) -> dict:
        personas = self.ocupacion(t)
        # Eventos: alguien abre o cierra ventanas
        if self.rng.random() < 0.02 * dt_seg / 60:
            self.ventanas_abiertas = not self.ventanas_abiertas
        ach = self.ventilacion_base + (3.0 if self.ventanas_abiertas else 0)  # renovaciones/hora
        volumen = self.aforo * 7.0  # m3 aproximados del aula
        dt_h = dt_seg / 3600
        # Cada persona exhala ~0.018 m3/h de CO2 -> ppm/h = G / V * 1e6
        generacion = personas * 0.018 / volumen * 1e6
        self.co2 += (generacion - ach * (self.co2 - CO2_EXTERIOR)) * dt_h
        self.co2 = max(CO2_EXTERIOR, self.co2 + self.rng.gauss(0, 6))

        hora = t.hour + t.minute / 60
        temp_objetivo = 20 + 3 * math.sin((hora - 9) / 24 * 2 * math.pi) + personas * 0.12
        if self.ventanas_abiertas:
            temp_objetivo -= 1.5
        self.temp += (temp_objetivo - self.temp) * min(1, dt_h * 1.5) + self.rng.gauss(0, 0.05)

        humedad = 50 + personas * 0.3 - (8 if self.ventanas_abiertas else 0) + self.rng.gauss(0, 1.2)
        ruido = 38 + (14 * math.log10(1 + personas) if personas else 0) + self.rng.gauss(0, 1.5)
        if personas and self.rng.random() < 0.03:  # trabajo en grupo / debate
            ruido += self.rng.uniform(6, 12)

        return {
            "ts": t.isoformat(timespec="seconds"),
            "aula": self.aula,
            "temperatura": round(self.temp, 1),
            "humedad": round(min(95, max(20, humedad)), 1),
            "co2": round(self.co2),
            "ruido": round(ruido, 1),
            "ocupacion": personas,
        }


def crear_sensores(seed=42):
    return [SensorAula(a, aforo, seed + i) for i, (a, (_, aforo)) in enumerate(config.AULAS.items())]


def generar_historial(horas: float, fin: datetime | None = None, paso_seg: int = 60):
    """Genera lecturas simuladas para las últimas `horas` hasta `fin`."""
    fin = fin or datetime.now().replace(second=0, microsecond=0)
    t = fin - timedelta(hours=horas)
    sensores = crear_sensores()
    while t <= fin:
        for s in sensores:
            yield s.paso(t, paso_seg)
        t += timedelta(seconds=paso_seg)


def _procesar_directo(lectura):
    from .collector import procesar_lectura

    procesar_lectura(lectura)


def main():
    ap = argparse.ArgumentParser(description="Simulador IoT AulaSense")
    ap.add_argument("--direct", action="store_true", help="escribir directo en la BD, sin MQTT")
    ap.add_argument("--seed", type=float, metavar="HORAS", help="generar historial y salir")
    args = ap.parse_args()

    if args.seed:
        from . import db

        db.init_db()
        n = 0
        for lec in generar_historial(args.seed):
            _procesar_directo(lec)
            n += 1
        print(f"[simulador] historial generado: {n} lecturas ({args.seed} h)")
        return

    cliente = None
    if not args.direct:
        import paho.mqtt.client as mqtt

        cliente = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="aulasense-sim")
        for intento in range(30):
            try:
                cliente.connect(config.MQTT_HOST, config.MQTT_PORT)
                break
            except OSError:
                print(f"[simulador] esperando broker MQTT ({intento + 1}/30)...")
                time.sleep(2)
        cliente.loop_start()
    else:
        from . import db

        db.init_db()

    sensores = crear_sensores(seed=int(time.time()))
    t_sim = datetime.now().replace(second=0, microsecond=0)
    dt_sim = config.SIM_INTERVAL_SEC * config.SIM_SPEED
    print(f"[simulador] {len(sensores)} aulas · cada {config.SIM_INTERVAL_SEC}s · x{config.SIM_SPEED}")
    while True:
        for s in sensores:
            lec = s.paso(t_sim, dt_sim)
            if cliente:
                topic = f"{config.MQTT_TOPIC_BASE}/{s.aula}/telemetria"
                cliente.publish(topic, json.dumps(lec), qos=1)
            else:
                _procesar_directo(lec)
            print(f"[simulador] {lec['ts']} {lec['aula']}: CO2={lec['co2']} T={lec['temperatura']} "
                  f"personas={lec['ocupacion']}")
        t_sim += timedelta(seconds=dt_sim)
        time.sleep(config.SIM_INTERVAL_SEC)


if __name__ == "__main__":
    main()
