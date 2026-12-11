"""Configuración central leída de variables de entorno (archivo .env en Docker)."""
import os
from pathlib import Path

DATA_DIR = Path(os.getenv("DATA_DIR", Path(__file__).resolve().parent.parent / "data"))
DB_PATH = Path(os.getenv("DB_PATH", DATA_DIR / "aulasense.db"))
REPORTS_DIR = Path(os.getenv("REPORTS_DIR", DATA_DIR / "reports"))

MQTT_HOST = os.getenv("MQTT_HOST", "localhost")
MQTT_PORT = int(os.getenv("MQTT_PORT", "1883"))
MQTT_TOPIC_BASE = os.getenv("MQTT_TOPIC_BASE", "aulasense")

SIM_INTERVAL_SEC = float(os.getenv("SIM_INTERVAL_SEC", "3"))
SIM_SPEED = float(os.getenv("SIM_SPEED", "60"))

AI_PROVIDER = os.getenv("AI_PROVIDER", "gemini").lower()
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash")
GEMINI_THINKING_LOW = os.getenv("GEMINI_THINKING_LOW", "1") == "1"
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

REPORT_INTERVAL_MIN = float(os.getenv("REPORT_INTERVAL_MIN", "10"))
SMTP_HOST = os.getenv("SMTP_HOST", "")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USER = os.getenv("SMTP_USER", "")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
REPORT_TO = os.getenv("REPORT_TO", "")
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "")

# Aulas monitoreadas: id -> (nombre, aforo)
AULAS = {
    "A-301": ("Aula A-301", 40),
    "A-302": ("Aula A-302", 35),
    "LAB-B105": ("Laboratorio B-105", 30),
}
