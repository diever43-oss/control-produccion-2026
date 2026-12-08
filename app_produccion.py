st.set_page_config(page_title="Control de Producción 2026", page_icon="🏭", layout="wide")

SHEET_ID = "1etfiwJEhtA_jyx0Jn7L7nvl4NJYpfrWERMxsX69Vd1I"

@st.cache_data(ttl=60)  # Se actualiza cada 60 segundos automáticamente
def cargar_datos(sheet_id):
    url_act = f"https://docs.google.com/spreadsheets/d/{sheet_id}/gviz/tq?tqx=out:csv&sheet=Actividades"
    url_tur = f"https://docs.google.com/spreadsheets/d/{sheet_id}/gviz/tq?tqx=out:csv&sheet=Turnos"
    
    df_act = pd.read_csv(url_act)
    df_tur = pd.read_csv(url_tur)
    
    # Limpiar posibles filas vacías o de totales
    df_act = df_act[df_act['Fecha'].notna() & (df_act['ID_Act'].astype(str).str.upper() != 'TOTAL')].copy()
    df_tur = df_tur[df_tur['Fecha'].notna() & (df_tur['Fecha'].astype(str).str.upper() != 'TOTAL')].copy()
    
    # Convertir tipos de datos (manejando comas decimales de formato regional)
    df_act['Fecha'] = pd.to_datetime(df_act['Fecha'])
    df_act['Cantidad'] = pd.to_numeric(df_act['Cantidad'], errors='coerce').fillna(0)
    df_act['Duracion_Horas'] = pd.to_numeric(
        df_act['Duracion_Horas'].astype(str).str.replace(',', '.'), errors='coerce'
    ).fillna(0)
    
    df_tur['Fecha'] = pd.to_datetime(df_tur['Fecha'])
    df_tur['Total_Trabajado'] = pd.to_numeric(
        df_tur['Total_Trabajado'].astype(str).str.replace(',', '.'), errors='coerce'
    ).fillna(0)
    df_tur['Horas_Extra'] = pd.to_numeric(
        df_tur['Horas_Extra'].astype(str).str.replace(',', '.'), errors='coerce'
    ).fillna(0)
    
    return df_act, df_tur

st.title("🏭 Tablero de Control de Producción y Tiempos - 2026")

try:
    df_act, df_tur = cargar_datos(SHEET_ID)
except Exception as e:
    st.error(
        "No se pudo conectar con Google Sheets. Verifica que en 'Compartir' esté activo "
        "'Cualquier persona con el enlace (Lector)'. Detalle técnico: " + str(e)
    )
    st.stop()

# ==========================================
# 2. FILTROS EN BARRA LATERAL
# ==========================================
st.sidebar.header("🔍 Filtros de Consulta")
if st.sidebar.button("🔄 Actualizar datos ahora"):
    st.cache_data.clear()
    st.rerun()

fecha_min = df_act['Fecha'].min().date()
fecha_max = df_act['Fecha'].max().date()
rango_fechas = st.sidebar.date_input(
    "Rango de fechas", [fecha_min, fecha_max], min_value=fecha_min, max_value=fecha_max
)

procesos_disp = sorted(df_act['Proceso'].dropna().unique().tolist())
procesos_sel = st.sidebar.multiselect("Procesos", procesos_disp, default=procesos_disp)

# Aplicar filtros
if len(rango_fechas) == 2:
    f_ini, f_fin = pd.to_datetime(rango_fechas[0]), pd.to_datetime(rango_fechas[1])
    df_act_f = df_act[(df_act['Fecha'] >= f_ini) & (df_act['Fecha'] <= f_fin) & (df_act['Proceso'].isin(procesos_sel))]
    df_tur_f = df_tur[(df_tur['Fecha'] >= f_ini) & (df_tur['Fecha'] <= f_fin)]
else:
    df_act_f = df_act[df_act['Proceso'].isin(procesos_sel)]
    df_tur_f = df_tur

# ==========================================
# 3. INDICADORES CLAVE (KPIs)
# ==========================================
col1, col2, col3, col4 = st.columns(4)
col1.metric("⏱️ Horas en Actividades", f"{df_act_f['Duracion_Horas'].sum():,.2f} h")
col2.metric("📦 Unidades Producidas", f"{int(df_act_f['Cantidad'].sum()):,}")
col3.metric("🗓️ Días Trabajados", f"{len(df_tur_f)} días")
col4.metric("⚡ Horas Extra Acumuladas", f"{df_tur_f['Horas_Extra'].sum():,.2f} h")

st.divider()

# ==========================================
# 4. GRÁFICOS INTERACTIVOS
# ==========================================
c_izq, c_der = st.columns(2)

with c_izq:
    st.subheader("Distribución de Horas por Proceso")
    res_proc = (
        df_act_f.groupby('Proceso', as_index=False)['Duracion_Horas']
        .sum()
        .sort_values('Duracion_Horas', ascending=True)
    )
    fig_proc = px.bar(
        res_proc, x='Duracion_Horas', y='Proceso', orientation='h', text_auto='.1f', color='Proceso'
    )
    fig_proc.update_layout(showlegend=False, xaxis_title="Horas", yaxis_title="")
    st.plotly_chart(fig_proc, use_container_width=True)

with c_der:
    st.subheader("Top Actividades por Unidades Producidas")
    prod_act = (
        df_act_f[df_act_f['Cantidad'] > 0]
        .groupby('Actividad', as_index=False)['Cantidad']
        .sum()
        .sort_values('Cantidad', ascending=False)
        .head(10)
    )
    if not prod_act.empty:
        fig_prod = px.bar(
            prod_act, x='Actividad', y='Cantidad', text_auto=True, color_discrete_sequence=['#1E3A5F']
        )
        fig_prod.update_layout(xaxis_title="", yaxis_title="Unidades")
        st.plotly_chart(fig_prod, use_container_width=True)
    else:
        st.info("No hay registros con cantidad > 0 en el filtro seleccionado.")

st.subheader("Evolución Diaria de Turnos y Horas Extra")
fig_tur = px.bar(
    df_tur_f,
    x='Fecha',
    y=['Total_Trabajado', 'Horas_Extra'],
    barmode='group',
    labels={'value': 'Horas', 'variable': 'Concepto'}
)
st.plotly_chart(fig_tur, use_container_width=True)

# ==========================================
# 5. TABLA DETALLADA Y EXPORTACIÓN A EXCEL
# ==========================================
st.subheader("📋 Detalle de Registros Filtrados")
st.dataframe(
    df_act_f.sort_values(['Fecha', 'Hora_Inicio'], ascending=[False, True]),
    use_container_width=True
)

buffer = BytesIO()
with pd.ExcelWriter(buffer, engine='openpyxl') as writer:
    df_act_f.to_excel(writer, sheet_name='Actividades_Filtradas', index=False)
    df_tur_f.to_excel(writer, sheet_name='Turnos_Filtrados', index=False)

st.download_button(
    label="📥 Descargar Reporte en Excel (.xlsx)",
    data=buffer.getvalue(),
    file_name="Reporte_Produccion_Filtrado.xlsx",
    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
)
pip install streamlit pandas plotly openpyxl
streamlit run app_produccion.py
