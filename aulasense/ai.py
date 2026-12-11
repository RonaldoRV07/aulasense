"""Capa de IA generativa: Gemini (por defecto), OpenAI u modo "mock" sin clave.

Todas las funciones devuelven resultados aunque la API falle (se usa el modo mock como
respaldo), para que el dashboard nunca se caiga durante la demostración.
"""
from __future__ import annotations

import json
import re
import time

import pandas as pd

from . import config, prompts, rules


# ---------------------------------------------------------------- estadísticas
def estadisticas_aula(df: pd.DataFrame) -> dict:
    """Resume un DataFrame de lecturas de un aula en un dict compacto para el prompt."""
    if df.empty:
        return {}
    d = {"aula": df["aula"].iloc[0], "desde": str(df["ts"].min()), "hasta": str(df["ts"].max()),
         "lecturas": int(len(df))}
    for m in ("co2", "temperatura", "humedad", "ruido", "ocupacion", "confort"):
        s = df[m].astype(float)
        d[m] = {"actual": round(s.iloc[-1], 1), "promedio": round(s.mean(), 1),
                "max": round(s.max(), 1), "min": round(s.min(), 1)}
    lim = rules.THRESHOLDS["co2"][2]
    d["minutos_co2_sobre_1000"] = int((df["co2"] > lim).sum())  # 1 lectura ≈ 1 minuto simulado
    pico = df.loc[df["co2"].idxmax()]
    d["pico_co2"] = {"valor": float(pico["co2"]), "hora": str(pico["ts"]), "ocupacion": int(pico["ocupacion"])}
    reciente = df.tail(15)["co2"]
    d["tendencia_co2"] = "subiendo" if reciente.iloc[-1] - reciente.iloc[0] > 50 else (
        "bajando" if reciente.iloc[0] - reciente.iloc[-1] > 50 else "estable")
    return d


# ---------------------------------------------------------------- proveedores
def modelos_flash_disponibles(client) -> list[str]:
    """Modelos Flash de texto que la clave puede usar, del más nuevo al más antiguo."""
    excluir = ("image", "tts", "live", "audio", "preview", "lite")
    nombres = [m.name.removeprefix("models/") for m in client.models.list()]
    return sorted((n for n in nombres if "flash" in n and not any(x in n for x in excluir)), reverse=True)


def _llamar_gemini(sistema: str, usuario: str, json_mode: bool) -> str:
    from google import genai
    from google.genai import errors, types

    client = genai.Client(api_key=config.GEMINI_API_KEY)

    def armar_cfg(razonamiento_bajo: bool):
        # Los modelos Gemini 3 "piensan" antes de responder; para un diagnóstico corto basta un nivel bajo,
        # lo que reduce mucho el tiempo de respuesta.
        extra = {"thinking_config": types.ThinkingConfig(thinking_level=types.ThinkingLevel.LOW)} \
            if razonamiento_bajo else {}
        return types.GenerateContentConfig(
            system_instruction=sistema,
            temperature=0.2 if json_mode else 0.4,
            response_mime_type="application/json" if json_mode else "text/plain",
            **extra,
        )

    usar_bajo = config.GEMINI_THINKING_LOW
    cfg = armar_cfg(usar_bajo)

    intentos = [config.GEMINI_MODEL]
    for intento in range(4):
        modelo = intentos[min(intento, len(intentos) - 1)]
        try:
            resp = client.models.generate_content(model=modelo, contents=usuario, config=cfg)
            if modelo != config.GEMINI_MODEL:
                print(f"[ia] se usó el modelo alternativo {modelo}")
            break
        except (errors.ClientError, errors.ServerError) as e:
            if e.code == 400 and usar_bajo:  # el modelo no admite thinking_level: se quita y se reintenta
                usar_bajo, cfg = False, armar_cfg(False)
                intentos.insert(intento + 1, modelo)
                continue
            # 404: el modelo ya no existe · 503/500/429: saturación temporal -> reintento o modelo alternativo
            if e.code not in (404, 429, 500, 503) or intento == 3:
                raise
            print(f"[ia] {e.code} con {modelo}; reintentando...")
            if len(intentos) == 1:
                intentos += [m for m in modelos_flash_disponibles(client) if m != config.GEMINI_MODEL][:2]
            if e.code == 404 and len(intentos) > 1:
                config.GEMINI_MODEL = intentos[1]
            time.sleep(1.5)
    return resp.text


def _llamar_openai(sistema: str, usuario: str, json_mode: bool) -> str:
    from openai import OpenAI  # opcional: pip install openai

    client = OpenAI(api_key=config.OPENAI_API_KEY)
    kwargs = {"response_format": {"type": "json_object"}} if json_mode else {}
    resp = client.chat.completions.create(
        model=config.OPENAI_MODEL, temperature=0.2 if json_mode else 0.4,
        messages=[{"role": "system", "content": sistema}, {"role": "user", "content": usuario}], **kwargs)
    return resp.choices[0].message.content


def proveedor_activo() -> str:
    if config.AI_PROVIDER == "gemini" and config.GEMINI_API_KEY and "pega_aqui" not in config.GEMINI_API_KEY:
        return "gemini"
    if config.AI_PROVIDER == "openai" and config.OPENAI_API_KEY:
        return "openai"
    return "mock"


def _llamar(sistema: str, usuario: str, json_mode: bool = False) -> tuple[str, str]:
    """Devuelve (texto, proveedor_usado). Si la API falla, retorna ("", "mock")."""
    prov = proveedor_activo()
    try:
        if prov == "gemini":
            return _llamar_gemini(sistema, usuario, json_mode), "gemini"
        if prov == "openai":
            return _llamar_openai(sistema, usuario, json_mode), "openai"
    except Exception as e:  # noqa: BLE001 - la demo no debe caerse por la API
        print(f"[ia] error con {prov}: {e} -> se usa modo mock")
    return "", "mock"


def _extraer_json(texto: str) -> dict:
    texto = re.sub(r"^```(json)?|```$", "", texto.strip(), flags=re.M).strip()
    return json.loads(texto)


# ---------------------------------------------------------------- respaldo mock
def _analisis_mock(st: dict) -> dict:
    co2, temp, ruido = st["co2"], st["temperatura"], st["ruido"]
    riesgo = "ALTO" if co2["max"] >= 1500 else "MEDIO" if co2["max"] > 1000 or temp["max"] > 26 else "BAJO"
    acciones = ["Abrir ventanas y puerta 10 minutos al inicio de cada hora"]
    if co2["max"] > 1000:
        acciones.append("Hacer una pausa activa de 5 minutos fuera del aula a mitad de la clase")
    if temp["max"] > 26:
        acciones.append("Encender ventiladores o cerrar persianas del lado soleado")
    if ruido["max"] > 65:
        acciones.append("Recordar normas de convivencia y usar micrófono el docente")
    acciones.append("Reportar a mantenimiento si el CO2 supera 1000 ppm con ventanas abiertas")
    return {
        "nivel_riesgo": riesgo,
        "diagnostico": (f"CO2 promedio de {co2['promedio']:.0f} ppm con un pico de {co2['max']:.0f} ppm "
                        f"({st['minutos_co2_sobre_1000']} min sobre 1000 ppm). Temperatura promedio "
                        f"{temp['promedio']:.1f} °C y ruido máximo {ruido['max']:.0f} dB."),
        "causas_probables": [f"Ocupación de hasta {st['ocupacion']['max']:.0f} personas",
                             "Ventilación natural insuficiente durante las clases"],
        "acciones": acciones[:4],
        "mensaje_aula": "Ventilemos el aula unos minutos para respirar mejor y mantener la concentración."
                        if riesgo != "BAJO" else "Condiciones ambientales adecuadas. ¡Buena clase!",
    }


# ---------------------------------------------------------------- API pública
def analizar_aula(df: pd.DataFrame) -> dict:
    st = estadisticas_aula(df)
    if not st:
        return {"error": "Sin datos para analizar"}
    usuario = "Estadísticas del aula (JSON):\n" + json.dumps(st, ensure_ascii=False, indent=1)
    texto, prov = _llamar(prompts.SISTEMA_ANALISIS, usuario, json_mode=True)
    try:
        res = _extraer_json(texto) if texto else _analisis_mock(st)
    except (json.JSONDecodeError, ValueError):
        res, prov = _analisis_mock(st), "mock"
    res["_proveedor"] = prov
    res["_estadisticas"] = st
    return res


def resumen_ejecutivo(stats_por_aula: list[dict]) -> tuple[str, str]:
    usuario = "Estadísticas por aula (JSON):\n" + json.dumps(stats_por_aula, ensure_ascii=False)
    texto, prov = _llamar(prompts.SISTEMA_RESUMEN, usuario)
    if texto:
        return texto.strip(), prov
    lineas = ["Estado general: " + ("hay aulas con ventilación insuficiente." if any(
        s["co2"]["max"] > 1000 for s in stats_por_aula) else "condiciones adecuadas en todas las aulas.")]
    for s in stats_por_aula:
        lineas.append(f"- {s['aula']}: CO2 prom. {s['co2']['promedio']:.0f} ppm, máx. {s['co2']['max']:.0f} ppm; "
                      f"temp. prom. {s['temperatura']['promedio']:.1f} °C.")
    lineas.append("Recomendaciones: 1) ventilar 10 min por hora en las aulas con CO2 > 1000 ppm; "
                  "2) revisar la extracción de aire del aula con peor indicador.")
    return "\n".join(lineas), "mock"


def chat(pregunta: str, contexto: list[dict]) -> tuple[str, str]:
    usuario = ("CONTEXTO (estadísticas recientes por aula):\n" + json.dumps(contexto, ensure_ascii=False)
               + f"\n\nPREGUNTA: {pregunta}")
    texto, prov = _llamar(prompts.SISTEMA_CHAT, usuario)
    if texto:
        return texto.strip(), prov
    peor = max(contexto, key=lambda s: s["co2"]["actual"]) if contexto else None
    if not peor:
        return "Aún no hay datos de sensores.", "mock"
    return (f"(Modo sin IA) El aula con mayor CO2 ahora es {peor['aula']} con {peor['co2']['actual']:.0f} ppm "
            f"y {peor['ocupacion']['actual']:.0f} personas. Configura GEMINI_API_KEY para respuestas completas."), "mock"
