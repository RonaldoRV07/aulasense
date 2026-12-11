"""Colector IoT: se suscribe al broker MQTT, valida cada lectura, calcula el índice
de confort, la guarda en SQLite y registra alertas cuando una métrica cambia de nivel."""
from __future__ import annotations

import json
import time

from . import config, db, rules

CAMPOS = ("ts", "aula", "temperatura", "humedad", "co2", "ruido", "ocupacion")


def validar(lectura: dict) -> dict:
    faltan = [c for c in CAMPOS if c not in lectura]
    if faltan:
        raise ValueError(f"lectura incompleta, faltan: {faltan}")
    if lectura["aula"] not in config.AULAS:
        raise ValueError(f"aula desconocida: {lectura['aula']}")
    if not (0 < float(lectura["co2"]) < 10000):
        raise ValueError("CO2 fuera de rango físico")
    return lectura


def procesar_lectura(lectura: dict, path=None) -> list[rules.Evaluacion]:
    """Guarda la lectura y genera alertas solo cuando cambia el nivel (evita spam)."""
    lectura = validar(dict(lectura))
    lectura["confort"] = rules.indice_confort(lectura)
    db.insertar_lectura(lectura, path)
    evaluaciones = rules.evaluar_lectura(lectura)
    for ev in evaluaciones:
        previo = db.ultimo_nivel(lectura["aula"], ev.metrica, path)
        nivel = rules.con_histeresis(ev.metrica, ev.valor, previo)
        if nivel != previo:
            mensaje = ev.mensaje if nivel == ev.nivel else f"{ev.metrica} en nivel {nivel.lower()}: {ev.valor:.0f}"
            db.insertar_alerta(lectura["ts"], lectura["aula"], ev.metrica, nivel, mensaje, path)
    return evaluaciones


def main():
    import paho.mqtt.client as mqtt

    db.init_db()
    topic = f"{config.MQTT_TOPIC_BASE}/+/telemetria"

    def on_connect(client, userdata, flags, reason_code, properties):
        print(f"[colector] conectado ({reason_code}); suscrito a {topic}")
        client.subscribe(topic, qos=1)

    def on_message(client, userdata, msg):
        try:
            evs = procesar_lectura(json.loads(msg.payload))
            peor = rules.nivel_global(evs)
            print(f"[colector] {msg.topic} -> guardado ({peor})")
        except (ValueError, json.JSONDecodeError) as e:
            print(f"[colector] lectura descartada: {e}")

    cliente = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="aulasense-colector")
    cliente.on_connect = on_connect
    cliente.on_message = on_message
    for intento in range(30):
        try:
            cliente.connect(config.MQTT_HOST, config.MQTT_PORT)
            break
        except OSError:
            print(f"[colector] esperando broker MQTT ({intento + 1}/30)...")
            time.sleep(2)
    cliente.loop_forever()


if __name__ == "__main__":
    main()
