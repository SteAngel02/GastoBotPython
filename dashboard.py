import calendar
from datetime import datetime
from database import (
    actualizar_gastos_desde_df,
    eliminar_gasto_por_id,
    obtener_gastos_df,
    obtener_ultima_sincronizacion,
)
import pandas as pd
import plotly.express as px
import streamlit as st
from sync import ejecutar_sincronizacion

st.set_page_config(
    page_title="Control de Gastos Personal", page_icon="💸", layout="wide"
)

# ---------------------------------------------------------
# BARRA LATERAL (Sidebar): Controles, Filtros y Sincronización
# ---------------------------------------------------------
with st.sidebar:
  st.title("⚙️ Panel de Control")

  # Botón de sincronización manual con Telegram
  if st.button("🔄 Sincronizar Telegram", use_container_width=True):
    with st.spinner("Procesando cola de mensajes..."):
      ejecutar_sincronizacion()
    st.success("Sincronización finalizada")
    st.rerun()

  ultima_sync = obtener_ultima_sincronizacion()
  st.caption(f"Última sync: {ultima_sync if ultima_sync else 'Sin registros'}")
  st.divider()

  # Carga de datos base
  df_raw = obtener_gastos_df()

  if not df_raw.empty:
    # Selector de periodo
    df_raw["anio_mes"] = df_raw["fecha"].dt.strftime("%Y-%m")
    meses_disponibles = sorted(df_raw["anio_mes"].unique(), reverse=True)

    mes_seleccionado = st.selectbox(
        "📅 Selecciona el mes a consultar",
        options=["Todos"] + list(meses_disponibles),
        index=1 if len(meses_disponibles) > 0 else 0,
    )

    umbral_hormiga = st.slider(
        "🐜 Umbral de Gasto Hormiga (€)",
        min_value=1.0,
        max_value=10.0,
        value=5.0,
        step=0.5,
    )
  else:
    mes_seleccionado = "Todos"
    umbral_hormiga = 5.0

# ---------------------------------------------------------
# FILTRADO DE DATOS
# ---------------------------------------------------------
if df_raw.empty:
  st.info(
      "Tu base de datos está vacía. Envía un gasto por Telegram o ejecuta la"
      " sincronización."
  )
  st.stop()

if mes_seleccionado != "Todos":
  df = df_raw[df_raw["anio_mes"] == mes_seleccionado].copy()
else:
  df = df_raw.copy()

# ---------------------------------------------------------
# CABECERA: MÉTRICAS Y VELOCIDAD DE GASTO (Run-Rate)
# ---------------------------------------------------------
st.title("💸 Panel de Finanzas Personales")

total_gastado = df["importe"].sum()
df_hormiga = df[df["importe"] <= umbral_hormiga]
total_hormiga = df_hormiga["importe"].sum()
pct_hormiga = (total_hormiga / total_gastado * 100) if total_gastado > 0 else 0

# Proyección de gasto mensual si se selecciona un mes concreto
proyeccion_texto = "N/A"
if mes_seleccionado != "Todos":
  fecha_actual = datetime.now()
  anio_sel, mes_sel = map(int, mes_seleccionado.split("-"))
  dias_en_mes = calendar.monthrange(anio_sel, mes_sel)[1]

  if fecha_actual.year == anio_sel and fecha_actual.month == mes_sel:
    dia_actual = min(fecha_actual.day, dias_en_mes)
    run_rate = (total_gastado / dia_actual) * dias_en_mes
    proyeccion_texto = f"{run_rate:.2f} €"
  else:
    proyeccion_texto = f"{total_gastado:.2f} € (Mes cerrado)"

col1, col2, col3 = st.columns(3)
col1.metric("Total Gastado", f"{total_gastado:.2f} €")
col2.metric(
    f"Gasto Hormiga (≤ {umbral_hormiga:.1f} €)",
    f"{total_hormiga:.2f} €",
    delta=f"{pct_hormiga:.1f}% del total",
    delta_color="inverse",
)
col3.metric("Proyección Fin de Mes", proyeccion_texto)

st.divider()

# ---------------------------------------------------------
# FILA 1: TOP 3 AGUJEROS NEGROS DEL PERIODO
# ---------------------------------------------------------
st.subheader("🎯 Top 3 Agujeros Negros")
gastos_por_cat = (
    df.groupby("categoria")["importe"]
    .sum()
    .sort_values(ascending=False)
    .reset_index()
)

top3 = gastos_por_cat.head(3)
col_top1, col_top2, col_top3 = st.columns(3)
medallero = ["🥇 1º Puesto", "🥈 2º Puesto", "🥉 3º Puesto"]

cols = [col_top1, col_top2, col_top3]
for idx in range(3):
  with cols[idx]:
    if idx < len(top3):
      cat_nombre = top3.iloc[idx]["categoria"]
      cat_importe = top3.iloc[idx]["importe"]
      cat_pct = (cat_importe / total_gastado * 100) if total_gastado > 0 else 0
      st.metric(
          label=f"{medallero[idx]} - {cat_nombre}",
          value=f"{cat_importe:.2f} €",
          delta=f"{cat_pct:.1f}% del total",
          delta_color="off",
      )
    else:
      st.metric(label=f"{medallero[idx]}", value="---")

st.divider()

# ---------------------------------------------------------
# FILA 2: GRÁFICOS (Reparto Donut + Distribución Semanal)
# ---------------------------------------------------------
col_graf1, col_graf2 = st.columns(2)

with col_graf1:
  st.subheader("Distribución por Categorías")
  if not gastos_por_cat.empty:
    fig_donut = px.pie(
        gastos_por_cat,
        values="importe",
        names="categoria",
        hole=0.45,
        color_discrete_sequence=px.colors.qualitative.Safe,
    )
    fig_donut.update_traces(
        textposition="inside", textinfo="percent+label", showlegend=False
    )
    fig_donut.update_layout(margin=dict(t=10, b=10, l=10, r=10))
    st.plotly_chart(fig_donut, use_container_width=True)

with col_graf2:
  st.subheader("Gasto por Día de la Semana")
  dias_map = {
      0: "Lunes",
      1: "Martes",
      2: "Miércoles",
      3: "Jueves",
      4: "Viernes",
      5: "Sábado",
      6: "Domingo",
  }
  df["dia_semana_num"] = df["fecha"].dt.dayofweek
  df["dia_semana"] = df["dia_semana_num"].map(dias_map)

  orden_dias = [
      "Lunes",
      "Martes",
      "Miércoles",
      "Jueves",
      "Viernes",
      "Sábado",
      "Domingo",
  ]
  gastos_dia = (
      df.groupby("dia_semana")["importe"].sum().reindex(orden_dias).fillna(0)
  )

  fig_barras = px.bar(
      x=gastos_dia.index,
      y=gastos_dia.values,
      labels={"x": "Día", "y": "Gasto (€)"},
      color_discrete_sequence=["#4F46E5"],
  )
  fig_barras.update_layout(margin=dict(t=10, b=10, l=10, r=10))
  st.plotly_chart(fig_barras, use_container_width=True)

st.divider()

# ---------------------------------------------------------
# FILA 3: TABLA INTERACTIVA (Buscador, Edición y Descarga)
# ---------------------------------------------------------
st.subheader("📋 Registro de Movimientos")

buscador = st.text_input("🔍 Buscar por concepto o descripción...")
df_tabla = df.copy()

if buscador:
  filtro = df_tabla["concepto"].str.contains(
      buscador, case=False, na=False
  ) | df_tabla["descripcion"].str.contains(buscador, case=False, na=False)
  df_tabla = df_tabla[filtro]

# Formateo de fecha para edición limpia
df_tabla["fecha"] = df_tabla["fecha"].dt.strftime("%Y-%m-%d")

# Tabla editable con st.data_editor
df_editado = st.data_editor(
    df_tabla[
        ["id", "fecha", "concepto", "descripcion", "importe", "categoria"]
    ],
    disabled=["id"],
    use_container_width=True,
    num_rows="dynamic",
    key="editor_gastos",
)

col_guardar, col_descarga = st.columns([1, 1])

with col_guardar:
  if st.button("💾 Guardar Cambios Editados", use_container_width=True):
    actualizar_gastos_desde_df(df_editado)
    st.success("¡Base de datos actualizada con éxito!")
    st.rerun()

with col_descarga:
  csv_data = df_tabla.to_csv(index=False).encode("utf-8")
  st.download_button(
      label="📥 Exportar datos a CSV",
      data=csv_data,
      file_name=f"gastos_{mes_seleccionado}.csv",
      mime="text/csv",
      use_container_width=True,
  )