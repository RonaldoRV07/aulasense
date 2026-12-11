"""Persistencia en SQLite (volumen compartido entre contenedores)."""
from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta

import pandas as pd

from . import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS lecturas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT NOT NULL,
    aula TEXT NOT NULL,
    temperatura REAL, humedad REAL, co2 REAL, ruido REAL,
    ocupacion INTEGER, confort INTEGER
);
CREATE INDEX IF NOT EXISTS idx_lecturas_aula_ts ON lecturas(aula, ts);
CREATE TABLE IF NOT EXISTS alertas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT NOT NULL,
    aula TEXT NOT NULL,
    metrica TEXT NOT NULL,
    nivel TEXT NOT NULL,
    mensaje TEXT NOT NULL,
    notificada INTEGER DEFAULT 0
);
CREATE TABLE IF NOT EXISTS reportes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT NOT NULL,
    archivo TEXT NOT NULL,
    resumen TEXT
);
"""


@contextmanager
def conectar(path=None):
    path = path or config.DB_PATH
    config.DATA_DIR.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path, timeout=10)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA journal_mode=WAL")
    try:
        yield con
        con.commit()
    finally:
        con.close()


def init_db(path=None):
    with conectar(path) as con:
        con.executescript(SCHEMA)


def insertar_lectura(lec: dict, path=None):
    with conectar(path) as con:
        con.execute(
            "INSERT INTO lecturas(ts,aula,temperatura,humedad,co2,ruido,ocupacion,confort)"
            " VALUES(:ts,:aula,:temperatura,:humedad,:co2,:ruido,:ocupacion,:confort)",
            lec,
        )


def insertar_alerta(ts, aula, metrica, nivel, mensaje, path=None):
    with conectar(path) as con:
        con.execute(
            "INSERT INTO alertas(ts,aula,metrica,nivel,mensaje) VALUES(?,?,?,?,?)",
            (ts, aula, metrica, nivel, mensaje),
        )


def ultimo_nivel(aula, metrica, path=None) -> str:
    """Último nivel registrado para (aula, métrica); 'OK' si no hay alertas."""
    with conectar(path) as con:
        row = con.execute(
            "SELECT nivel FROM alertas WHERE aula=? AND metrica=? ORDER BY id DESC LIMIT 1",
            (aula, metrica),
        ).fetchone()
    return row["nivel"] if row else "OK"


def lecturas_df(aula=None, horas=6, path=None) -> pd.DataFrame:
    """Lecturas de las últimas `horas` (relativas a la lectura más reciente)."""
    with conectar(path) as con:
        last = con.execute("SELECT MAX(ts) AS m FROM lecturas").fetchone()["m"]
        if not last:
            return pd.DataFrame()
        desde = (datetime.fromisoformat(last) - timedelta(hours=horas)).isoformat(timespec="seconds")
        q, params = "SELECT * FROM lecturas WHERE ts >= ?", [desde]
        if aula:
            q += " AND aula = ?"
            params.append(aula)
        df = pd.read_sql_query(q + " ORDER BY ts", con, params=params)
    df["ts"] = pd.to_datetime(df["ts"])
    return df


def alertas_df(limit=50, solo_pendientes=False, path=None) -> pd.DataFrame:
    q = "SELECT * FROM alertas"
    if solo_pendientes:
        q += " WHERE notificada = 0 AND nivel != 'OK'"
    with conectar(path) as con:
        return pd.read_sql_query(q + f" ORDER BY id DESC LIMIT {int(limit)}", con)


def marcar_notificadas(ids, path=None):
    with conectar(path) as con:
        con.executemany("UPDATE alertas SET notificada=1 WHERE id=?", [(int(i),) for i in ids])


def registrar_reporte(ts, archivo, resumen, path=None):
    with conectar(path) as con:
        con.execute("INSERT INTO reportes(ts,archivo,resumen) VALUES(?,?,?)", (ts, archivo, resumen))


def reportes_df(path=None) -> pd.DataFrame:
    with conectar(path) as con:
        return pd.read_sql_query("SELECT * FROM reportes ORDER BY id DESC LIMIT 20", con)
