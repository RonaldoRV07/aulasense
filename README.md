# 🌿 AulaSense IA

**Monitoreo ambiental inteligente de aulas con IoT, IA generativa, RPA y CI/CD.**

Proyecto final · Herramientas de Desarrollo Profesional – TIC · UTP
Integrantes: Sebastian Ivan Barron Taipe · Ailynn Montenegro Arrasco · Ronaldo Rafael Vasquez

---

## Problema
En las aulas cerradas y llenas, el CO2 supera fácilmente los 1000 ppm, lo que provoca somnolencia, dolor de cabeza y menor
concentración. Nadie lo mide: docentes y coordinación no saben cuándo ventilar, y los reportes de mantenimiento se hacen a mano.

## Solución
AulaSense IA mide en tiempo real CO2, temperatura, humedad, ruido y ocupación de cada aula; muestra los datos en un dashboard,
usa **Gemini** para diagnosticar y recomendar acciones, y un **bot RPA** envía alertas y reportes automáticos.

| Eje temático (rúbrica) | Implementación |
|---|---|
| IoT | Simulador de sensores (ESP32 + SCD30/DHT22/micrófono) que publica por **MQTT** → colector → SQLite |
| IA generativa + Prompt Engineering | `aulasense/ai.py` + `prompts.py`: diagnóstico JSON, resumen ejecutivo y chat con **Gemini** (OpenAI opcional) |
| Automatización (RPA / bots) | `aulasense/reporter.py`: notifica alertas (Telegram/correo) y genera reportes HTML + CSV programados |
| CI/CD con contenedores | `Dockerfile`, `docker-compose.yml` (5 servicios) y **GitHub Actions** (lint, tests, prueba de humo del stack, publicación en GHCR) |
| Visualización / interfaz | Dashboard **Streamlit** con actualización cada 5 s |

## Arquitectura
```
[Simulador IoT] --MQTT--> [Mosquitto] --MQTT--> [Colector] --> [(SQLite)] <-- [Dashboard Streamlit] <--> [Gemini API]
                                                                   ^
                                                                   └-- [Bot RPA] --> Telegram / Correo / Reportes HTML+CSV
```

## Puesta en marcha

### Opción A – Docker (recomendada)
```bash
cp .env.example .env          # y pega tu GEMINI_API_KEY
docker compose up -d --build
```
Abre <http://localhost:8501>. Para ver los registros: `docker compose logs -f simulador colector bot`.

### Opción B – Sin Docker (Python 3.12)
```bash
pip install -r requirements-dev.txt
python -m aulasense.simulator --seed 8          # opcional: genera 8 h de historial
python -m aulasense.simulator --direct          # terminal 1: sensores escribiendo directo en la BD
streamlit run aulasense/dashboard.py            # terminal 2: dashboard
python -m aulasense.reporter                    # terminal 3: bot RPA
```
En Windows (PowerShell) define la clave con `$env:GEMINI_API_KEY="tu_clave"` antes de abrir el dashboard.

### Probar la conexión con Gemini
```bash
python -m aulasense.probar_ia     # muestra qué motor respondió y el tiempo de respuesta
```
Con Docker: `docker compose exec dashboard python -m aulasense.probar_ia`.

### Pruebas
```bash
ruff check .
pytest -v
```

## Configuración (`.env`)
| Variable | Descripción |
|---|---|
| `AI_PROVIDER` | `gemini` (por defecto), `openai` o `mock` (sin clave, respuestas de respaldo) |
| `GEMINI_API_KEY` / `GEMINI_MODEL` | Clave de Google AI Studio y modelo (`gemini-flash-latest`) |
| `SIM_INTERVAL_SEC` / `SIM_SPEED` | Frecuencia de envío y aceleración del tiempo simulado |
| `REPORT_INTERVAL_MIN` | Cada cuántos minutos el bot genera un reporte |
| `SMTP_*`, `REPORT_TO` | Correo para enviar reportes (opcional) |
| `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` | Alertas por Telegram (opcional) |

## Estructura
```
aulasense/
├── aulasense/
│   ├── config.py      # variables de entorno
│   ├── simulator.py   # sensores IoT simulados (MQTT)
│   ├── collector.py   # suscriptor MQTT, validación, alertas con histéresis
│   ├── rules.py       # umbrales e índice de confort
│   ├── db.py          # SQLite
│   ├── prompts.py     # prompt engineering
│   ├── ai.py          # Gemini / OpenAI / mock
│   ├── reporter.py    # bot RPA (alertas + reportes)
│   └── dashboard.py   # interfaz Streamlit
├── tests/             # pytest (unitarias + integración)
├── mosquitto/         # configuración del broker
├── .github/workflows/ci-cd.yml
├── Dockerfile
└── docker-compose.yml
```

## CI/CD
Cada `push` a `main` ejecuta en GitHub Actions:
1. **pruebas**: `ruff` + `pytest` (incluye una prueba de integración simulador → colector → IA → bot).
2. **contenedores**: construye la imagen, levanta los 5 servicios con Docker Compose y verifica que el dashboard responda y que lleguen lecturas por MQTT.
3. **publicar**: publica la imagen en `ghcr.io/<usuario>/aulasense` con las etiquetas `latest` y el hash del commit.
