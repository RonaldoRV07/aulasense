"""Dashboard Streamlit de AulaSense IA: monitoreo en tiempo real + asistente IA + reportes.

Ejecutar:  streamlit run aulasense/dashboard.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from aulasense import ai, config, db, reporter, rules  # noqa: E402

st.set_page_config(page_title="AulaSense IA", page_icon="🌿", layout="wide")
db.init_db()

COLORES = {"OK": "#27ae60", "ADVERTENCIA": "#e67e22", "CRITICO": "#c0392b"}
RIESGO = {"BAJO": "#27ae60", "MEDIO": "#e67e22", "ALTO": "#c0392b"}

st.markdown(
    """<style>
    .tarjeta{border-radius:12px;padding:14px 16px;color:white;margin-bottom:8px}
    .tarjeta h4{margin:0;font-size:15px;opacity:.9} .tarjeta .v{font-size:30px;font-weight:700}
    .tarjeta small{opacity:.9}
    .badge{display:inline-block;padding:4px 12px;border-radius:20px;color:white;font-weight:700}
    </style>""",
    unsafe_allow_html=True,
)

# ---------------------------------------------------------------- barra lateral
with st.sidebar:
    st.title("🌿 AulaSense IA")
    st.caption("Monitoreo ambiental inteligente de aulas")
    aula = st.selectbox("Aula", list(config.AULAS), format_func=lambda a: config.AULAS[a][0])
    horas = st.slider("Ventana de tiempo (horas)", 1, 12, 4)
    prov = ai.proveedor_activo()
    st.markdown(f"**Motor de IA:** `{prov}`" + ("" if prov != "mock" else " (sin clave: respuestas de respaldo)"))
    st.markdown(f"**Broker MQTT:** `{config.MQTT_HOST}:{config.MQTT_PORT}`")
    st.divider()
    if st.button("🤖 Ejecutar bot de reportes ahora", width="stretch"):
        with st.spinner("El bot está notificando alertas y generando el reporte..."):
            n = reporter.notificar_alertas()
            r = reporter.generar_reporte(horas=horas)
        st.success(f"Listo: {n} alertas notificadas" + (f" y reporte {r['html'].name}" if r else ""))


def tarjeta_aula(a: str, df):
    ult = df.iloc[-1]
    nivel = rules.nivel_global(rules.evaluar_lectura(ult.to_dict()))
    st.markdown(
        f"<div class='tarjeta' style='background:{COLORES[nivel]}'><h4>{config.AULAS[a][0]}</h4>"
        f"<div class='v'>{int(ult['confort'])}<small>/100 confort</small></div>"
        f"<small>CO2 {ult['co2']:.0f} ppm · {ult['temperatura']:.1f} °C · {int(ult['ocupacion'])} personas</small>"
        f"<br><small><b>{nivel}</b> · {ult['ts']:%H:%M}</small></div>",
        unsafe_allow_html=True,
    )


def grafico_co2(df):
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_trace(go.Scatter(x=df["ts"], y=df["ocupacion"], name="Ocupación", fill="tozeroy",
                             line=dict(color="rgba(52,152,219,.35)", width=0)), secondary_y=True)
    fig.add_trace(go.Scatter(x=df["ts"], y=df["co2"], name="CO2 (ppm)", line=dict(color="#1F3864", width=2.5)))
    fig.add_hline(y=1000, line_dash="dash", line_color="#e67e22", annotation_text="1000 ppm")
    fig.add_hline(y=1500, line_dash="dash", line_color="#c0392b", annotation_text="1500 ppm")
    fig.update_layout(height=330, margin=dict(l=10, r=10, t=30, b=10), legend={"orientation": "h", "y": 1.02, "x": 1, "xanchor": "right", "yanchor": "bottom"},
                      title="CO2 vs. ocupación")
    fig.update_yaxes(title_text="CO2 (ppm)", secondary_y=False)
    fig.update_yaxes(title_text="personas", secondary_y=True, showgrid=False)
    return fig


def mini(df, col, titulo, color, rango):
    fig = go.Figure(go.Scatter(x=df["ts"], y=df[col], line=dict(color=color, width=2)))
    fig.add_hrect(y0=rango[0], y1=rango[1], fillcolor="green", opacity=0.07, line_width=0)
    fig.update_layout(height=220, margin=dict(l=10, r=10, t=35, b=10), title=titulo, showlegend=False)
    return fig


tab_vivo, tab_ia, tab_alertas = st.tabs(["📡 Monitoreo en vivo", "🧠 Asistente IA", "🔔 Alertas y reportes"])

# ---------------------------------------------------------------- monitoreo en vivo
with tab_vivo:

    @st.fragment(run_every=5)
    def panel_vivo():
        todo = db.lecturas_df(horas=horas)
        if todo.empty:
            st.info("Esperando datos de los sensores... Inicia el simulador IoT.")
            return
        cols = st.columns(len(config.AULAS))
        for c, a in zip(cols, config.AULAS, strict=True):
            sub = todo[todo["aula"] == a]
            if not sub.empty:
                with c:
                    tarjeta_aula(a, sub)
        df = todo[todo["aula"] == aula]
        if df.empty:
            return
        ult, prev = df.iloc[-1], df.iloc[max(0, len(df) - 11)]
        st.subheader(f"{config.AULAS[aula][0]} · última lectura {ult['ts']:%d/%m %H:%M}")
        m = st.columns(5)
        m[0].metric("CO2", f"{ult['co2']:.0f} ppm", f"{ult['co2'] - prev['co2']:+.0f}", delta_color="inverse")
        m[1].metric("Temperatura", f"{ult['temperatura']:.1f} °C", f"{ult['temperatura'] - prev['temperatura']:+.1f}",
                    delta_color="inverse")
        m[2].metric("Humedad", f"{ult['humedad']:.0f} %", f"{ult['humedad'] - prev['humedad']:+.0f}", delta_color="off")
        m[3].metric("Ruido", f"{ult['ruido']:.0f} dB", f"{ult['ruido'] - prev['ruido']:+.0f}", delta_color="inverse")
        m[4].metric("Ocupación", f"{int(ult['ocupacion'])} / {config.AULAS[aula][1]}",
                    f"{int(ult['ocupacion'] - prev['ocupacion']):+d}", delta_color="off")
        st.plotly_chart(grafico_co2(df), width="stretch")
        g = st.columns(3)
        g[0].plotly_chart(mini(df, "temperatura", "Temperatura (°C)", "#e74c3c", (18, 26)), width="stretch")
        g[1].plotly_chart(mini(df, "humedad", "Humedad (%)", "#3498db", (30, 65)), width="stretch")
        g[2].plotly_chart(mini(df, "ruido", "Ruido (dB)", "#8e44ad", (0, 65)), width="stretch")

    panel_vivo()

# ---------------------------------------------------------------- asistente IA
with tab_ia:
    izq, der = st.columns([1.1, 1])
    with izq:
        st.subheader("Diagnóstico inteligente del aula")
        st.caption("La IA recibe las estadísticas medidas y devuelve un diagnóstico estructurado (JSON).")
        if st.button(f"🧠 Analizar {config.AULAS[aula][0]} con IA", type="primary"):
            with st.spinner("Consultando a la IA..."):
                st.session_state["analisis"] = ai.analizar_aula(db.lecturas_df(aula, horas))
        res = st.session_state.get("analisis")
        if res and "error" not in res:
            color = RIESGO.get(res.get("nivel_riesgo"), "#7f8c8d")
            st.markdown(f"<span class='badge' style='background:{color}'>Riesgo {res.get('nivel_riesgo')}</span>"
                        f" &nbsp; <small>Aula {res['_estadisticas']['aula']} · motor: {res['_proveedor']}</small>",
                        unsafe_allow_html=True)
            st.markdown(f"**Diagnóstico.** {res.get('diagnostico', '')}")
            st.markdown("**Causas probables**\n" + "\n".join(f"- {c}" for c in res.get("causas_probables", [])))
            st.markdown("**Acciones recomendadas**\n" + "\n".join(f"{i}. {a}" for i, a in
                                                                  enumerate(res.get("acciones", []), 1)))
            st.info(f"📢 Mensaje para el aula: {res.get('mensaje_aula', '')}")
            with st.expander("Ver datos enviados a la IA"):
                st.json(res["_estadisticas"])
        elif res:
            st.warning(res["error"])
    with der:
        st.subheader("Pregúntale a AulaSense")
        st.caption("Ej.: ¿Qué aula tiene peor ventilación ahora? ¿Puedo dar clase en el laboratorio?")
        historial = st.session_state.setdefault("chat", [])
        caja = st.container(height=380)
        for rol, txt in historial:
            caja.chat_message(rol).write(txt)
        if pregunta := st.chat_input("Escribe tu pregunta"):
            historial.append(("user", pregunta))
            caja.chat_message("user").write(pregunta)
            todo = db.lecturas_df(horas=horas)
            ctx = [ai.estadisticas_aula(g) for _, g in todo.groupby("aula")] if not todo.empty else []
            with caja.chat_message("assistant"), st.spinner("Pensando..."):
                resp, _ = ai.chat(pregunta, ctx)
                st.write(resp)
            historial.append(("assistant", resp))

# ---------------------------------------------------------------- alertas y reportes
with tab_alertas:
    a1, a2 = st.columns([1.3, 1])
    with a1:
        st.subheader("Últimas alertas")
        al = db.alertas_df(limit=40)
        if al.empty:
            st.caption("Sin alertas registradas.")
        else:
            al = al[["ts", "aula", "metrica", "nivel", "mensaje", "notificada"]]
            st.dataframe(al.style.map(lambda v: f"color:{COLORES.get(v, '')};font-weight:bold", subset=["nivel"]),
                         width="stretch", hide_index=True, height=420)
    with a2:
        st.subheader("Reportes del bot RPA")
        rep = db.reportes_df()
        if rep.empty:
            st.caption("Aún no hay reportes. Usa el botón de la barra lateral o espera al bot.")
        for _, r in rep.head(6).iterrows():
            ruta = config.REPORTS_DIR / r["archivo"]
            with st.expander(f"📄 {r['ts'].replace('T', ' ')}"):
                st.text(r["resumen"])
                if ruta.exists():
                    st.download_button("Descargar HTML", ruta.read_bytes(), file_name=r["archivo"],
                                       mime="text/html", key=f"dl{r['id']}")
