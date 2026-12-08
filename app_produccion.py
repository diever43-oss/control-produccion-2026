import streamlit as st
import pandas as pd
import plotly.express as px
from io import BytesIO

# ==========================================
# 1. CONFIGURACIÓN Y CONEXIÓN A GOOGLE SHEETS
# ==========================================
st.set_page_config(page_title="Control de Producción 2026", page_icon="🏭", layout="wide")

SHEET_ID = "1etfiwJEhtA_jyx0Jn7L7nvl4NJYpfrWERMxsX69Vd1I"

@st.cache_data(ttl=60)
def cargar_datos(sheet_id):
    url_act = f"https://docs.google.com/spreadsheets/d/{sheet_id}/gviz/tq?tqx=out:csv&sheet=Actividades"
    url_tur = f"https://docs.google.com/spreadsheets/d/{sheet_id}/gviz/tq?tqx=out:csv&sheet=Turnos"
    
    df_act = pd.read_csv(url_act)
    df_tur = pd.read_csv(url_tur)
    
    df_act = df_act[df_act['Fecha'].notna() & (df_act['ID_Act'].astype(str).str.upper() != 'TOTAL')].copy()
    df_tur = df_tur[df_tur['Fecha'].notna() & (df_tur['Fecha'].astype(str).str.upper() != 'TOTAL')].copy()
    
    df_act['Fecha'] = pd.to_datetime(df_act['Fecha'])
    df_act['Cantidad'] = pd.to_numeric(df_act['Cantidad'], errors='coerce').fillna(0).astype(int)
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
    
    # Columna de Semana ISO (Ej. 2026-S14)
    df_act['Semana'] = (
        df_act['Fecha'].dt.isocalendar().year.astype(str)
        + "-S"
        + df_act['Fecha'].dt.isocalendar().week.astype(str).str.zfill(2)
    )
    df_tur['Semana'] = (
        df_tur['Fecha'].dt.isocalendar().year.astype(str)
        + "-S"
        + df_tur['Fecha'].dt.isocalendar().week.astype(str).str.zfill(2)
    )
    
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
# 4. PESTAÑAS DE ANÁLISIS
# ==========================================
tab1, tab2 = st.tabs(["📊 Operación y Rendimiento", "📅 Reporte Semanal Detallado"])

with tab1:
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

    st.subheader("🚀 Rendimiento de Producción (Unidades por Hora)")
    df_rend = df_act_f[(df_act_f['Cantidad'] > 0) & (df_act_f['Duracion_Horas'] > 0)].copy()
    if not df_rend.empty:
        rend_res = (
            df_rend.groupby(['Proceso', 'Actividad'], as_index=False)
            .agg(Unidades_Totales=('Cantidad', 'sum'), Horas_Invertidas=('Duracion_Horas', 'sum'))
        )
        rend_res['Unid_por_Hora'] = (rend_res['Unidades_Totales'] / rend_res['Horas_Invertidas']).round(1)
        rend_res = rend_res.sort_values('Unid_por_Hora', ascending=True)

        c_r1, c_r2 = st.columns([3, 2])
        with c_r1:
            fig_rend = px.bar(
                rend_res,
                x='Unid_por_Hora',
                y='Actividad',
                color='Proceso',
                orientation='h',
                text_auto='.1f',
                labels={'Unid_por_Hora': 'Unidades / Hora', 'Actividad': ''}
            )
            st.plotly_chart(fig_rend, use_container_width=True)
        with c_r2:
            st.dataframe(
                rend_res.sort_values('Unid_por_Hora', ascending=False),
                use_container_width=True,
                hide_index=True
            )
    else:
        st.info("No hay actividades con unidades y duración válidas para calcular rendimiento en este filtro.")

    st.subheader("Evolución Diaria de Turnos y Horas Extra")
    fig_tur = px.bar(
        df_tur_f,
        x='Fecha',
        y=['Total_Trabajado', 'Horas_Extra'],
        barmode='group',
        labels={'value': 'Horas', 'variable': 'Concepto'}
    )
    st.plotly_chart(fig_tur, use_container_width=True)

with tab2:
    st.subheader("📅 Consolidado General por Semana")
    sem_act = df_act_f.groupby('Semana', as_index=False).agg(
        Horas_Actividades=('Duracion_Horas', 'sum'),
        Unidades=('Cantidad', 'sum'),
        Registros=('ID_Act', 'count')
    )
    sem_tur = df_tur_f.groupby('Semana', as_index=False).agg(
        Dias_Laborados=('Fecha', 'count'),
        Horas_Turno=('Total_Trabajado', 'sum'),
        Horas_Extra=('Horas_Extra', 'sum')
    )
    resumen_sem = pd.merge(sem_tur, sem_act, on='Semana', how='outer').fillna(0).sort_values('Semana')
    resumen_sem['Brecha_Horas'] = (resumen_sem['Horas_Actividades'] - resumen_sem['Horas_Turno']).round(2)

    fig_sem = px.bar(
        resumen_sem,
        x='Semana',
        y=['Horas_Turno', 'Horas_Actividades', 'Horas_Extra'],
        barmode='group',
        text_auto='.1f',
        labels={'value': 'Horas', 'variable': 'Métrica'}
    )
    st.plotly_chart(fig_sem, use_container_width=True)
    st.dataframe(resumen_sem, use_container_width=True, hide_index=True)

    st.divider()
    st.subheader("📝 Todas las Actividades Realizadas en la Semana")

    semanas_disp = sorted(df_act_f['Semana'].dropna().unique().tolist(), reverse=True)
    if semanas_disp:
        semana_sel = st.selectbox(
            "Selecciona la semana que deseas consultar:",
            options=["Todas las semanas"] + semanas_disp,
            index=1 if len(semanas_disp) > 0 else 0
        )

        if semana_sel == "Todas las semanas":
            df_sem_det = df_act_f.copy()
        else:
            df_sem_det = df_act_f[df_act_f['Semana'] == semana_sel].copy()

        # Métricas rápidas de la semana seleccionada
        m1, m2, m3 = st.columns(3)
        m1.metric("Tareas / Bloques registrados", f"{len(df_sem_det)}")
        m2.metric("Horas acumuladas en semana", f"{df_sem_det['Duracion_Horas'].sum():,.2f} h")
        m3.metric("Unidades producidas en semana", f"{int(df_sem_det['Cantidad'].sum()):,}")

        # Resumen agrupado por Proceso y Actividad dentro de esa semana
        st.markdown("**1. Resumen agrupado por Actividad en la semana:**")
        agrupado_sem = (
            df_sem_det.groupby(['Semana', 'Proceso', 'Actividad'], as_index=False)
            .agg(
                Veces_Realizada=('ID_Act', 'count'),
                Horas_Totales=('Duracion_Horas', 'sum'),
                Unidades_Totales=('Cantidad', 'sum')
            )
            .sort_values(['Semana', 'Horas_Totales'], ascending=[False, False])
        )
        agrupado_sem['Horas_Totales'] = agrupado_sem['Horas_Totales'].round(2)
        st.dataframe(agrupado_sem, use_container_width=True, hide_index=True)

        # Bitácora cronológica día por día de todas las actividades de esa semana
        st.markdown("**2. Bitácora cronológica completa (día por día y hora):**")
        bitacora_sem = df_sem_det[
            ['Semana', 'Fecha', 'N_Orden', 'Proceso', 'Actividad', 'Hora_Inicio', 'Hora_Fin', 'Duracion_Horas', 'Cantidad']
        ].sort_values(['Fecha', 'Hora_Inicio'], ascending=[True, True]).copy()
        bitacora_sem['Fecha'] = bitacora_sem['Fecha'].dt.strftime('%Y-%m-%d')
        st.dataframe(bitacora_sem, use_container_width=True, hide_index=True)
    else:
        st.info("No hay registros disponibles para agrupar por semana.")

# ==========================================
# 5. TABLA DETALLADA Y EXPORTACIÓN A EXCEL
# ==========================================
st.divider()
st.subheader("📋 Detalle General de Registros Filtrados")
df_tabla_gral = df_act_f.sort_values(['Fecha', 'Hora_Inicio'], ascending=[False, True]).copy()
df_tabla_gral['Fecha'] = df_tabla_gral['Fecha'].dt.strftime('%Y-%m-%d')
st.dataframe(df_tabla_gral, use_container_width=True, hide_index=True)

# Preparar reporte semanal agrupado completo para el Excel descargable
reporte_actividades_semanal = (
    df_act_f.groupby(['Semana', 'Proceso', 'Actividad'], as_index=False)
    .agg(
        Veces_Realizada=('ID_Act', 'count'),
        Horas_Totales=('Duracion_Horas', 'sum'),
        Unidades_Totales=('Cantidad', 'sum')
    )
    .sort_values(['Semana', 'Proceso', 'Horas_Totales'], ascending=[True, True, False])
)

buffer = BytesIO()
with pd.ExcelWriter(buffer, engine='openpyxl') as writer:
    resumen_sem.to_excel(writer, sheet_name='KPI_Semanal', index=False)
    reporte_actividades_semanal.to_excel(writer, sheet_name='Actividades_Por_Semana', index=False)
    df_tabla_gral.to_excel(writer, sheet_name='Bitacora_Completa', index=False)
    df_tur_f.to_excel(writer, sheet_name='Turnos_Filtrados', index=False)

st.download_button(
    label="📥 Descargar Reporte Semanal y Completo en Excel (.xlsx)",
    data=buffer.getvalue(),
    file_name="Reporte_Semanal_Produccion_2026.xlsx",
    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
)
