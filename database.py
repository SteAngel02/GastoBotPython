import sqlite3
import pandas as pd
from datetime import datetime
from typing import Any, Dict, List, Optional

DB_NAME = "gastos.db"

def get_connection() -> sqlite3.Connection:
  """Crea o abre la conexión con SQLite en modo diccionario."""
  conn = sqlite3.connect(DB_NAME)
  conn.row_factory = sqlite3.Row
  return conn


def init_db():
  """Inicializa el esquema creando las tablas con los nuevos atributos."""
  conn = get_connection()
  cursor = conn.cursor()

  cursor.execute("""
        CREATE TABLE IF NOT EXISTS gastos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            fecha TEXT NOT NULL,
            concepto TEXT NOT NULL,
            descripcion TEXT,
            importe REAL NOT NULL,
            categoria TEXT NOT NULL,
            audio_id TEXT,
            created_at TEXT NOT NULL
        )
    """)

  cursor.execute("""
        CREATE TABLE IF NOT EXISTS sincronizaciones (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            fecha_hora TEXT NOT NULL,
            gastos_procesados INTEGER NOT NULL,
            estado TEXT DEFAULT 'EXITO'
        )
    """)

  conn.commit()
  conn.close()


def insertar_gastos(
    gastos: List[Dict[str, Any]],
    audio_id: Optional[str] = None,
    fecha_gasto: Optional[str] = None,
) -> int:
  """Inserta los gastos extraídos vinculándolos a su audio_id y descripción."""
  if not gastos:
    return 0

  if fecha_gasto is None:
    fecha_gasto = datetime.now().strftime("%Y-%m-%d")

  timestamp_creacion = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

  conn = get_connection()
  cursor = conn.cursor()

  filas = [
      (
          fecha_gasto,
          item["concepto"],
          item.get("descripcion"),  # None si no viene en el JSON
          float(item["importe"]),
          item["categoria"],
          audio_id,
          timestamp_creacion,
      )
      for item in gastos
  ]

  cursor.executemany(
      """
        INSERT INTO gastos (fecha, concepto, descripcion, importe, categoria, audio_id, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """,
      filas,
  )

  conn.commit()
  total = cursor.rowcount
  conn.close()
  return total


def registrar_sincronizacion(gastos_procesados: int, estado: str = "EXITO"):
  """Registra el resultado de la sesión de procesamiento."""
  conn = get_connection()
  cursor = conn.cursor()
  ahora = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

  cursor.execute(
      """
        INSERT INTO sincronizaciones (fecha_hora, gastos_procesados, estado)
        VALUES (?, ?, ?)
    """,
      (ahora, gastos_procesados, estado),
  )

  conn.commit()
  conn.close()


def audio_ya_procesado(audio_id: str) -> bool:
  """Comprueba si un archivo de audio de Telegram ya fue procesado antes."""
  if not audio_id:
    return False
  conn = get_connection()
  cursor = conn.cursor()
  cursor.execute(
      "SELECT 1 FROM gastos WHERE audio_id = ? LIMIT 1", (audio_id,)
  )
  existe = cursor.fetchone() is not None
  conn.close()
  return existe


def obtener_todos_los_gastos() -> List[Dict[str, Any]]:
  """Retorna todos los registros ordenados del más reciente al más antiguo."""
  conn = get_connection()
  cursor = conn.cursor()
  cursor.execute("SELECT * FROM gastos ORDER BY id DESC")
  filas = [dict(row) for row in cursor.fetchall()]
  conn.close()
  return filas


def obtener_ultima_sincronizacion() -> str:
  """Retorna el timestamp del último proceso ejecutado con éxito."""
  conn = get_connection()
  cursor = conn.cursor()
  cursor.execute("""
        SELECT fecha_hora FROM sincronizaciones 
        WHERE estado = 'EXITO' 
        ORDER BY id DESC LIMIT 1
    """)
  resultado = cursor.fetchone()
  conn.close()
  return resultado["fecha_hora"] if resultado else "Nunca"


def obtener_gastos_df() -> pd.DataFrame:
  """Devuelve todos los gastos en un DataFrame de pandas."""
  with sqlite3.connect("gastos.db") as conn:
    df = pd.read_sql_query(
        "SELECT id, fecha, concepto, descripcion, importe, categoria FROM"
        " gastos ORDER BY fecha DESC, id DESC",
        conn,
    )
  if not df.empty:
    df["fecha"] = pd.to_datetime(df["fecha"])
  return df


def actualizar_gastos_desde_df(df_actualizado: pd.DataFrame):
  """Actualiza la base de datos con los cambios hechos en el data_editor."""
  with sqlite3.connect("gastos.db") as conn:
    cursor = conn.cursor()
    for _, fila in df_actualizado.iterrows():
      cursor.execute(
          """
                UPDATE gastos 
                SET fecha = ?, concepto = ?, descripcion = ?, importe = ?, categoria = ?
                WHERE id = ?
            """,
          (
              fila["fecha"].strftime("%Y-%m-%d")
              if hasattr(fila["fecha"], "strftime")
              else str(fila["fecha"]),
              fila["concepto"],
              fila["descripcion"],
              float(fila["importe"]),
              fila["categoria"],
              int(fila["id"]),
          ),
      )
    conn.commit()


def eliminar_gasto_por_id(gasto_id: int):
  """Elimina un gasto por su ID primario."""
  with sqlite3.connect("gastos.db") as conn:
    cursor = conn.cursor()
    cursor.execute("DELETE FROM gastos WHERE id = ?", (gasto_id,))
    conn.commit()


if __name__ == "__main__":
    print("Inicializando base de datos...")
    init_db()

    ejemplo_gastos = [
        {"concepto": "Cine", "descripcion": "Entrada cine tarde", "importe": 5.0, "categoria": "Ocio y Entretenimiento"},
        {"concepto": "Videojuego", "descripcion": "Oferta Steam", "importe": 3.5, "categoria": "Ocio y Entretenimiento"},
        {"concepto": "Curso", "descripcion": "Suscripción formación", "importe": 50.0, "categoria": "Formación"}
    ]

    total = insertar_gastos(ejemplo_gastos, audio_id="audio_test_123")
    registrar_sincronizacion(gastos_procesados=total, estado="EXITO")

    print(f"Éxito: Se han insertado {total} gastos de prueba.")
    print(f"Última sincronización: {obtener_ultima_sincronizacion()}")
    print("Gastos registrados:")
    for g in obtener_todos_los_gastos():
        print(f" - {g['fecha']} | {g['concepto']}: {g['importe']}€ ({g['categoria']})")
