from datetime import datetime
import os
from pathlib import Path
from typing import Any, Dict, List, Optional
from dotenv import load_dotenv
import requests

load_dotenv()

TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
if not TOKEN:
  raise ValueError("No se encontró TELEGRAM_BOT_TOKEN en el archivo .env")

ALLOWED_USER_ID = os.getenv("TELEGRAM_ALLOWED_USER_ID")

BASE_URL = f"https://api.telegram.org/bot{TOKEN}"
FILE_URL = f"https://api.telegram.org/file/bot{TOKEN}"

TEMP_DIR = Path("temp_audio")
TEMP_DIR.mkdir(exist_ok=True)


def obtener_mensajes_pendientes() -> List[Dict]:
  """Descarga la lista de updates pendientes de Telegram."""
  url = f"{BASE_URL}/getUpdates"
  response = requests.get(url, timeout=10)
  datos = response.json()

  if not datos.get("ok"):
    print(
        f"Error al conectar con Telegram: {datos.get('description', 'Desconocido')}"
    )
    return []

  return datos.get("result", [])


def descargar_archivo_audio(file_id: str, nombre_destino: str) -> Optional[Path]:
  """Descarga el audio (.ogg/.mp3) en la carpeta local temp_audio."""
  res = requests.get(f"{BASE_URL}/getFile", params={"file_id": file_id})
  datos_archivo = res.json()

  if not datos_archivo.get("ok"):
    return None

  file_path = datos_archivo["result"]["file_path"]
  descarga_url = f"{FILE_URL}/{file_path}"
  audio_res = requests.get(descarga_url)

  destino = TEMP_DIR / nombre_destino
  with open(destino, "wb") as f:
    f.write(audio_res.content)

  return destino


def confirmar_hasta_update(update_id: int):
  """Avisa a Telegram con offset = update_id + 1 para vaciar/confirmar hasta ese mensaje."""
  url = f"{BASE_URL}/getUpdates"
  requests.get(url, params={"offset": update_id + 1}, timeout=10)


# Alias de compatibilidad
confirmar_mensajes_procesados = confirmar_hasta_update


def procesar_cola_telegram() -> List[Dict[str, Any]]:
  """Procesa tanto audios como mensajes de texto acumulados sin confirmar la cola automáticamente."""
  updates = obtener_mensajes_pendientes()

  if not updates:
    print("No hay mensajes pendientes en Telegram.")
    return []

  print(f"Se han encontrado {len(updates)} mensaje(s) nuevo(s).")
  elementos_recibidos = []
  max_update_id = 0

  for u in updates:
    update_id = u["update_id"]
    if update_id > max_update_id:
      max_update_id = update_id

    mensaje = u.get("message", {})
    remitente_id = str(mensaje.get("from", {}).get("id", ""))

    # Whitelist: ignorar si no eres tú
    if ALLOWED_USER_ID and remitente_id != str(ALLOWED_USER_ID):
      print(f"Mensaje ignorado de usuario no autorizado: {remitente_id}")
      continue

    fecha_msg = mensaje.get("date")
    fecha_formateada = (
        datetime.fromtimestamp(fecha_msg).strftime("%Y-%m-%d")
        if fecha_msg
        else None
    )

    # 1. Comprobar si es un audio o nota de voz
    voice = mensaje.get("voice") or mensaje.get("audio")
    if voice:
      file_id = voice["file_id"]
      unique_id = voice["file_unique_id"]
      extension = ".ogg" if "voice" in mensaje else ".mp3"
      nombre_archivo = f"{unique_id}{extension}"

      print(f"Descargando nota de voz [{unique_id}]...")
      ruta_local = descargar_archivo_audio(file_id, nombre_archivo)

      if ruta_local:
        elementos_recibidos.append({
            "tipo": "audio",
            "audio_id": unique_id,
            "contenido": ruta_local,  # Path al archivo local
            "fecha": fecha_formateada,
            "update_id": update_id,
        })
      continue

    # 2. Comprobar si es un mensaje de texto
    texto = mensaje.get("text")
    if texto:
      # Ignoramos comandos como /start
      if texto.startswith("/"):
        print(f"Comando ignorado: {texto}")
        continue

      print(f"Mensaje de texto detectado: '{texto[:30]}...'")
      elementos_recibidos.append({
          "tipo": "texto",
          "audio_id": f"text_{mensaje.get('message_id')}",  # ID sintético para evitar duplicados
          "contenido": texto,  # String con el mensaje
          "fecha": fecha_formateada,
          "update_id": update_id,
      })

  return elementos_recibidos


if __name__ == "__main__":
  print("Consultando servidor de Telegram...")
  items = procesar_cola_telegram()
  print(f"\nProceso finalizado. Total elementos listos: {len(items)}")
  for it in items:
    print(
        f" - [{it['tipo'].upper()}] ID: {it['audio_id']} -> {it['contenido']}"
    )