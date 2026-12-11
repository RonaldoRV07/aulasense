"""Bot RPA de AulaSense: automatiza dos tareas repetitivas que antes se hacían a mano.

1. Notificar alertas nuevas (CRÍTICO/ADVERTENCIA) por Telegram y/o correo.
2. Generar cada N minutos un reporte HTML + CSV con resumen ejecutivo escrito por IA,
   guardarlo y enviarlo por correo a la coordinación.

Uso:
  python -m aulasense.reporter          # bucle programado
  python -m aulasense.reporter --once   # una sola ejecución (útil para pruebas / CI)
"""
from __future__ import annotations

import argparse
import html
import json
import smtplib
import time
import urllib.parse
import urllib.request
from datetime import datetime
from email.message import EmailMessage

from . import ai, config, db


# ---------------------------------------------------------------- canales
def enviar_telegram(texto: str) -> bool:
    if not (config.TELEGRAM_BOT_TOKEN and config.TELEGRAM_CHAT_ID):
        return False
    url = f"https://api.telegram.org/bot{config.TELEGRAM_BOT_TOKEN}/sendMessage"
    data = urllib.parse.urlencode({"chat_id": config.TELEGRAM_CHAT_ID, "text": texto}).encode()
    try:
        urllib.request.urlopen(url, data=data, timeout=10)
        return True
    except OSError as e:
        print(f"[bot] Telegram falló: {e}")
        return False


def enviar_correo(asunto: str, cuerpo_html: str, adjuntos: list = ()) -> bool:
    if not (config.SMTP_HOST and config.SMTP_USER and config.REPORT_TO):
        return False
    msg = EmailMessage()
    msg["Subject"], msg["From"], msg["To"] = asunto, config.SMTP_USER, config.REPORT_TO
    msg.set_content("Reporte AulaSense IA (ver versión HTML).")
    msg.add_alternative(cuerpo_html, subtype="html")
    for ruta in adjuntos:
        msg.add_attachment(ruta.read_bytes(), maintype="text", subtype="csv", filename=ruta.name)
    try:
        with smtplib.SMTP(config.SMTP_HOST, config.SMTP_PORT, timeout=20) as s:
            s.starttls()
            s.login(config.SMTP_USER, config.SMTP_PASSWORD)
            s.send_message(msg)
        return True
    except (OSError, smtplib.SMTPException) as e:
        print(f"[bot] correo falló: {e}")
        return False


# ---------------------------------------------------------------- tarea 1: alertas
def notificar_alertas() -> int:
    pendientes = db.alertas_df(limit=10_000, solo_pendientes=True)
    if pendientes.empty:
        return 0
    lineas = [f"⚠️ AulaSense IA: {len(pendientes)} alerta(s) nueva(s)"]
    for _, a in pendientes.head(20).iloc[::-1].iterrows():
        icono = "🔴" if a["nivel"] == "CRITICO" else "🟠"
        lineas.append(f"{icono} {a['ts'][11:16]} {a['aula']}: {a['mensaje']}")
    texto = "\n".join(lineas)
    canal = "telegram" if enviar_telegram(texto) else "consola"
    print(f"[bot] alertas notificadas por {canal}:\n{texto}")
    db.marcar_notificadas(pendientes["id"].tolist())
    return len(pendientes)


# ---------------------------------------------------------------- tarea 2: reporte
def _fila(s: dict) -> str:
    color = "#c0392b" if s["co2"]["max"] >= 1500 else "#e67e22" if s["co2"]["max"] > 1000 else "#27ae60"
    return (f"<tr><td>{s['aula']}</td><td>{s['co2']['promedio']:.0f}</td>"
            f"<td style='color:{color};font-weight:bold'>{s['co2']['max']:.0f}</td>"
            f"<td>{s['minutos_co2_sobre_1000']}</td><td>{s['temperatura']['promedio']:.1f}</td>"
            f"<td>{s['humedad']['promedio']:.0f}</td><td>{s['ruido']['max']:.0f}</td>"
            f"<td>{s['confort']['promedio']:.0f}</td></tr>")


def generar_reporte(horas: float = 2) -> dict | None:
    df = db.lecturas_df(horas=horas)
    if df.empty:
        print("[bot] sin datos para el reporte")
        return None
    stats = [ai.estadisticas_aula(g) for _, g in df.groupby("aula")]
    resumen, prov = ai.resumen_ejecutivo(stats)
    ahora = datetime.now()
    sello = ahora.strftime("%Y%m%d_%H%M%S")
    config.REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    csv_path = config.REPORTS_DIR / f"lecturas_{sello}.csv"
    html_path = config.REPORTS_DIR / f"reporte_{sello}.html"
    df.to_csv(csv_path, index=False)

    cuerpo = f"""<!doctype html><html lang="es"><meta charset="utf-8">
<title>Reporte AulaSense IA {ahora:%d/%m/%Y %H:%M}</title>
<body style="font-family:Arial,sans-serif;max-width:820px;margin:24px auto;color:#222">
<h2 style="color:#1F3864">Reporte ambiental de aulas · AulaSense IA</h2>
<p><b>Generado:</b> {ahora:%d/%m/%Y %H:%M} · <b>Periodo:</b> últimas {horas:g} h de datos ·
<b>IA:</b> {prov}</p>
<h3>Resumen ejecutivo (IA)</h3>
<pre style="white-space:pre-wrap;background:#F4F6F7;padding:12px;border-radius:6px;font-family:inherit">{html.escape(resumen)}</pre>
<h3>Indicadores por aula</h3>
<table border="1" cellpadding="6" cellspacing="0" style="border-collapse:collapse;width:100%">
<tr style="background:#D9E2F3"><th>Aula</th><th>CO2 prom. (ppm)</th><th>CO2 máx.</th>
<th>Min. CO2 &gt; 1000</th><th>Temp. prom. (°C)</th><th>Humedad (%)</th><th>Ruido máx. (dB)</th>
<th>Confort prom.</th></tr>
{''.join(_fila(s) for s in stats)}
</table>
<p style="font-size:12px;color:#777">Datos completos en el CSV adjunto. Reporte generado automáticamente por el bot RPA.</p>
</body></html>"""
    html_path.write_text(cuerpo, encoding="utf-8")
    db.registrar_reporte(ahora.isoformat(timespec="seconds"), html_path.name, resumen)
    enviado = enviar_correo(f"Reporte AulaSense IA {ahora:%d/%m %H:%M}", cuerpo, [csv_path])
    print(f"[bot] reporte {html_path.name} generado (IA: {prov}; correo: {'sí' if enviado else 'no configurado'})")
    return {"html": html_path, "csv": csv_path, "resumen": resumen, "proveedor": prov,
            "stats": json.loads(json.dumps(stats, default=str))}


def ciclo():
    notificar_alertas()
    generar_reporte()


def main():
    ap = argparse.ArgumentParser(description="Bot RPA de AulaSense")
    ap.add_argument("--once", action="store_true", help="ejecutar una vez y salir")
    args = ap.parse_args()
    db.init_db()
    if args.once:
        ciclo()
        return
    print(f"[bot] iniciado: alertas cada 30 s, reporte cada {config.REPORT_INTERVAL_MIN:g} min")
    ultimo_reporte = 0.0
    while True:
        notificar_alertas()
        if time.time() - ultimo_reporte >= config.REPORT_INTERVAL_MIN * 60:
            generar_reporte()
            ultimo_reporte = time.time()
        time.sleep(30)


if __name__ == "__main__":
    main()
