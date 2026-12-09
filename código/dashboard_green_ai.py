import os
import sys
import glob
import re
import tempfile
from datetime import datetime
import streamlit as st
import streamlit.components.v1 as components
import pandas as pd
import numpy as np
import plotly.graph_objects as go
import plotly.express as px
from pymongo import MongoClient
from dotenv import load_dotenv

try:
    import joblib
    JOBLIB_DISPONIBLE = True
except ImportError:
    JOBLIB_DISPONIBLE = False

try:
    import torch
    TORCH_DISPONIBLE = True
except ImportError:
    TORCH_DISPONIBLE = False

# Aseguramos que Python encuentre cripto_utils.py aunque el dashboard esté en una subcarpeta
RUTA_ACTUAL = os.path.dirname(os.path.abspath(__file__))
for ruta in [RUTA_ACTUAL, os.path.abspath(os.path.join(RUTA_ACTUAL, ".."))]:
    if ruta not in sys.path:
        sys.path.append(ruta)

try:
    from cripto_utils import desencriptar_sobre_digital
    CRIPTO_DISPONIBLE = True
except ImportError:
    CRIPTO_DISPONIBLE = False

# --- CONFIGURACIÓN DE PÁGINA ---
st.set_page_config(page_title="Plataforma Integral Green AI", layout="wide")

# --- ESTILOS CSS: TAMAÑOS LEGIBLES + CABECERA FIJA SIN COLORES FORZADOS ---
st.markdown(
    """
    <style>
    /* Texto base y párrafos */
    html, body, [class*="css"], .stMarkdown p, .stMarkdown li {
        font-size: 16px !important;
    }
    /* Títulos principales y subtítulos */
    h1 {
        font-size: 2.05rem !important;
        font-weight: 700 !important;
        margin: 0 !important;
        padding: 0 !important;
        line-height: 1.15 !important;
    }
    h2 {
        font-size: 1.65rem !important;
        font-weight: 600 !important;
    }
    h3 {
        font-size: 1.35rem !important;
        font-weight: 600 !important;
    }
    h4 {
        font-size: 1.18rem !important;
        font-weight: 600 !important;
    }

    /* Indicadores KPI (st.metric) calibrados para evitar recortes */
    [data-testid="stMetricLabel"] p {
        font-size: 0.98rem !important;
        font-weight: 600 !important;
    }
    [data-testid="stMetricValue"] {
        font-size: 1.65rem !important;
        font-weight: 700 !important;
    }

    /* Botones de radio, selectores y sliders */
    .stRadio label p, .stSelectbox label p, .stSlider label p, .stNumberInput label p, .stToggle label p {
        font-size: 1.0rem !important;
        font-weight: 500 !important;
    }
    .stRadio div[role="radiogroup"] label p {
        font-size: 1.04rem !important;
    }

    /* Captions y alertas */
    .stCaption, [data-testid="stCaptionContainer"] p {
        font-size: 0.95rem !important;
    }
    .stAlert p {
        font-size: 1.0rem !important;
    }

    /* Barra lateral */
    section[data-testid="stSidebar"] .stMarkdown p,
    section[data-testid="stSidebar"] label p {
        font-size: 0.98rem !important;
    }

    /* Cabecera fija (el color de fondo sólido se sincroniza en vivo vía JS) */
    [data-testid="stMainBlockContainer"] [data-testid="stVerticalBlock"] > div:has(.cabecera-fija-bloque):has([data-testid="stSelectbox"]) {
        position: sticky !important;
        top: 2.85rem !important;
        z-index: 999 !important;
        padding-top: 0.6rem !important;
        padding-bottom: 0.5rem !important;
        border-bottom: 2px solid rgba(128, 128, 128, 0.25) !important;
    }
    .cabecera-fija-bloque {
        background-color: transparent !important;
        margin-bottom: 0.35rem !important;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# --- NOMBRES AMIGABLES Y ORDEN DE PRESENTACIÓN ---
NOMBRES_AMIGABLES = {
    "SKL_A_Ligera": "Modelo Base",
    "SKL_B_Intermedia": "Modelo Balanceado",
    "SKL_C_Profunda": "Modelo de Alta Precisión",
    "PT_D_Ligera": "Modelo Base",
    "PT_E_Intermedia": "Modelo Balanceado",
    "PT_F_Profunda": "Modelo de Alta Precisión",
}
ORDEN_PERFILES = ["Modelo Base", "Modelo Balanceado", "Modelo de Alta Precisión"]
COLUMNAS_FEATURES = ["Latitud", "Longitud", "Profundidad"]


def _orden_natural_diapositiva(ruta):
    """Ordena Diapositiva1.PNG, Diapositiva2.PNG ... Diapositiva10.PNG en orden numérico."""
    nombre = os.path.basename(ruta)
    numeros = re.findall(r"\d+", nombre)
    return (int(numeros[0]) if numeros else 9999, nombre.lower())


# =====================================================================
# CONEXIÓN, SECRETOS Y CARGA DE DATOS (MONGODB ATLAS + LLAVE RSA)
# =====================================================================
@st.cache_resource
def conectar_mongo():
    load_dotenv()
    uri = None
    try:
        uri = st.secrets.get("MONGO_URI") or st.secrets.get("URI_MONGO")
    except Exception:
        pass
    uri = uri or os.getenv("MONGO_URI") or os.getenv("URI_MONGO")
    if not uri:
        return None
    return MongoClient(uri)


@st.cache_resource
def obtener_ruta_llave_privada():
    """
    Resuelve llave_privada.pem desde st.secrets (Streamlit Cloud) o ruta local.
    En la nube crea la estructura temporal <tmp>/llaves/llave_privada.pem para
    garantizar compatibilidad total con cripto_utils.py.
    """
    try:
        pem_secret = st.secrets.get("LLAVE_PRIVADA_PEM")
        if pem_secret:
            tmp_dir = tempfile.mkdtemp()
            llaves_dir = os.path.join(tmp_dir, "llaves")
            os.makedirs(llaves_dir, exist_ok=True)
            ruta_pem = os.path.join(llaves_dir, "llave_privada.pem")
            with open(ruta_pem, "w", encoding="utf-8") as f:
                f.write(pem_secret.strip() + "\n")
            return ruta_pem
    except Exception:
        pass

    rutas = [
        os.path.join(RUTA_ACTUAL, "llaves", "llave_privada.pem"),
        os.path.join(RUTA_ACTUAL, "..", "código", "llaves", "llave_privada.pem"),
        os.path.join("llaves", "llave_privada.pem"),
    ]
    return next((r for r in rutas if os.path.exists(r)), None)


def descifrar_seguro(sobre, ruta_llave):
    """Llama a desencriptar_sobre_digital de forma compatible con cualquier firma."""
    try:
        return desencriptar_sobre_digital(sobre, ruta_llave)
    except TypeError:
        cwd_anterior = os.getcwd()
        try:
            dir_padre = os.path.dirname(os.path.dirname(os.path.abspath(ruta_llave)))
            os.chdir(dir_padre)
            return desencriptar_sobre_digital(sobre)
        finally:
            os.chdir(cwd_anterior)


def detectar_columna(df, palabras_clave):
    """Encuentra una columna en el DataFrame sin depender de acentos o mayúsculas."""
    for col in df.columns:
        col_norm = col.lower().replace("í", "i").replace("ó", "o").replace("á", "a").replace("é", "e")
        if all(p in col_norm for p in palabras_clave):
            return col
    return None


def buscar_archivo_modelo(nombre_archivo):
    """Busca archivos del scaler o modelos entrenados en procesado/ o modelos/."""
    rutas = [
        os.path.join(RUTA_ACTUAL, "procesado", nombre_archivo),
        os.path.join(RUTA_ACTUAL, "..", "procesado", nombre_archivo),
        os.path.join("procesado", nombre_archivo),
        os.path.join(RUTA_ACTUAL, "modelos", nombre_archivo),
        os.path.join(RUTA_ACTUAL, "..", "modelos", nombre_archivo),
        os.path.join("modelos", nombre_archivo),
    ]
    return next((r for r in rutas if os.path.exists(r)), None)


@st.cache_resource
def cargar_scaler():
    if not JOBLIB_DISPONIBLE:
        return None
    ruta = (
        buscar_archivo_modelo("scaler_sismos.pkl")
        or buscar_archivo_modelo("scaler.joblib")
        or buscar_archivo_modelo("scaler.pkl")
    )
    return joblib.load(ruta) if ruta else None


@st.cache_resource
def cargar_modelo_entrenado(clave_modelo, es_pytorch):
    if es_pytorch:
        if not TORCH_DISPONIBLE:
            return None
        ruta = (
            buscar_archivo_modelo(f"modelo_empresarial_{clave_modelo}.pt")
            or buscar_archivo_modelo(f"{clave_modelo}.pt")
        )
        if not ruta:
            return None
        try:
            modelo = torch.jit.load(ruta, map_location="cpu")
        except Exception:
            modelo = torch.load(ruta, map_location="cpu", weights_only=False)
        if hasattr(modelo, "eval"):
            modelo.eval()
        return modelo
    else:
        if not JOBLIB_DISPONIBLE:
            return None
        ruta = (
            buscar_archivo_modelo(f"modelo_publico_{clave_modelo}.pkl")
            or buscar_archivo_modelo(f"{clave_modelo}.joblib")
            or buscar_archivo_modelo(f"{clave_modelo}.pkl")
        )
        return joblib.load(ruta) if ruta else None


@st.cache_data(ttl=300)
def cargar_historico_sismos():
    """Carga el catálogo histórico del SSN si está disponible en raíz/ o procesado/."""
    rutas_ssn = [
        os.path.join(RUTA_ACTUAL, "raíz", "SSNMX_catalogo.csv"),
        os.path.join(RUTA_ACTUAL, "..", "raíz", "SSNMX_catalogo.csv"),
        os.path.join("raíz", "SSNMX_catalogo.csv"),
    ]
    for ruta in rutas_ssn:
        if os.path.exists(ruta):
            df_h = pd.read_csv(ruta, skiprows=4, low_memory=False)
            df_h = df_h.dropna(subset=["Latitud", "Longitud", "Profundidad", "Fecha", "Magnitud"]).copy()
            df_h["Latitud"] = pd.to_numeric(df_h["Latitud"], errors="coerce")
            df_h["Longitud"] = pd.to_numeric(df_h["Longitud"], errors="coerce")
            df_h["Profundidad"] = pd.to_numeric(df_h["Profundidad"], errors="coerce")
            df_h["Magnitud"] = pd.to_numeric(df_h["Magnitud"], errors="coerce")
            df_h["Fecha_dt"] = pd.to_datetime(df_h["Fecha"], errors="coerce")
            df_h = df_h.dropna(subset=["Latitud", "Longitud", "Profundidad", "Magnitud", "Fecha_dt"])
            return df_h

    rutas_prep = [
        os.path.join(RUTA_ACTUAL, "procesado", "dataset_preparado.csv"),
        os.path.join(RUTA_ACTUAL, "..", "procesado", "dataset_preparado.csv"),
        os.path.join("procesado", "dataset_preparado.csv"),
    ]
    for ruta in rutas_prep:
        if os.path.exists(ruta):
            df_h = pd.read_csv(ruta)
            if {"Año", "Mes", "Día"}.issubset(df_h.columns):
                df_h["Fecha_dt"] = pd.to_datetime(
                    dict(year=df_h["Año"], month=df_h["Mes"], day=df_h["Día"]),
                    errors="coerce"
                )
            else:
                df_h["Fecha_dt"] = pd.NaT
            return df_h.dropna(subset=["Latitud", "Longitud", "Profundidad", "Magnitud"])

    return pd.DataFrame()


def buscar_sismo_historico(df_h, lat, lon, prof):
    """Busca el evento histórico más cercano en espacio y profundidad."""
    if df_h.empty:
        return None

    dist = np.sqrt(
        (df_h["Latitud"] - float(lat)) ** 2
        + (df_h["Longitud"] - float(lon)) ** 2
        + ((df_h["Profundidad"] - float(prof)) / 50.0) ** 2
    )
    idx_min = dist.idxmin()
    fila = df_h.loc[idx_min]
    diff_grados = np.sqrt((float(fila["Latitud"]) - float(lat)) ** 2 + (float(fila["Longitud"]) - float(lon)) ** 2)
    fecha_val = fila["Fecha_dt"].strftime("%Y-%m-%d") if ("Fecha_dt" in fila and pd.notna(fila["Fecha_dt"])) else "Sin fecha"

    return {
        "magnitud_real": float(fila["Magnitud"]),
        "lat_real": float(fila["Latitud"]),
        "lon_real": float(fila["Longitud"]),
        "prof_real": float(fila["Profundidad"]),
        "fecha_real": fecha_val,
        "diff_grados": float(diff_grados),
    }


@st.cache_data(ttl=30)
def cargar_metricas():
    cliente = conectar_mongo()
    if cliente:
        datos = list(
            cliente["proyectos_db"]["metricas_unificadas"]
            .find()
            .sort("fecha_ejecucion", -1)
        )
        if datos:
            df = pd.DataFrame(datos)
            nivel_default = pd.Series(
                np.where(df["Framework"] == "PyTorch", "EMPRESARIAL", "PUBLICO"),
                index=df.index
            )
            if "nivel_acceso" not in df.columns:
                df["nivel_acceso"] = nivel_default
            else:
                df["nivel_acceso"] = df["nivel_acceso"].fillna(nivel_default)
            df["Perfil"] = df["Modelo"].map(NOMBRES_AMIGABLES).fillna(df["Modelo"])
            return df
    return pd.DataFrame()


@st.cache_data(ttl=30)
def cargar_paquetes_predicciones():
    """Carga los documentos compactos (1 documento = 1 modelo con 1,000 sismos) de predicciones_unificadas."""
    cliente = conectar_mongo()
    if cliente:
        datos = list(
            cliente["proyectos_db"]["predicciones_unificadas"]
            .find()
            .sort("fecha_ejecucion", -1)
        )
        return datos
    return []


# =====================================================================
# MOTOR DE EXTRAPOLACIÓN (DATOS REALES + CONTENEDOR 24/7 OPCIONAL)
# =====================================================================
def calcular_extrapolacion(
    fila, col_energia, pred_diarias, reentrenamientos, nodos, dias, pue, wue, tarifa, potencia_base_w=0.0
):
    """
    Extrapola el consumo anual partiendo de la energía medida en MongoDB Atlas.
    Usa el factor de emisión oficial de México (0.454 kg CO2/kWh) para garantizar
    consistencia entre modelos. El re-entrenamiento se ejecuta una vez por ciclo
    y se despliega a los K nodos; la inferencia y la potencia base escalan con K.
    """
    e_entrenamiento_kwh = float(fila[col_energia]) / 1000.0
    es_pytorch = str(fila.get("Framework", "")) == "PyTorch"

    # Energía por inferencia incluyendo overhead real de servicio/API (CPU vs GPU)
    e_inf_kwh = 2.0e-6 if es_pytorch else 5.0e-7
    e_base_nodo_kwh = (potencia_base_w / 1000.0) * 24.0 * dias

    # El re-entrenamiento ocurre una vez por ciclo (no se repite K veces)
    e_entrenamiento_anual_kwh = e_entrenamiento_kwh * reentrenamientos
    # La inferencia y la potencia base sí escalan con los K nodos concurrentes
    e_inferencia_anual_kwh = e_inf_kwh * pred_diarias * dias * nodos
    e_base_total_kwh = e_base_nodo_kwh * nodos

    e_ti_kwh = e_entrenamiento_anual_kwh + e_inferencia_anual_kwh + e_base_total_kwh
    e_dc_kwh = e_ti_kwh * pue

    costo_mxn = e_dc_kwh * tarifa
    co2_kg = e_dc_kwh * 0.454
    agua_litros = e_dc_kwh * wue
    return e_dc_kwh, costo_mxn, co2_kg, agua_litros


def evaluar_matriz_viabilidad(fila, e_dc_kwh, costo_mxn, co2_kg, agua_litros, nodos, wue, incluir_base_dc=False):
    """Evalúa cada modelo en las 4 dimensiones del proyecto (0 a 100 puntos), calibrado a la escala de despliegue."""
    r2 = float(fila["R2"])
    fw = str(fila["Framework"])

    score_tecnica = max(0.0, min(100.0, (r2 / 0.80) * 100.0))

    # Techos realistas según el tipo de infraestructura:
    # - Serverless / Local: límites estrictos de micro-consumo
    # - Contenedor 24/7 en Data Center: límites de operación empresarial por clúster
    if incluir_base_dc:
        techo_co2 = 2500.0 * max(1.0, nodos / 5.0)
        techo_agua = 10000.0 * max(1.0, nodos / 5.0)
        techo_opex = 60000.0 * max(1.0, nodos / 5.0)
    else:
        techo_co2 = 50.0
        techo_agua = 100.0
        techo_opex = 15000.0

    penalizacion_co2 = min(50.0, (co2_kg / techo_co2) * 50.0)
    penalizacion_agua = min(50.0, (agua_litros / techo_agua) * 50.0)
    score_ambiental = max(0.0, 100.0 - penalizacion_co2 - penalizacion_agua)

    score_financiera = max(0.0, 100.0 - min(100.0, (costo_mxn / techo_opex) * 100.0))

    base_social = 95.0 if fw == "Scikit-Learn" else 75.0
    penalizacion_hidrica = 20.0 if (wue >= 1.8 and nodos > 10) else (8.0 if wue >= 1.8 else 0.0)
    penalizacion_escala = min(20.0, (nodos / 50.0) * 20.0) if nodos > 1 else 0.0
    score_social = max(0.0, base_social - penalizacion_hidrica - penalizacion_escala)

    indice_integral = (
        score_tecnica * 0.30
        + score_ambiental * 0.30
        + score_financiera * 0.20
        + score_social * 0.20
    )

    if r2 < 0.50 or indice_integral < 45:
        semaforo = "Rojo - No recomendable"
        justificacion = "Precisión insuficiente o impacto ambiental/financiero insostenible bajo esta escala."
    elif indice_integral >= 78 and r2 >= 0.62:
        semaforo = "Verde - Viable"
        justificacion = "Equilibrio sobresaliente entre precisión, OPEX, sostenibilidad y accesibilidad social."
    elif indice_integral >= 60 and r2 >= 0.55:
        semaforo = "Amarillo - Viable con condiciones"
        justificacion = "Desempeño sólido; requiere monitorear OPEX y estrés hídrico al escalar la demanda."
    else:
        semaforo = "Naranja - Susceptible de optimización"
        justificacion = "Desbalance entre la precisión obtenida y el costo energético, hídrico o financiero."

    return {
        "Técnica": round(score_tecnica, 1),
        "Ambiental": round(score_ambiental, 1),
        "Financiera": round(score_financiera, 1),
        "Social": round(score_social, 1),
        "Índice Integral": round(indice_integral, 1),
        "Semáforo": semaforo,
        "Justificación": justificacion,
    }


# =====================================================================
# BARRA LATERAL: CONTROL DE ACCESO, ESCALA Y EXTRAPOLACIÓN DATA CENTER
# =====================================================================
st.sidebar.header("Nivel de Acceso y Seguridad")
modo_acceso = st.sidebar.radio(
    "Selecciona el nivel de servicio:",
    ["Nivel Público", "Nivel Empresarial"],
    index=0
)
es_empresarial = "Empresarial" in modo_acceso

desbloqueado = False
ruta_llave = obtener_ruta_llave_privada()

if es_empresarial:
    if CRIPTO_DISPONIBLE and ruta_llave:
        desbloqueado = True
    elif not CRIPTO_DISPONIBLE:
        st.sidebar.error("No se encontró cripto_utils.py para descifrar.")
    else:
        st.sidebar.error("No se encontró llave_privada.pem en el entorno ni en Secrets.")

st.sidebar.divider()
st.sidebar.header("Simulación Financiera y Escala (OPEX)")
predicciones_diarias = st.sidebar.select_slider(
    "Predicciones Diarias (N)", options=[100, 500, 2000, 10000], value=500
)
reentrenamientos_anio = st.sidebar.slider(
    "Re-entrenamientos al Año (R)",
    min_value=1,
    max_value=12,
    value=4,
    help="1 = Anual, 4 = Trimestral, 12 = Mensual."
)
nodos_concurrentes = st.sidebar.slider(
    "Nodos / Instancias Concurrentes (K)",
    min_value=1,
    max_value=50,
    value=1,
    help="K = 1 simula un solo nodo; K > 1 simula un clúster en Centro de Datos."
)
tarifa_kwh = st.sidebar.number_input("Tarifa Eléctrica (MXN/kWh)", value=3.50, step=0.10)
dias_operacion = st.sidebar.slider("Días de Operación al Año (D)", 30, 365, 365)

st.sidebar.header("Perfil del Centro de Datos (PUE / WUE)")
perfil_dc = st.sidebar.selectbox(
    "Ubicación / Infraestructura",
    [
        "Ejecución Local",
        "Centro de Datos Clima Frío",
        "Centro de Datos Promedio Mundial",
        "Clima Cálido / Estrés Hídrico"
    ],
    index=3
)

PERFILES = {
    "Ejecución Local": (1.00, 0.00),
    "Centro de Datos Clima Frío": (1.10, 0.20),
    "Centro de Datos Promedio Mundial": (1.58, 1.80),
    "Clima Cálido / Estrés Hídrico": (1.70, 2.20),
}
pue_zona, wue_zona = PERFILES[perfil_dc]

es_local = (perfil_dc == "Ejecución Local")
incluir_base_dc = False
potencia_base_w = 0.0

if not es_local:
    incluir_base_dc = st.sidebar.toggle(
        "Incluir potencia base de contenedor (24/7)",
        value=False,
        help="Inactivo: solo cómputo real medido (Serverless). Activo: suma consumo de nodo 24/7 (15 W CPU / 70 W GPU)."
    )
    if incluir_base_dc:
        potencia_base_w = 70.0 if es_empresarial else 15.0

modo_infra_txt = (
    f"Contenedor 24/7 (P_base = {int(potencia_base_w)} W/nodo)"
    if incluir_base_dc
    else "Serverless / Cómputo Activo (P_base = 0 W)"
)
st.sidebar.caption(
    f"Parámetros activos: PUE = {pue_zona} | WUE = {wue_zona} L/kWh | EF = 0.454 kg CO2/kWh | {modo_infra_txt}"
)


# =====================================================================
# CABECERA Y NAVEGACIÓN COMPACTAS (DROPDOWN) EN UN SOLO CONTENEDOR
# =====================================================================
with st.container():
    st.markdown('<div class="cabecera-fija-bloque"></div>', unsafe_allow_html=True)
    col_tit, col_nav = st.columns([2.2, 1], vertical_alignment="center")
    with col_tit:
        st.markdown("<h1>Plataforma Integral Green AI</h1>", unsafe_allow_html=True)
    with col_nav:
        vista_activa = st.selectbox(
            "Sección principal",
            [
                "Presentación",
                "Comparativa y Matriz de Viabilidad",
                "Auditoría de Predicciones (Real vs Modelo)",
                "Calculadora de Predicción"
            ],
            label_visibility="collapsed"
        )

# Sincroniza en vivo el fondo sólido real de Streamlit (Light y Dark) en la cabecera fija
components.html(
    """
    <script>
    const doc = window.parent.document;
    function syncHeaderBg() {
        const app = doc.querySelector('[data-testid="stApp"]') || doc.querySelector('[data-testid="stAppViewContainer"]');
        const header = doc.querySelector('[data-testid="stMainBlockContainer"] [data-testid="stVerticalBlock"] > div:has(.cabecera-fija-bloque):has([data-testid="stSelectbox"])');
        if (app && header) {
            const bg = window.parent.getComputedStyle(app).backgroundColor;
            if (bg && bg !== 'rgba(0, 0, 0, 0)' && bg !== 'transparent') {
                header.style.setProperty('background-color', bg, 'important');
            }
        }
    }
    syncHeaderBg();
    setInterval(syncHeaderBg, 250);
    </script>
    """,
    height=0,
)

# =====================================================================
# PREPARACIÓN DE DATOS Y SELECCIÓN DE MODELOS GANADORES
# =====================================================================
df_raw = cargar_metricas()
nivel_objetivo = "EMPRESARIAL" if es_empresarial else "PUBLICO"
df_nivel = df_raw[df_raw["nivel_acceso"] == nivel_objetivo].copy() if not df_raw.empty else pd.DataFrame()
df_activos = pd.DataFrame()
ganadores_run = {}
col_mae = col_energia = col_tiempo = None

if not df_nivel.empty and (not es_empresarial or desbloqueado):
    col_mae = detectar_columna(df_nivel, ["mae"])
    col_energia = detectar_columna(df_nivel, ["energia", "entrenamiento"])
    col_tiempo = detectar_columna(df_nivel, ["tiempo", "entrenamiento"])

    df_nivel["Rank_R2"] = df_nivel["R2"].rank(ascending=False)
    df_nivel["Rank_MAE"] = df_nivel[col_mae].rank(ascending=True)
    df_nivel["Rank_Tiempo"] = df_nivel[col_tiempo].rank(ascending=True)
    df_nivel["Rank_Energia"] = df_nivel[col_energia].rank(ascending=True)
    df_nivel["Puntaje_Global"] = (
        df_nivel["Rank_R2"] * 1.5
        + df_nivel["Rank_MAE"] * 1.5
        + df_nivel["Rank_Tiempo"] * 1.0
        + df_nivel["Rank_Energia"] * 1.0
    )

    filas_ganadoras = []

    sub_base = df_nivel[df_nivel["Perfil"] == "Modelo Base"]
    if not sub_base.empty:
        filas_ganadoras.append(
            sub_base.sort_values([col_energia, col_tiempo], ascending=True).iloc[0]
        )

    sub_bal = df_nivel[df_nivel["Perfil"] == "Modelo Balanceado"]
    if not sub_bal.empty:
        filas_ganadoras.append(
            sub_bal.sort_values("Puntaje_Global", ascending=True).iloc[0]
        )

    sub_prec = df_nivel[df_nivel["Perfil"] == "Modelo de Alta Precisión"]
    if not sub_prec.empty:
        filas_ganadoras.append(
            sub_prec.sort_values(["R2", col_mae], ascending=[False, True]).iloc[0]
        )

    df_activos = pd.DataFrame(filas_ganadoras).reset_index(drop=True)
    ganadores_run = dict(zip(df_activos["Perfil"], df_activos["run_id"]))


# =====================================================================
# VISTA 0: PRESENTACIÓN
# =====================================================================
if vista_activa == "Presentación":
    carpetas_slides = [
        os.path.join(RUTA_ACTUAL, "dipositivas"),
        os.path.join(RUTA_ACTUAL, "..", "código", "dipositivas"),
        os.path.join("código", "dipositivas"),
        "dipositivas",
    ]
    rutas_slides = []
    for carpeta in carpetas_slides:
        if os.path.isdir(carpeta):
            encontradas = glob.glob(os.path.join(carpeta, "*.[pPjJ][nNpP][gG]"))
            if encontradas:
                rutas_slides = sorted(encontradas, key=_orden_natural_diapositiva)
                break

    if not rutas_slides:
        st.warning("No se encontraron imágenes PNG en `código/dipositivas`.")
    else:
        total_slides = len(rutas_slides)
        if "idx_diapositiva" not in st.session_state:
            st.session_state.idx_diapositiva = 0
        st.session_state.idx_diapositiva = max(0, min(st.session_state.idx_diapositiva, total_slides - 1))

        col_izq, col_slide, col_der = st.columns([0.35, 11.3, 0.35], vertical_alignment="center")
        with col_izq:
            if st.button("◀", key="btn_ant_slide", use_container_width=True, disabled=(st.session_state.idx_diapositiva == 0)):
                st.session_state.idx_diapositiva -= 1
                st.rerun()
        with col_slide:
            st.image(rutas_slides[st.session_state.idx_diapositiva], use_container_width=True)
        with col_der:
            if st.button("▶", key="btn_sig_slide", use_container_width=True, disabled=(st.session_state.idx_diapositiva == total_slides - 1)):
                st.session_state.idx_diapositiva += 1
                st.rerun()


# =====================================================================
# VISTA 1: COMPARATIVA INTERACTIVA Y MATRIZ DE VIABILIDAD INTEGRAL
# =====================================================================
elif vista_activa == "Comparativa y Matriz de Viabilidad":
    if df_raw.empty:
        st.warning("No hay datos en `metricas_unificadas` de MongoDB Atlas. Ejecuta el notebook unificado primero.")
    elif df_nivel.empty:
        st.warning(f"No hay registros para el nivel {nivel_objetivo}.")
    elif es_empresarial and not desbloqueado:
        st.warning("Acceso Empresarial Bloqueado. Configura la llave privada RSA en el entorno o en Secrets.")
        cols_publicas = [
            c for c in ["Perfil", "Framework", "nivel_seguridad", "metricas_encriptadas"]
            if c in df_nivel.columns
        ]
        st.dataframe(df_nivel.drop_duplicates(subset=["Perfil"])[cols_publicas], use_container_width=True, hide_index=True)
    else:
        if es_empresarial and "metricas_encriptadas" in df_nivel.columns and ruta_llave:
            muestra_cifrada = df_nivel["metricas_encriptadas"].dropna().iloc[0] if not df_nivel["metricas_encriptadas"].dropna().empty else None
            if muestra_cifrada:
                try:
                    _ = descifrar_seguro(muestra_cifrada, ruta_llave)
                except Exception as e:
                    st.error(f"Error al descifrar el Sobre Digital: {e}")

        # Normalización para la gráfica de estrella (piso 0.25 para evitar colapso al centro)
        def normalizar(serie, inverso=False):
            rango = serie.max() - serie.min()
            if rango == 0:
                return pd.Series([0.75] * len(serie), index=serie.index)
            norm = (serie.max() - serie) / rango if inverso else (serie - serie.min()) / rango
            return 0.25 + 0.75 * norm

        norm_r2 = normalizar(df_activos["R2"])
        norm_mae = normalizar(df_activos[col_mae], inverso=True)
        norm_t = normalizar(df_activos[col_tiempo], inverso=True)
        norm_e = normalizar(df_activos[col_energia], inverso=True)

        # Construcción de la Matriz de Viabilidad Integral
        filas_matriz = []
        for idx, row in df_activos.iterrows():
            e_dc, costo, co2, agua = calcular_extrapolacion(
                row,
                col_energia,
                predicciones_diarias,
                reentrenamientos_anio,
                nodos_concurrentes,
                dias_operacion,
                pue_zona,
                wue_zona,
                tarifa_kwh,
                potencia_base_w=potencia_base_w
            )
            eval_m = evaluar_matriz_viabilidad(
                row, e_dc, costo, co2, agua, nodos_concurrentes, wue_zona, incluir_base_dc=incluir_base_dc
            )
            filas_matriz.append({
                "Modelo": row["Perfil"],
                "R²": round(float(row["R2"]), 4),
                "MAE": round(float(row[col_mae]), 4),
                "Energía Fit (Wh)": round(float(row[col_energia]), 4),
                "Energía Total (kWh)": round(e_dc, 4),
                "OPEX (MXN)": round(costo, 4),
                "CO2 (kg)": round(co2, 4),
                "Agua (L/año)": round(agua, 3),
                **eval_m
            })
        df_matriz = pd.DataFrame(filas_matriz)

        # Selector interactivo de modelo (controla Radar, KPIs y Matriz)
        st.subheader(f"Comparativa de Modelos Activos — Nivel {nivel_objetivo.title()}")
        perfiles_disp = df_matriz["Modelo"].tolist()
        modelo_sel = st.radio(
            "Selecciona un modelo para inspeccionar sus indicadores económicos, huella ecológica y viabilidad:",
            perfiles_disp,
            horizontal=True,
            index=len(perfiles_disp) - 1
        )

        # Gráfica de estrella (Radar) con fondo transparente
        fig_radar = go.Figure()
        categorias = ["Precisión (R²)", "Menor Error (MAE)", "Velocidad (s)", "Sostenibilidad (Energía)"]
        colores = {
            "Modelo Base": "#38BDF8",
            "Modelo Balanceado": "#FB923C",
            "Modelo de Alta Precisión": "#4ADE80",
        }

        for idx, row in df_activos.iterrows():
            nombre_m = row["Perfil"]
            es_sel = (nombre_m == modelo_sel)
            valores_norm = [norm_r2[idx], norm_mae[idx], norm_t[idx], norm_e[idx]]
            fig_radar.add_trace(
                go.Scatterpolar(
                    r=valores_norm + [valores_norm[0]],
                    theta=categorias + [categorias[0]],
                    fill="toself",
                    name=f"{nombre_m} (Seleccionado)" if es_sel else nombre_m,
                    opacity=0.85 if es_sel else 0.25,
                    line=dict(
                        color=colores.get(nombre_m, "#38BDF8"),
                        width=4.0 if es_sel else 1.8
                    )
                )
            )

        fig_radar.update_layout(
            font=dict(size=15),
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            polar=dict(
                bgcolor="rgba(0,0,0,0)",
                radialaxis=dict(visible=False, range=[0, 1]),
                angularaxis=dict(tickfont=dict(size=15))
            ),
            showlegend=True,
            legend=dict(
                orientation="h",
                yanchor="top",
                y=-0.15,
                xanchor="center",
                x=0.5,
                font=dict(size=14)
            ),
            height=650,
            margin=dict(l=100, r=100, t=35, b=80)
        )

        # Panel de indicadores del modelo seleccionado
        fila_sel = df_matriz[df_matriz["Modelo"] == modelo_sel].iloc[0]

        col_radar, col_kpis = st.columns([1.2, 1])
        with col_radar:
            st.plotly_chart(fig_radar, use_container_width=True)

        with col_kpis:
            st.markdown(f"#### Indicadores de {modelo_sel}")
            c1, c2 = st.columns(2)
            c1.metric("Precisión (R²)", f"{fila_sel['R²']:.3f}")
            c2.metric("Error Promedio (MAE)", f"{fila_sel['MAE']:.3f} grados")

            c3, c4 = st.columns(2)
            c3.metric("Gasto Anual (OPEX)", f"${fila_sel['OPEX (MXN)']:,.0f} MXN")
            c4.metric("Energía Total", f"{fila_sel['Energía Total (kWh)']:,.0f} kWh")

            c5, c6 = st.columns(2)
            c5.metric("Huella de Carbono", f"{fila_sel['CO2 (kg)']:,.0f} kg CO2")
            c6.metric("Huella Hídrica", f"{fila_sel['Agua (L/año)']:,.0f} L/año")

            st.metric("Índice de Viabilidad Integral", f"{fila_sel['Índice Integral']:.0f} / 100")

            mensaje_veredicto = f"**Veredicto:** {fila_sel['Semáforo']}\n\n{fila_sel['Justificación']}"
            if fila_sel["Semáforo"].startswith("Verde"):
                st.success(mensaje_veredicto)
            elif fila_sel["Semáforo"].startswith("Rojo"):
                st.error(mensaje_veredicto)
            else:
                st.warning(mensaje_veredicto)

        # --- SECCIÓN DEDICADA: MATRIZ DE VIABILIDAD INTEGRAL ---
        st.divider()
        st.subheader("Matriz de Viabilidad Integral (Evaluación Multidimensional)")
        st.caption(
            f"Escenario activo: {predicciones_diarias:,} pred./día | {reentrenamientos_anio} re-entrenamientos/año | "
            f"{nodos_concurrentes} nodo(s) | {perfil_dc} | {modo_infra_txt}."
        )

        # Desglose de las 4 dimensiones para el modelo seleccionado
        d1, d2, d3, d4 = st.columns(4)
        d1.metric("Dimensión Técnica", f"{fila_sel['Técnica']} / 100")
        d2.metric("Dimensión Ambiental", f"{fila_sel['Ambiental']} / 100")
        d3.metric("Dimensión Financiera", f"{fila_sel['Financiera']} / 100")
        d4.metric("Dimensión Social", f"{fila_sel['Social']} / 100")

        # 1. Tabla principal de Viabilidad a ancho completo (sin recortes en Veredicto)
        st.markdown("#### Resumen Comparativo de Viabilidad")
        cols_vista = [
            "Modelo", "Técnica", "Ambiental", "Financiera", "Social",
            "Índice Integral", "Semáforo"
        ]
        df_vista = df_matriz[cols_vista].copy()
        df_vista["Modelo"] = df_vista["Modelo"].apply(
            lambda m: f"> {m}" if m == modelo_sel else m
        )
        st.dataframe(
            df_vista,
            use_container_width=True,
            hide_index=True,
            column_config={
                "Modelo": st.column_config.TextColumn("Modelo", width="medium"),
                "Técnica": st.column_config.NumberColumn("Técnica", format="%.1f"),
                "Ambiental": st.column_config.NumberColumn("Ambiental", format="%.1f"),
                "Financiera": st.column_config.NumberColumn("Financiera", format="%.1f"),
                "Social": st.column_config.NumberColumn("Social", format="%.1f"),
                "Índice Integral": st.column_config.NumberColumn("Índice Integral", format="%.1f"),
                "Semáforo": st.column_config.TextColumn("Veredicto", width="large"),
            }
        )

        # 2. Mapa de Calor a ancho completo con fondo transparente
        dims = ["Técnica", "Ambiental", "Financiera", "Social"]
        heat_data = df_matriz.set_index("Modelo")[dims]
        fig_heat = px.imshow(
            heat_data,
            text_auto=".1f",
            color_continuous_scale="RdYlGn",
            zmin=0,
            zmax=100,
            aspect="auto",
            title="Mapa de Calor por Dimensión (0-100)"
        )
        fig_heat.update_traces(textfont=dict(size=17))
        fig_heat.update_layout(
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            font=dict(size=15),
            title_font=dict(size=18),
            height=330,
            margin=dict(l=20, r=20, t=55, b=20)
        )
        st.plotly_chart(fig_heat, use_container_width=True)

        # 3. Detalle económico y ecológico a ancho completo (sin scroll horizontal)
        with st.expander("Ver detalle económico y ecológico de los 3 modelos"):
            cols_det = [
                "Modelo", "R²", "MAE", "Energía Fit (Wh)",
                "Energía Total (kWh)", "OPEX (MXN)", "CO2 (kg)", "Agua (L/año)"
            ]
            st.dataframe(
                df_matriz[cols_det],
                use_container_width=True,
                hide_index=True,
                column_config={
                    "R²": st.column_config.NumberColumn("R²", format="%.4f"),
                    "MAE": st.column_config.NumberColumn("MAE", format="%.4f"),
                    "Energía Fit (Wh)": st.column_config.NumberColumn("Fit (Wh)", format="%.4f"),
                    "Energía Total (kWh)": st.column_config.NumberColumn("Energía Total (kWh)", format="%.2f"),
                    "OPEX (MXN)": st.column_config.NumberColumn("OPEX (MXN)", format="$%,.2f"),
                    "CO2 (kg)": st.column_config.NumberColumn("CO2 (kg)", format="%.2f"),
                    "Agua (L/año)": st.column_config.NumberColumn("Agua (L/año)", format="%.1f"),
                }
            )


# =====================================================================
# VISTA 2: AUDITORÍA DE PREDICCIONES (REAL VS PREDICHO + DESCIFRADO)
# =====================================================================
elif vista_activa == "Auditoría de Predicciones (Real vs Modelo)":
    st.subheader("Auditoría Temporal: Magnitud Real vs. Magnitud Predicha")
    st.markdown("Comparativa secuencial de los 3 modelos ganadores extraída desde MongoDB Atlas.")

    paquetes = cargar_paquetes_predicciones()
    paquetes_nivel = [p for p in paquetes if p.get("nivel_acceso") == nivel_objetivo]

    # Priorizamos el paquete del run_id ganador en la Vista 1; respaldo: el más reciente
    paquetes_activos = {}
    for p in paquetes_nivel:
        perfil = NOMBRES_AMIGABLES.get(p.get("modelo"), p.get("modelo", "Modelo"))
        es_ganador = (p.get("run_id") == ganadores_run.get(perfil))
        if es_ganador or perfil not in paquetes_activos:
            paquetes_activos[perfil] = p

    perfiles_ordenados = [p for p in ORDEN_PERFILES if p in paquetes_activos] + [
        p for p in paquetes_activos if p not in ORDEN_PERFILES
    ]

    if perfiles_ordenados:
        perfil_sel = st.radio(
            f"Selecciona el modelo a auditar ({nivel_objetivo.title()}):",
            perfiles_ordenados,
            horizontal=True,
            index=len(perfiles_ordenados) - 1
        )
        doc_sel = paquetes_activos[perfil_sel]

        lista_predicciones = None
        if nivel_objetivo == "PUBLICO":
            lista_predicciones = doc_sel.get("predicciones", [])
            st.caption("Paquete en Acceso Abierto (Scikit-Learn).")
        else:
            if desbloqueado and CRIPTO_DISPONIBLE and ruta_llave and "predicciones_encriptadas" in doc_sel:
                try:
                    contenido = descifrar_seguro(doc_sel["predicciones_encriptadas"], ruta_llave)
                    lista_predicciones = contenido.get("predicciones", [])
                except Exception as e:
                    st.error(f"No se pudo descifrar el paquete: {e}")
            else:
                st.warning("Predicciones cifradas (AES-256-GCM + RSA-2048 OAEP). Configura la llave privada en el entorno o en Secrets para auditar los sismos.")
                st.code(doc_sel.get("predicciones_encriptadas", "")[:240] + "...", language="text")

        if lista_predicciones:
            df_muestra = pd.DataFrame(lista_predicciones).head(100)

            fig_line = go.Figure()
            fig_line.add_trace(
                go.Scatter(
                    x=df_muestra.index,
                    y=df_muestra["magnitud_real"],
                    mode="lines+markers",
                    name="Magnitud Real (SSN)",
                    line=dict(color="#4ADE80", width=2.5),
                    marker=dict(size=5)
                )
            )
            fig_line.add_trace(
                go.Scatter(
                    x=df_muestra.index,
                    y=df_muestra["magnitud_predicha"],
                    mode="lines",
                    name=f"Predicción ({perfil_sel})",
                    line=dict(color="#FB923C", width=2.5, dash="dash")
                )
            )

            fig_line.update_layout(
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
                font=dict(size=15),
                title=dict(
                    text=f"Seguimiento Predictivo — {perfil_sel} (Muestra de 100 sismos)",
                    font=dict(size=18)
                ),
                xaxis=dict(title="Secuencia de Sismos"),
                yaxis=dict(title="Magnitud (grados)"),
                height=430,
                hovermode="x unified",
                legend=dict(
                    orientation="h",
                    yanchor="bottom",
                    y=1.02,
                    xanchor="right",
                    x=1,
                    font=dict(size=14)
                )
            )
            st.plotly_chart(fig_line, use_container_width=True)

            st.markdown("### Registro de Auditoría (MongoDB Atlas)")
            df_mostrar = df_muestra[["sismo_id_test", "magnitud_real", "magnitud_predicha"]].copy()
            df_mostrar.columns = ["ID Sismo (Test)", "Magnitud Real", "Magnitud Predicha"]
            df_mostrar["Desviación (Error)"] = (
                df_mostrar["Magnitud Predicha"] - df_mostrar["Magnitud Real"]
            ).round(2)
            st.dataframe(df_mostrar, use_container_width=True, height=320)
    else:
        st.warning(f"No hay paquetes de predicciones para el nivel {nivel_objetivo} en `predicciones_unificadas`.")


# =====================================================================
# VISTA 3: CALCULADORA DE PREDICCIÓN SÍSMICA (VS HISTÓRICO REAL)
# =====================================================================
else:
    st.subheader("Calculadora de Predicción Sísmica")
    st.markdown(
        "Ingresa las variables del evento para estimar su magnitud y compararla automáticamente "
        "contra el registro más cercano en tu histórico."
    )

    CATALOGO_CALC = {
        "Nivel Público (Scikit-Learn)": {
            "Modelo Base": ("SKL_A_Ligera", False),
            "Modelo Balanceado": ("SKL_B_Intermedia", False),
            "Modelo de Alta Precisión": ("SKL_C_Profunda", False),
        },
        "Nivel Empresarial (PyTorch)": {
            "Modelo Base": ("PT_D_Ligera", True),
            "Modelo Balanceado": ("PT_E_Intermedia", True),
            "Modelo de Alta Precisión": ("PT_F_Profunda", True),
        },
    }

    col_sel1, col_sel2 = st.columns(2)
    with col_sel1:
        nivel_calc = st.radio(
            "Nivel del modelo:",
            list(CATALOGO_CALC.keys()),
            horizontal=True
        )
    with col_sel2:
        perfil_calc = st.radio(
            "Arquitectura a utilizar:",
            ORDEN_PERFILES,
            horizontal=True,
            index=2
        )

    clave_modelo, usar_pytorch = CATALOGO_CALC[nivel_calc][perfil_calc]

    st.divider()
    with st.form("form_calculadora_sismo"):
        c1, c2, c3 = st.columns(3)
        lat = c1.number_input("Latitud", value=16.50, min_value=-90.0, max_value=90.0, step=0.1, format="%.4f")
        lon = c2.number_input("Longitud", value=-98.10, min_value=-180.0, max_value=180.0, step=0.1, format="%.4f")
        prof = c3.number_input("Profundidad (km)", value=20.0, min_value=0.0, max_value=700.0, step=1.0, format="%.1f")

        calcular_btn = st.form_submit_button("Estimar y Comparar con Histórico", use_container_width=True, type="primary")

    if calcular_btn:
        scaler_obj = cargar_scaler()
        modelo_obj = cargar_modelo_entrenado(clave_modelo, usar_pytorch)

        if scaler_obj is None:
            st.error("No se encontró `procesado/scaler_sismos.pkl`.")
        elif modelo_obj is None:
            ext = "pt" if usar_pytorch else "pkl"
            prefijo = "modelo_empresarial" if usar_pytorch else "modelo_publico"
            st.error(f"No se encontró `procesado/{prefijo}_{clave_modelo}.{ext}`.")
        else:
            try:
                nuevo_df = pd.DataFrame(
                    [[float(lat), float(lon), float(prof)]],
                    columns=COLUMNAS_FEATURES
                )
                registro_escalado = scaler_obj.transform(nuevo_df)

                if not usar_pytorch:
                    prediccion = float(modelo_obj.predict(registro_escalado)[0])
                else:
                    with torch.no_grad():
                        prediccion = float(modelo_obj(torch.tensor(registro_escalado, dtype=torch.float32)).item())

                df_hist = cargar_historico_sismos()
                match = buscar_sismo_historico(df_hist, lat, lon, prof)

                if match is not None:
                    mag_r = match["magnitud_real"]
                    error_abs = abs(prediccion - mag_r)
                    diff = prediccion - mag_r
                    r1, r2, r3 = st.columns(3)
                    r1.metric("Magnitud Estimada", f"{prediccion:.2f} grados", delta=f"{diff:+.2f} grados vs Histórico", delta_color="off")
                    r2.metric("Magnitud Real (Histórico)", f"{mag_r:.2f} grados")
                    r3.metric("Error Absoluto", f"{error_abs:.2f} grados")

                    st.info(
                        f"**Modelo:** {perfil_calc} ({clave_modelo}) | **Nivel:** {nivel_calc}\n\n"
                        f"**Sismo histórico de referencia:** {match['fecha_real']} — "
                        f"Lat {match['lat_real']:.4f}, Lon {match['lon_real']:.4f}, Prof {match['prof_real']:.1f} km "
                        f"(Δ coord: {match['diff_grados']:.2f}°)"
                    )
                else:
                    st.metric("Magnitud Estimada", f"{prediccion:.2f} grados")
                    st.info(
                        f"**Modelo:** {perfil_calc} ({clave_modelo}) | **Nivel:** {nivel_calc}\n\n"
                        f"**Evento:** Lat {lat:.4f}, Lon {lon:.4f}, Prof {prof:.1f} km "
                        "(catálogo histórico no disponible en este entorno)"
                    )
            except Exception as e:
                st.error(f"Error durante la predicción: {e}")