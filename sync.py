from pathlib import Path
from ai_extractor import extraer_gastos
from botConsumer import confirmar_hasta_update, procesar_cola_telegram
from database import (
    audio_ya_procesado,
    insertar_gastos,
    obtener_ultima_sincronizacion,
    registrar_sincronizacion,
)


def ejecutar_sincronizacion():
  print("=" * 50)
  print("INICIANDO PROCESO DE SINCRONIZACIÓN DE GASTOS")
  print(f"Última sincronización previa: {obtener_ultima_sincronizacion()}")
  print("=" * 50)

  elementos = procesar_cola_telegram()

  if not elementos:
    print("\nNo hay elementos pendientes por procesar.")
    registrar_sincronizacion(gastos_procesados=0, estado="EXITO")
    return

  total_gastos_guardados = 0

  for elem in elementos:
    tipo = elem["tipo"]
    audio_id = elem["audio_id"]
    contenido = elem["contenido"]
    fecha_gasto = elem.get("fecha")
    update_id = elem["update_id"]

    print(f"\n[Procesando {tipo.upper()}] ID: {audio_id} (update_id: {update_id})")

    # Comprobación de idempotencia: evitar duplicados
    if audio_ya_procesado(audio_id):
      print(f" -> El elemento {audio_id} ya fue procesado antes. Saltando...")
      if tipo == "audio" and isinstance(contenido, Path) and contenido.exists():
        contenido.unlink()  # Borrar archivo local si ya existía
      confirmar_hasta_update(update_id)
      continue

    # 1. Extracción con Gemini (con reintentos Tenacity)
    print(" -> Consultando a Gemini...")
    gastos_extraidos = extraer_gastos(contenido, tipo=tipo)

    # Si la API falló de forma definitiva tras reintentos (devuelve None)
    if gastos_extraidos is None:
      print(f"\n[ERROR] Falló la extracción con IA para el elemento {audio_id}.")
      print("Interrumpiendo sincronización sin confirmar este mensaje en Telegram.")
      registrar_sincronizacion(
          gastos_procesados=total_gastos_guardados, estado="ERROR"
      )
      return

    # 2. Guardar en SQLite si se detectaron gastos
    if not gastos_extraidos:
      print(" -> No se detectaron gastos en este mensaje.")
    else:
      print(f" -> Gastos detectados: {len(gastos_extraidos)}")
      for g in gastos_extraidos:
        print(f"    * {g['concepto']}: {g['importe']}€ [{g['categoria']}]")

      insertados = insertar_gastos(
          gastos_extraidos, audio_id=audio_id, fecha_gasto=fecha_gasto
      )
      total_gastos_guardados += insertados

    # 3. Confirmación transaccional en Telegram (Ack diferido): SOLO después de guardar en BD
    confirmar_hasta_update(update_id)
    print(f" -> Mensaje {update_id} confirmado en Telegram.")

    # 4. Limpieza: si fue un audio, borrar el archivo .ogg temporal local
    if tipo == "audio" and isinstance(contenido, Path) and contenido.exists():
      contenido.unlink()
      print(" -> Archivo temporal de audio eliminado.")

  # 5. Registrar en sincronizaciones
  registrar_sincronizacion(
      gastos_procesados=total_gastos_guardados, estado="EXITO"
  )

  print("\n" + "=" * 50)
  print(
      f"SINCRONIZACIÓN COMPLETADA: {total_gastos_guardados} gasto(s) guardado(s)."
  )
  print("=" * 50)


if __name__ == "__main__":
  ejecutar_sincronizacion()