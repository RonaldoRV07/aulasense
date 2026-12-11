# Guion del video de demostración – AulaSense IA (máx. 5 min)

**Grabación:** OBS Studio o Win + Alt + R. Pantalla completa a 1080p, con micrófono.
**Antes de grabar:** `docker compose up -d --build`, el `.env` con `GEMINI_API_KEY` configurada,
el dashboard abierto en http://localhost:8501 y el repositorio de GitHub abierto en otra pestaña.

| Tiempo | Quién | Pantalla | Qué decir |
|---|---|---|---|
| 0:00 – 0:25 | Ronaldo | Diapositiva de portada | Presentación del grupo y del proyecto: “AulaSense IA mide el aire de las aulas, la IA lo explica y un bot avisa”. |
| 0:25 – 0:55 | Sebastian | Diapositiva del problema | En un aula llena y cerrada el CO2 pasa de 1000 ppm; nadie lo mide. Objetivo: medir, entender y actuar a tiempo. |
| 0:55 – 1:25 | Ailynn | Diapositiva de arquitectura | Cinco servicios en Docker: simulador IoT → MQTT → colector → SQLite → dashboard + IA, y el bot RPA. |
| 1:25 – 1:50 | Ronaldo | Terminal: `docker compose ps` y `docker compose logs -f simulador colector` | “Con un solo comando levantamos todo. Aquí se ven las lecturas llegando por MQTT.” |
| 1:50 – 2:40 | Ailynn | Dashboard → Monitoreo en vivo | Tarjetas de color por aula, el CO2 sube con la ocupación, elegir Laboratorio B-105. |
| 2:40 – 3:30 | Ailynn | Dashboard → Asistente IA | Pulsar **Analizar con IA** (debe decir motor: `gemini`). Leer el nivel de riesgo y 2 acciones. Preguntar en el chat: “¿Qué aula tiene peor ventilación ahora?”. Mencionar las técnicas de prompt. |
| 3:30 – 4:00 | Ronaldo | Botón **Ejecutar bot de reportes ahora** → pestaña Alertas y reportes → abrir el HTML | El bot notifica alertas y genera el reporte con resumen IA (y Telegram si está configurado). |
| 4:00 – 4:35 | Ronaldo | GitHub → pestaña **Actions** con el pipeline en verde | Pruebas (ruff + 9 pytest) → prueba de humo con Docker Compose → publicación de la imagen en GHCR. |
| 4:35 – 5:00 | Sebastian | Diapositiva de resultados y cierre | Objetivos cumplidos, 211 → 79 alertas gracias a la histéresis y próximos pasos (sensor ESP32 real). |

## Consejos
- Ensayen una vez con cronómetro; si se pasan, recorten la parte de la terminal.
- Si Gemini tarda o falla en la grabación, el dashboard sigue funcionando en modo de respaldo, pero en el video debe verse `gemini` para evidenciar la API.
- Suban el video a YouTube (no listado) o Google Drive y pongan el enlace en el informe.
