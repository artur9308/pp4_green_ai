import io
import os
import pandas as pd
import plotly.express as px
import streamlit as st

# =====================================================================
# CONFIGURACIÓN DE PÁGINA
# =====================================================================
st.set_page_config(
    page_title="Matriz de Viabilidad Integral | Green AI",
    page_icon="🚦",
    layout="wide",
)

# =====================================================================
# DATOS BASE Y CARGA DESDE EXCEL (CON RESPALDO INTEGRADO)
# =====================================================================
OPCIONES_ESTADO = ["Viable", "Viable a mediano plazo", "No viable"]
MAPA_PUNTAJE = {
    "Viable": 100,
    "Viable a mediano plazo": 60,
    "No viable": 0,
}

DATOS_MATRIZ_DEFAULT = [
    [
        "ALT-01",
        "Mantenimiento de la plataforma",
        "Viable",
        "Viable",
        "Viable",
        "Flujo estructurado en Python (Scikit-Learn y PyTorch), MongoDB Atlas y respaldo local. Consumo mínimo (45 W a 60 W, tarifa CFE $3.50 MXN/kWh) y datos públicos del SSN.",
    ],
    [
        "ALT-02",
        "Plantas tratadoras de agua",
        "Viable",
        "Viable",
        "Viable",
        "Alternativa viable en sus tres dimensiones; sirve como referencia comparativa de iniciativas comunitarias con impacto positivo y sostenibilidad operativa.",
    ],
    [
        "ALT-03",
        "Inversión financiera",
        "Viable a mediano plazo",
        "Viable a mediano plazo",
        "Viable a mediano plazo",
        "Bajo costo operativo en equipo local (PUE = 1.0, sin sobrecarga de centros de datos); requiere validaciones con múltiples semillas y escalamiento a GPU antes de mayores compromisos.",
    ],
    [
        "ALT-04",
        "Uso de la herramienta por parte de las autoridades de protección civil",
        "Viable a mediano plazo",
        "Viable a mediano plazo",
        "Viable a mediano plazo",
        "Alto valor social y bajo costo en equipos estándar; conviene acompañar su incorporación formal con validaciones técnicas adicionales, medición física de consumo y maduración de interfaz.",
    ],
    [
        "ALT-05",
        "Adopción de redes profundas en local",
        "Viable a mediano plazo",
        "Viable a mediano plazo",
        "Viable a mediano plazo",
        "Factible entrenar y ejecutar en local, pero el mayor tiempo de cómputo y consumo energético frente a arquitecturas ligeras o intermedias exige evaluar su costo-beneficio.",
    ],
    [
        "ALT-06",
        "Reentrenamiento mensual del modelo",
        "Viable",
        "Viable",
        "Viable",
        "Actualizar el modelo una vez al mes aprovecha los registros continuos del SSN sin elevar en exceso el tiempo de procesamiento ni el gasto eléctrico anual.",
    ],
]

DATOS_MULTIDIMENSIONAL = [
    [
        "Operación y Energía",
        "Mantenimiento de la plataforma",
        "Viable",
        "Flujo en Python (Scikit-Learn y PyTorch) con MongoDB Atlas y respaldo local; potencias de referencia de 45 W a 60 W y tarifa CFE de $3.50 MXN/kWh con datos abiertos del SSN.",
        "Mantener continuidad operativa local, respaldo estructurado y transparencia sobre datos públicos del SSN sin presionar el presupuesto.",
    ],
    [
        "Referencia Comunitaria",
        "Plantas tratadoras de agua",
        "Viable",
        "Iniciativa viable en sus dimensiones técnica, económica y social dentro de la matriz base como punto de comparación sostenible.",
        "Tomar como referencia su sostenibilidad operativa y beneficio comunitario para criterios de viabilidad de mediano y largo plazo.",
    ],
    [
        "Financiera y Escalamiento",
        "Inversión financiera",
        "Viable a mediano plazo",
        "Operación en equipo local (PUE = 1.0, sin sobrecarga de centros de datos) con bajo costo operativo y atractivo económico y social.",
        "Realizar pruebas con múltiples semillas aleatorias y evaluar escalamiento a GPU antes de comprometer recursos financieros mayores.",
    ],
    [
        "Adopción Institucional",
        "Uso por autoridades de protección civil",
        "Viable a mediano plazo",
        "Aporte al análisis de riesgo sísmico con costos bajos de operación en hardware estándar.",
        "Ejecutar validaciones técnicas adicionales, medición física de consumo y maduración de interfaz previa al despliegue oficial.",
    ],
    [
        "Arquitectura y Cómputo",
        "Adopción de redes profundas en local",
        "Viable a mediano plazo",
        "Entrenamiento y ejecución locales factibles, con mayor tiempo de cómputo y consumo energético respecto a modelos ligeros o intermedios.",
        "Evaluar con cautela la relación costo-beneficio frente a arquitecturas ligeras o intermedias antes de una adopción generalizada.",
    ],
    [
        "Actualización Continua",
        "Reentrenamiento mensual del modelo",
        "Viable",
        "Incorporación mensual de nuevos registros sísmicos del SSN con impacto controlado en tiempo de cómputo y gasto eléctrico anual.",
        "Sostener el ciclo mensual de actualización para mantener el modelo vigente y pertinente en prevención sísmica.",
    ],
]


def calcular_evaluacion(df_in: pd.DataFrame) -> pd.DataFrame:
    """Calcula Puntaje (0-100) y Dictamen TOTAL aplicando regla de veto."""
    df_out = df_in.copy()

    def evaluar_fila(row):
        vals = [row["Técnica"], row["Económica"], row["Social"]]
        puntaje = round(sum(MAPA_PUNTAJE.get(v, 0) for v in vals) / 3, 1)
        if "No viable" in vals:
            total = "No viable"
        elif all(v == "Viable" for v in vals):
            total = "Viable"
        else:
            total = "Viable a mediano plazo"
        return pd.Series([puntaje, total])

    df_out[["Puntaje", "TOTAL"]] = df_out.apply(evaluar_fila, axis=1)
    return df_out


def cargar_matriz_inicial():
    """Intenta leer Matriz_Viabilidad_GreenAI_Sismos.xlsx; si no existe, usa el respaldo."""
    dir_script = os.path.dirname(os.path.abspath(__file__))
    rutas_posibles = [
        os.path.join(dir_script, "Matriz_Viabilidad_GreenAI_Sismos.xlsx"),
        os.path.join(dir_script, "..", "procesado", "Matriz_Viabilidad_GreenAI_Sismos.xlsx"),
        os.path.join(os.path.abspath("."), "procesado", "Matriz_Viabilidad_GreenAI_Sismos.xlsx"),
    ]
    for ruta in rutas_posibles:
        if os.path.exists(ruta):
            try:
                df_excel = pd.read_excel(ruta, sheet_name="Matriz_Viabilidad", skiprows=4, nrows=6)
                df_excel = df_excel.iloc[:, [0, 1, 2, 3, 4, 7]]
                df_excel.columns = [
                    "ID",
                    "Alternativa",
                    "Técnica",
                    "Económica",
                    "Social",
                    "Justificación Ejecutiva",
                ]
                return df_excel, f"Archivo cargado: `{ruta}`"
            except Exception:
                pass

    df_default = pd.DataFrame(
        DATOS_MATRIZ_DEFAULT,
        columns=[
            "ID",
            "Alternativa",
            "Técnica",
            "Económica",
            "Social",
            "Justificación Ejecutiva",
        ],
    )
    return (
        df_default,
        "Usando matriz base integrada de los documentos PDF (puedes colocar `Matriz_Viabilidad_GreenAI_Sismos.xlsx` en esta carpeta o en `procesado/`).",
    )


def estilizar_semaforo(val):
    if val == "Viable":
        return "background-color: #D4EDDA; color: #155724; font-weight: bold;"
    if val == "Viable a mediano plazo":
        return "background-color: #FFF3CD; color: #856404; font-weight: bold;"
    if val == "No viable":
        return "background-color: #F8D7DA; color: #721C24; font-weight: bold;"
    return ""


def aplicar_formato_tabla(df: pd.DataFrame, columnas_semaforo: list):
    """Aplica colores de semáforo, salto de línea automático y oculta el índice."""
    return (
        df.style.map(estilizar_semaforo, subset=columnas_semaforo)
        .set_properties(**{"white-space": "normal", "word-wrap": "break-word", "text-align": "left"})
        .hide(axis="index")
    )


def exportar_excel_bytes(df_eval: pd.DataFrame, df_multi: pd.DataFrame) -> bytes:
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        df_eval.to_excel(writer, sheet_name="Matriz_Viabilidad", index=False)
        df_multi.to_excel(writer, sheet_name="Analisis_Multidimensional", index=False)
    return buffer.getvalue()


# =====================================================================
# INTERFAZ PRINCIPAL
# =====================================================================
st.title("🚦 Matriz de Viabilidad — Green AI")
st.markdown(
    "Evaluación de seis alternativas del proyecto bajo las dimensiones **Técnica**, "
    "**Económica** y **Social** con código de tres niveles: **Viable**, "
    "**Viable a mediano plazo** y **No viable**."
)

df_base, mensaje_origen = cargar_matriz_inicial()
st.caption(mensaje_origen)

tab_matriz, tab_sustento, tab_guia = st.tabs([
    "🚦 Matriz Interactiva y Semáforo",
    "📊 Detalle por Alternativa",
    "📖 Interpretación para Exposición",
])

# ---------------------------------------------------------------------
# PESTAÑA 1: MATRIZ INTERACTIVA + GRÁFICA + EXPORTACIÓN
# ---------------------------------------------------------------------
with tab_matriz:
    st.markdown(
        "**Criterio de Dictamen:** Si alguna dimensión (*Técnica*, *Económica* o *Social*) "
        "se marca como **No viable**, el resultado **TOTAL** pasa a **No viable**; si todas "
        "son **Viable**, el resultado es **Viable**; en otro caso, **Viable a mediano plazo**."
    )

    with st.expander("✏️ Simular cambios en vivo (haz clic para editar estados de cada alternativa)", expanded=False):
        df_editado = st.data_editor(
            df_base,
            use_container_width=True,
            hide_index=True,
            disabled=["ID"],
            column_config={
                "Técnica": st.column_config.SelectboxColumn(options=OPCIONES_ESTADO, required=True),
                "Económica": st.column_config.SelectboxColumn(options=OPCIONES_ESTADO, required=True),
                "Social": st.column_config.SelectboxColumn(options=OPCIONES_ESTADO, required=True),
            },
        )

    df_eval = calcular_evaluacion(df_editado)

    # Tarjetas KPI de resumen
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("🟢 Viables", int((df_eval["TOTAL"] == "Viable").sum()))
    c2.metric("🟡 Viable a mediano plazo", int((df_eval["TOTAL"] == "Viable a mediano plazo").sum()))
    c3.metric("🔴 No viables", int((df_eval["TOTAL"] == "No viable").sum()))
    c4.metric("📈 Puntaje Promedio", f"{df_eval['Puntaje'].mean():.1f} / 100")

    # Tabla visual semaforizada con texto completo (sin recortes)
    cols_orden = [
        "ID",
        "Alternativa",
        "Técnica",
        "Económica",
        "Social",
        "Puntaje",
        "TOTAL",
        "Justificación Ejecutiva",
    ]
    st.table(
        aplicar_formato_tabla(
            df_eval[cols_orden],
            ["Técnica", "Económica", "Social", "TOTAL"],
        )
    )

    # Gráfica comparativa de puntajes
    colores_barras = [
        "#28a745" if t == "Viable" else "#ffc107" if t == "Viable a mediano plazo" else "#dc3545"
        for t in df_eval["TOTAL"]
    ]
    fig = px.bar(
        df_eval,
        x="ID",
        y="Puntaje",
        text="Puntaje",
        hover_data=["Alternativa", "TOTAL"],
        title="Puntaje Integral de Viabilidad por Alternativa (0 - 100)",
    )
    fig.update_traces(marker_color=colores_barras, textposition="outside")
    fig.update_layout(yaxis=dict(range=[0, 115]), height=380)
    st.plotly_chart(fig, use_container_width=True)

    # Síntesis estratégica de los documentos
    st.info(
        "**Estrategia Respaldada por la Matriz:**\n\n"
        "1. **Corto plazo (Viable):** Priorizar la operación continua local y la actualización mensual del modelo con datos del SSN.\n"
        "2. **Mediano plazo (Viable a mediano plazo):** Madurar validaciones técnicas, escalamiento y adopción institucional tras consolidar las bases."
    )

    # Botón de descarga en Excel
    df_multi_export = pd.DataFrame(
        DATOS_MULTIDIMENSIONAL,
        columns=["Eje", "Alternativa / Criterio", "Viabilidad", "Contexto", "Siguiente Paso"],
    )
    st.download_button(
        label="📥 Descargar Matriz Actualizada (.xlsx)",
        data=exportar_excel_bytes(df_eval[cols_orden], df_multi_export),
        file_name="Matriz_Viabilidad_Actualizada.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )

# ---------------------------------------------------------------------
# PESTAÑA 2: DETALLE POR ALTERNATIVA
# ---------------------------------------------------------------------
with tab_sustento:
    st.subheader("Detalle Técnico, Operativo e Institucional")
    df_multi = pd.DataFrame(
        DATOS_MULTIDIMENSIONAL,
        columns=["Eje", "Alternativa / Criterio", "Viabilidad", "Contexto", "Siguiente Paso"],
    )

    filtro_eje = st.multiselect(
        "Filtrar por eje:",
        options=df_multi["Eje"].unique().tolist(),
        default=df_multi["Eje"].unique().tolist(),
    )
    df_filtrado = df_multi[df_multi["Eje"].isin(filtro_eje)]

    st.table(aplicar_formato_tabla(df_filtrado, ["Viabilidad"]))

# ---------------------------------------------------------------------
# PESTAÑA 3: INTERPRETACIÓN PARA LA DEFENSA
# ---------------------------------------------------------------------
with tab_guia:
    st.subheader("Guía de Interpretación para la Presentación")
    st.markdown(
        """
- **Mantenimiento de la plataforma (`Viable`):** Flujo estructurado en Python (Scikit-Learn y PyTorch), persistencia en MongoDB Atlas y respaldo local. Sus consumos en equipos locales son bajos (potencias de referencia de 45 W a 60 W y tarifa CFE de $3.50 MXN/kWh) y emplea datos públicos del Servicio Sismológico Nacional (SSN).
- **Plantas tratadoras de agua (`Viable`):** Figura en la matriz base como alternativa viable en sus tres dimensiones, aportando referencia de sostenibilidad operativa e impacto comunitario positivo.
- **Reentrenamiento mensual del modelo (`Viable`):** Incorpora periódicamente los registros del SSN sin disparar el tiempo de procesamiento ni el gasto eléctrico anual, manteniendo vigente la herramienta preventiva.
- **Inversión financiera (`Viable a mediano plazo`):** Trabajar en equipo local (PUE = 1.0, sin sobrecarga de centros de datos) mantiene bajos los costos operativos; conviene madurar pruebas con múltiples semillas aleatorias y eventual escalamiento a GPU antes de comprometer mayores recursos financieros.
- **Uso por autoridades de protección civil (`Viable a mediano plazo`):** Su aporte social y bajo costo en equipos estándar son favorables, pero su incorporación formal debe acompañarse de validaciones técnicas adicionales, medición física de consumo y maduración de la interfaz.
- **Adopción de redes profundas en local (`Viable a mediano plazo`):** Es factible entrenarlas y ejecutarlas en local, pero su mayor tiempo de cómputo y consumo energético frente a arquitecturas ligeras o intermedias requiere evaluar su costo-beneficio antes de generalizarlas.
        """
    )