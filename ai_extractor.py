import json
import os
from pathlib import Path
from typing import Any, Dict, List, Optional, Union
from dotenv import load_dotenv
from google import genai
from google.genai import errors, types
import httpx
from pydantic import BaseModel, Field
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

load_dotenv()

api_key = os.getenv("GEMINI_API_KEY")
if not api_key:
  raise ValueError("No se encontró GEMINI_API_KEY en el archivo .env")

client = genai.Client(api_key=api_key)


# Definición del esquema con Pydantic
class GastoItem(BaseModel):
  concepto: str = Field(
      description="Nombre o resumen corto del producto o servicio adquirido."
  )
  descripcion: Optional[str] = Field(
      default=None,
      description="Detalles adicionales, contexto o notas extra mencionadas.",
  )
  importe: float = Field(
      description="Cantidad numérica gastada en decimales, calculando multiplicaciones si aplica."
  )
  categoria: str = Field(
      description=(
          "Categoría asignada: Alimentación, Transporte, Vivienda y Servicios,"
          " Ocio y Entretenimiento, Salud y Cuidado, Formación, Otros."
      )
  )


SYSTEM_PROMPT = """
Eres un asistente contable de alta precisión. Tu tarea es extraer y normalizar gastos a partir de mensajes de voz o texto.

Reglas:
1. Extrae cada gasto individual identificable.
2. Calcula importes si se mencionan cantidades (ej. dos cafés a 1.50 -> 3.00).
3. Si el usuario rectifica ("15 euros... perdón, fueron 12"), usa la cifra final corregida.
4. Categorías permitidas de forma cerrada:
   - "Alimentación"
   - "Transporte"
   - "Vivienda y Servicios"
   - "Ocio y Entretenimiento"
   - "Salud y Cuidado"
   - "Formación"
   - "Otros"
5. Si no detectas ningún gasto, devuelve una lista vacía.
"""

REINTENTAR_EXCEPCIONES = (
    errors.APIError,
    httpx.RequestError,
    ConnectionError,
    TimeoutError,
)


@retry(
    stop=stop_after_attempt(4),
    wait=wait_exponential(multiplier=1, min=2, max=10),
    retry=retry_if_exception_type(REINTENTAR_EXCEPCIONES),
    reraise=True,
)
def _llamar_gemini_con_reintentos(partes_prompt: list) -> str:
  """Llama a la API de Gemini aplicando reintentos exponenciales ante fallos transitorios."""
  response = client.models.generate_content(
      model="gemini-3.5-flash-lite", #gemini-3.5-flash-lite
      contents=partes_prompt,
      config=types.GenerateContentConfig(
          system_instruction=SYSTEM_PROMPT,
          response_mime_type="application/json",
          response_schema=list[GastoItem],
          temperature=0.1,
      ),
  )
  return response.text


def extraer_gastos(
    contenido: Union[str, Path], tipo: str = "texto"
) -> Optional[List[Dict[str, Any]]]:
  """Envía el texto o el audio a Gemini y retorna la lista de gastos estructurados.

  Retorna:
      - List[Dict[str, Any]]: Lista con los gastos detectados (o [] si no contiene gastos).
      - None: Si la API o el procesamiento fallan definitivamente tras los reintentos.
  """
  partes_prompt = []

  if tipo == "texto":
    partes_prompt.append(str(contenido))
  elif tipo == "audio":
    ruta_audio = Path(contenido)
    if not ruta_audio.exists():
      print(f"Error: No existe el archivo de audio en {ruta_audio}")
      return None

    try:
      # Subir el archivo de audio usando la API de Gemini
      archivo_subido = client.files.upload(file=ruta_audio)
      partes_prompt.append(archivo_subido)
      partes_prompt.append("Extrae los gastos mencionados en esta nota de voz.")
    except Exception as e:
      print(f"Error al subir audio a Gemini: {e}")
      return None
  else:
    raise ValueError(f"Tipo no soportado: {tipo}")

  try:
    texto_respuesta = _llamar_gemini_con_reintentos(partes_prompt)
    datos = json.loads(texto_respuesta)
    return datos
  except Exception as e:
    print(f"Error definitivo al procesar con Gemini tras reintentos: {e}")
    return None


if __name__ == "__main__":
  # Prueba rápida con texto
  texto_test = "Apunta 14.50 en la farmacia comprando ibuprofeno y 35 euros de gasolina"
  print(f"Probando extracción con texto: '{texto_test}'")
  resultado = extraer_gastos(texto_test, tipo="texto")
  print("Resultado:")
  print(resultado)