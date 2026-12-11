"""Prueba rápida de la conexión con la IA y medición del tiempo de respuesta.

Uso:  python -m aulasense.probar_ia            # prueba y mide el tiempo
      python -m aulasense.probar_ia --modelos  # lista los modelos Flash disponibles
(Requiere GEMINI_API_KEY en el entorno. Si la BD está vacía, genera 4 h de datos de prueba.)
"""
import json
import time

from . import ai, collector, db, simulator


def main():
    import sys

    if "--modelos" in sys.argv:
        from google import genai

        from . import config

        print("\n".join(ai.modelos_flash_disponibles(genai.Client(api_key=config.GEMINI_API_KEY))))
        return
    db.init_db()
    if db.lecturas_df().empty:
        for lec in simulator.generar_historial(4):
            collector.procesar_lectura(lec)
    print(f"Proveedor configurado: {ai.proveedor_activo()}")
    df = db.lecturas_df("LAB-B105", 4)
    t0 = time.perf_counter()
    res = ai.analizar_aula(df)
    seg = time.perf_counter() - t0
    print(f"Motor que respondió: {res['_proveedor']} · tiempo: {seg:.1f} s")
    print(json.dumps({k: v for k, v in res.items() if not k.startswith("_")}, ensure_ascii=False, indent=2))
    if res["_proveedor"] == "mock":
        print("\n⚠ Respondió el modo de respaldo. Revisa el mensaje [ia] de arriba: 503 = Gemini saturado (prueba en unos minutos); 404 = modelo inexistente; 400/403 = clave inválida.")


if __name__ == "__main__":
    main()
