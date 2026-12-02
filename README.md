# 💸 GastoBot · Control de gastos por voz con Telegram e IA
 
Apunto mis gastos enviando un mensaje de texto o una **nota de voz a un bot de Telegram** («dos cafés a 1,50 y 35 euros de gasolina»). Después, **Gemini** extrae cada gasto con su importe y su categoría, los guarda en **SQLite** y los muestra en un **dashboard con Streamlit**.
 
![Python](https://img.shields.io/badge/Python-3776AB?style=flat&logo=python&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-FF4B4B?style=flat&logo=streamlit&logoColor=white)
![Gemini](https://img.shields.io/badge/Gemini%20API-8E75B2?style=flat&logo=googlegemini&logoColor=white)
![Telegram](https://img.shields.io/badge/Telegram%20Bot%20API-26A5E4?style=flat&logo=telegram&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-003B57?style=flat&logo=sqlite&logoColor=white)
![pandas](https://img.shields.io/badge/pandas-150458?style=flat&logo=pandas&logoColor=white)
 
<!-- Captura del dashboard aquí -->
 
## Qué hace
 
**Captura por Telegram**
- Acepta mensajes de texto y notas de voz.
- Solo procesa los mensajes de un usuario autorizado (whitelist por ID de Telegram).
**Extracción con IA (Gemini)**
- Detecta **varios gastos en un mismo mensaje**.
- Calcula importes a partir de cantidades: «dos cafés a 1,50» se apunta como 3,00 €.
- Entiende rectificaciones: en «15 euros… perdón, fueron 12», se queda con la cifra corregida.
- Clasifica cada gasto en una de siete categorías cerradas: Alimentación, Transporte, Vivienda y Servicios, Ocio y Entretenimiento, Salud y Cuidado, Formación u Otros.
**Dashboard**
- Total gastado y **proyección a fin de mes** según el ritmo de gasto actual.
- **Gasto hormiga**: cuánto suman los gastos pequeños, con un umbral ajustable.
- Las tres categorías en las que más se gasta, el reparto por categorías y el gasto por día de la semana.
- Tabla editable con buscador y exportación a CSV.
## Cómo funciona
 
```
Telegram (texto / voz)
        │  getUpdates
        ▼
botConsumer.py ──► ai_extractor.py ──► database.py ──► dashboard.py
 descarga los       Gemini + esquema     SQLite           Streamlit
 mensajes           Pydantic             (gastos.db)      + Plotly
        ▲                                     │
        └──── sync.py orquesta el proceso ────┘
```
 
### Decisiones de diseño
 
- **Salida estructurada:** a Gemini se le pasa un esquema de Pydantic (`GastoItem`), así que siempre devuelve un JSON válido con los campos esperados en lugar de texto libre.
- **Reintentos con espera exponencial** (Tenacity) ante errores de red o de la API.
- **Confirmación diferida:** un mensaje solo se marca como leído en Telegram después de guardarse en la base de datos. Si Gemini falla, el mensaje sigue en la cola y se procesa en la siguiente sincronización, así que no se pierde ningún gasto.
- **Idempotencia:** cada mensaje se guarda con su ID, por lo que procesarlo dos veces no duplica gastos.
- **Sin secretos en el código:** los tokens se leen de un `.env`, que está excluido del repositorio.
## Cómo ejecutarlo
 
### 1. Requisitos
 
- Python 3.10 o superior.
- Un bot de Telegram, que se crea con [@BotFather](https://t.me/BotFather) y te da el token.
- Una API key de Gemini, que se obtiene en [Google AI Studio](https://aistudio.google.com/apikey).
- Tu ID de usuario de Telegram, que te da, por ejemplo, [@userinfobot](https://t.me/userinfobot).
### 2. Instalación
 
```bash
git clone https://github.com/SteAngel02/GastoBotPython.git
cd GastoBotPython
python -m venv venv
source venv/bin/activate        # En Windows: venv\Scripts\activate
pip install -r requirements.txt
```
 
### 3. Configuración
 
Copia `.env.example` como `.env` y rellénalo:
 
```env
TELEGRAM_BOT_TOKEN="tu_token_del_bot"
GEMINI_API_KEY="tu_api_key_de_gemini"
TELEGRAM_ALLOWED_USER_ID=123456789
```
 
### 4. Uso
 
```bash
python database.py          # Crea la base de datos (incluye 3 gastos de ejemplo)
streamlit run dashboard.py  # Abre el dashboard en el navegador
```
 
Envía tus gastos al bot por Telegram y pulsa **«🔄 Sincronizar Telegram»** en el dashboard. También puedes sincronizar desde la terminal con `python sync.py`.
