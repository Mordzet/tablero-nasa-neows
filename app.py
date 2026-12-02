from datetime import date, timedelta
import altair as alt
import numpy as np
import pandas as pd
import requests
import streamlit as st

# ==============================================================================
# CONFIGURACIÓN DE PÁGINA Y PALETA ESTRICTA DEL CURSO
# ==============================================================================
st.set_page_config(
    page_title="Vigilancia Planetaria · NASA NeoWs",
    page_icon="☄️",
    layout="wide",
    initial_sidebar_state="expanded",
)

COLOR_CONTEXTO = "#B9C3D1"   # Gris del curso para contexto
COLOR_DESTACADO = "#1C4C9A"  # Azul del curso para destacar hallazgos
PALETA_CURSO = ["#1C4C9A", "#E69F00", "#56B4E9", "#009E73", "#0072B2"]

ORDEN_CATEGORIAS = [
    "Muy pequeño (< 15 m)",
    "Pequeño (15–40 m)",
    "Mediano (40–140 m)",
    "Grande PHA (140–300 m)",
    "Mayor (> 300 m)",
]

# Ventana histórica verificada de 63 días continuos (9 bloques de 7 días en NeoWs)
# Garantiza > 350 registros limpios reales (muy por encima del mínimo de 200).
FECHA_INICIO_BASE = date(2024, 9, 10)
FECHA_FIN_BASE = date(2024, 11, 11)


# ==============================================================================
# ESTILO EDITORIAL Y SISTEMA VISUAL (UNIFICADO CON LA PALETA DEL CURSO)
# ==============================================================================
st.markdown(
    """
    <style>
        /* Contenedor principal equilibrado */
        .block-container {
            padding-top: 1.5rem !important;
            padding-bottom: 2rem !important;
            max-width: 1460px !important;
        }

        /* Barra lateral limpia y sin recortes en multiselect */
        [data-testid="stSidebar"] {
            background-color: #FFFFFF !important;
            border-right: 1px solid #DCE4F0 !important;
        }
        [data-testid="stMultiSelect"] [data-baseweb="select"] div {
            max-height: none !important;
        }
        [data-testid="stSidebar"] [data-baseweb="tag"] {
            background-color: #1C4C9A !important;
            color: #FFFFFF !important;
            border-radius: 6px !important;
            font-weight: 500 !important;
            font-size: 0.75rem !important;
        }

        /* Encabezado editorial principal */
        .hero-banner {
            background: linear-gradient(135deg, #0E274E 0%, #1C4C9A 100%);
            border-radius: 14px;
            padding: 22px 28px !important;
            box-sizing: border-box;
            color: #FFFFFF;
            margin-bottom: 18px;
            box-shadow: 0 6px 20px rgba(28, 76, 154, 0.14);
        }
        .hero-top-row {
            display: flex;
            justify-content: space-between;
            align-items: center;
            gap: 16px;
            flex-wrap: wrap;
        }
        .hero-eyebrow {
            font-size: 0.72rem;
            font-weight: 700;
            letter-spacing: 0.09em;
            text-transform: uppercase;
            color: #B9C3D1;
            margin: 0 0 6px 0 !important;
            padding-top: 2px;
        }
        .hero-title {
            font-size: 1.62rem !important;
            font-weight: 800 !important;
            line-height: 1.22 !important;
            margin: 0 0 6px 0 !important;
            padding: 0 !important;
            color: #FFFFFF !important;
        }
        .hero-subtitle {
            font-size: 0.89rem;
            color: #E2E8F0;
            margin: 0 !important;
        }
        .hero-badges {
            display: flex;
            flex-direction: column;
            align-items: flex-end;
            gap: 7px;
        }
        .hero-pill {
            display: inline-block;
            background: rgba(255, 255, 255, 0.14);
            border: 1px solid rgba(255, 255, 255, 0.26);
            color: #F8FAFC;
            padding: 5px 12px;
            border-radius: 999px;
            font-size: 0.76rem;
            font-weight: 600;
            white-space: nowrap;
        }

        /* Tarjetas KPI nativas st.metric con acabado ejecutivo */
        [data-testid="stMetric"] {
            background-color: #FFFFFF !important;
            border: 1px solid #DCE4F0 !important;
            border-top: 4px solid #1C4C9A !important;
            border-radius: 12px !important;
            padding: 15px 18px !important;
            box-shadow: 0 2px 10px rgba(15, 23, 42, 0.04) !important;
        }
        [data-testid="stMetricLabel"] p {
            font-size: 0.78rem !important;
            font-weight: 700 !important;
            text-transform: uppercase !important;
            letter-spacing: 0.04em !important;
            color: #475569 !important;
        }
        [data-testid="stMetricValue"] {
            font-size: 1.85rem !important;
            font-weight: 800 !important;
            color: #0F172A !important;
            font-variant-numeric: tabular-nums !important;
        }
        [data-testid="stMetricDelta"] svg {
            display: none !important;
        }
        [data-testid="stMetricDelta"] > div {
            display: inline-block !important;
            background-color: #EEF3FB !important;
            color: #1C4C9A !important;
            font-weight: 600 !important;
            font-size: 0.77rem !important;
            padding: 2px 9px !important;
            border-radius: 999px !important;
            margin-top: 2px !important;
        }

        /* Contenedores elevados blancos para las cuatro gráficas */
        .st-key-card_evolucion,
        .st-key-card_comparacion,
        .st-key-card_distribucion,
        .st-key-card_relacion {
            background-color: #FFFFFF !important;
            border: 1px solid #DCE4F0 !important;
            border-radius: 14px !important;
            padding: 14px 18px 6px 18px !important;
            box-shadow: 0 2px 12px rgba(15, 23, 42, 0.04) !important;
        }

        /* Encabezado analítico dentro de cada tarjeta de gráfica */
        .chart-kicker {
            display: flex;
            align-items: center;
            justify-content: space-between;
            border-bottom: 1px solid #EEF2F7;
            padding-bottom: 6px;
            margin-bottom: 6px;
        }
        .chart-badge {
            background-color: #EEF3FB;
            color: #1C4C9A;
            font-size: 0.7rem;
            font-weight: 800;
            letter-spacing: 0.06em;
            text-transform: uppercase;
            padding: 3px 9px;
            border-radius: 6px;
        }
        .chart-question {
            color: #64748B;
            font-size: 0.78rem;
            font-style: italic;
        }

        /* Tarjeta de estado en la barra lateral */
        .sidebar-brand {
            border-left: 4px solid #1C4C9A;
            padding-left: 10px;
            margin-bottom: 14px;
        }
        .sidebar-brand-sub {
            font-size: 0.7rem;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 0.07em;
            color: #1C4C9A;
        }
        .sidebar-brand-title {
            font-size: 1.08rem;
            font-weight: 800;
            color: #0F172A;
            margin: 1px 0 0 0;
        }
        .sidebar-status-box {
            background-color: #F4F7FB;
            border: 1px solid #DCE4F0;
            border-radius: 10px;
            padding: 11px 13px;
            font-size: 0.81rem;
            color: #334155;
            line-height: 1.5;
        }

        /* Pie de página técnico */
        .footer-note {
            margin-top: 14px;
            padding: 11px 16px;
            background-color: #FFFFFF;
            border: 1px solid #DCE4F0;
            border-left: 4px solid #B9C3D1;
            border-radius: 10px;
            font-size: 0.79rem;
            color: #475569;
        }
    </style>
    """,
    unsafe_allow_html=True,
)


# ==============================================================================
# FASE 3 Y MANEJO DE ERRORES: LECTURA SEGURA DEL TOKEN
# ==============================================================================
def obtener_token() -> str:
    """Obtiene el token desde st.secrets sin exponer llaves en el código."""
    try:
        TOKEN = st.secrets["mi_token"]
    except Exception:
        st.error(
            "⚠️ **No se encontró el token de acceso (`mi_token`).**\n\n"
            "Configura `.streamlit/secrets.toml` en tu computadora o la sección **Secrets** "
            "en Streamlit Cloud con el formato:\n\n"
            '```toml\nmi_token = "TU_LLAVE_DE_LA_NASA"\n```'
        )
        st.info(
            "Puedes obtener tu llave gratuita al instante y sin tarjeta de crédito en "
            "[https://api.nasa.gov/](https://api.nasa.gov/)."
        )
        st.stop()

    token_limpio = str(TOKEN).strip()
    if not token_limpio or token_limpio == "AQUI_VA_TU_TOKEN":
        st.error(
            "⚠️ **El token aún contiene el valor de ejemplo (`AQUI_VA_TU_TOKEN`) o está vacío.**\n\n"
            "Sustitúyelo por tu API Key personal gratuita de [https://api.nasa.gov/](https://api.nasa.gov/) "
            "en `.streamlit/secrets.toml` (local) o en **Secrets** (Streamlit Cloud)."
        )
        st.stop()

    if token_limpio.upper() == "DEMO_KEY":
        st.error(
            "⚠️ **Estás usando `DEMO_KEY`.**\n\n"
            "La llave de demostración se agota de inmediato en servidores compartidos. "
            "Solicita tu propia API Key gratuita al instante en [https://api.nasa.gov/](https://api.nasa.gov/) "
            "y asígnala a `mi_token`."
        )
        st.stop()

    return token_limpio


# ==============================================================================
# FASE 1 Y CACHÉ: CONSULTA A LA API NASA NeoWs CON @st.cache_data
# ==============================================================================
def clasificar_tamano(diametro_m: float) -> str:
    if diametro_m < 15:
        return "Muy pequeño (< 15 m)"
    if diametro_m < 40:
        return "Pequeño (15–40 m)"
    if diametro_m < 140:
        return "Mediano (40–140 m)"
    if diametro_m <= 300:
        return "Grande PHA (140–300 m)"
    return "Mayor (> 300 m)"


@st.cache_data(ttl=3600, show_spinner=False)
def consultar_asteroides_nasa(
    fecha_inicio_iso: str, fecha_fin_iso: str, token: str
) -> pd.DataFrame:
    """
    Consulta el endpoint /neo/rest/v1/feed de la NASA en ventanas de hasta 7 días
    y devuelve un DataFrame limpio con más de 200 registros.
    """
    inicio = date.fromisoformat(fecha_inicio_iso)
    fin = date.fromisoformat(fecha_fin_iso)

    url = "https://api.nasa.gov/neo/rest/v1/feed"
    registros: list[dict] = []

    cursor = inicio
    with requests.Session() as sesion:
        while cursor <= fin:
            fin_bloque = min(cursor + timedelta(days=6), fin)
            params = {
                "start_date": cursor.isoformat(),
                "end_date": fin_bloque.isoformat(),
                "api_key": token,
            }
            respuesta = sesion.get(url, params=params, timeout=20)

            if respuesta.status_code in (401, 403):
                raise PermissionError(
                    "La API de la NASA rechazó el token (`HTTP 403`). Verifica que `mi_token` "
                    "esté bien copiado y sin espacios extra."
                )
            if respuesta.status_code == 429:
                raise RuntimeError(
                    "Se alcanzó temporalmente el límite de peticiones por hora (`HTTP 429`). "
                    "Intenta de nuevo en unos minutos."
                )
            if respuesta.status_code != 200:
                raise RuntimeError(
                    f"La API de la NASA respondió con un estado inesperado (`HTTP {respuesta.status_code}`)."
                )

            datos = respuesta.json()
            objetos_por_fecha = datos.get("near_earth_objects", {})

            for fecha_clave, lista_asteroides in objetos_por_fecha.items():
                for ast in lista_asteroides:
                    diam_metros = ast.get("estimated_diameter", {}).get("meters", {})
                    d_min = diam_metros.get("estimated_diameter_min")
                    d_max = diam_metros.get("estimated_diameter_max")

                    acercamientos = ast.get("close_approach_data", [])
                    acercamiento_tierra = next(
                        (
                            ca
                            for ca in acercamientos
                            if ca.get("orbiting_body") == "Earth"
                        ),
                        acercamientos[0] if acercamientos else None,
                    )
                    if not acercamiento_tierra or d_min is None or d_max is None:
                        continue

                    vel_dict = acercamiento_tierra.get("relative_velocity", {})
                    dist_dict = acercamiento_tierra.get("miss_distance", {})

                    registros.append(
                        {
                            "id_asteroide": str(ast.get("id", "")).strip(),
                            "nombre": str(ast.get("name", "")).strip(),
                            "fecha": acercamiento_tierra.get(
                                "close_approach_date", fecha_clave
                            ),
                            "diametro_m": (float(d_min) + float(d_max)) / 2.0,
                            "velocidad_kms": pd.to_numeric(
                                vel_dict.get("kilometers_per_second"), errors="coerce"
                            ),
                            "distancia_ld": pd.to_numeric(
                                dist_dict.get("lunar"), errors="coerce"
                            ),
                            "distancia_mkm": pd.to_numeric(
                                dist_dict.get("kilometers"), errors="coerce"
                            )
                            / 1_000_000.0,
                            "magnitud_h": pd.to_numeric(
                                ast.get("absolute_magnitude_h"), errors="coerce"
                            ),
                            "es_peligroso": bool(
                                ast.get("is_potentially_hazardous_asteroid", False)
                            ),
                        }
                    )

            cursor = fin_bloque + timedelta(days=1)

    if not registros:
        return pd.DataFrame()

    df = pd.DataFrame(registros)
    df["fecha"] = pd.to_datetime(df["fecha"], errors="coerce")

    columnas_criticas = [
        "id_asteroide",
        "fecha",
        "diametro_m",
        "velocidad_kms",
        "distancia_ld",
        "magnitud_h",
    ]
    df = df.dropna(subset=columnas_criticas).copy()
    df = df[
        (df["diametro_m"] > 0)
        & (df["velocidad_kms"] > 0)
        & (df["distancia_ld"] > 0)
    ].copy()
    df = df.drop_duplicates(subset=["id_asteroide", "fecha"]).sort_values("fecha")

    df["categoria_tamano"] = df["diametro_m"].apply(clasificar_tamano)
    df["nivel_riesgo"] = np.where(
        df["es_peligroso"],
        "Potencialmente peligroso (PHA)",
        "Vigilancia estándar (no PHA)",
    )
    return df.reset_index(drop=True)


def configurar_estilo_altair(chart: alt.Chart, altura: int = 305) -> alt.Chart:
    """Aplica tipografía limpia y ejes refinados respetando estrictamente la paleta del curso."""
    return (
        chart.properties(height=altura, background="transparent")
        .configure_view(strokeWidth=0)
        .configure_axis(
            labelFontSize=11,
            titleFontSize=11.5,
            titleFontWeight="bold",
            titleColor="#1E293B",
            labelColor="#475569",
            titlePadding=8,
            gridColor="#EDF2F7",
            domainColor="#B9C3D1",
            tickColor="#B9C3D1",
        )
        .configure_title(
            fontSize=14.5,
            fontWeight="bold",
            color="#0F172A",
            subtitleFontSize=11.5,
            subtitleColor="#475569",
            anchor="start",
            offset=8,
        )
        .configure_legend(
            titleFontSize=11,
            labelFontSize=11,
            titleFontWeight="bold",
            titleColor="#1E293B",
            labelColor="#334155",
            labelLimit=340,
            orient="top",
            offset=6,
            symbolSize=95,
        )
    )


def encabezado_tarjeta(etiqueta: str, pregunta: str) -> None:
    st.markdown(
        f'<div class="chart-kicker"><span class="chart-badge">{etiqueta}</span>'
        f'<span class="chart-question">{pregunta}</span></div>',
        unsafe_allow_html=True,
    )


# ==============================================================================
# ENCABEZADO HERO Y CARGA DE DATOS
# ==============================================================================
st.markdown(
    '<div class="hero-banner">'
    '<div class="hero-top-row">'
    '<div>'
    '<div class="hero-eyebrow">Observatorio de Defensa Planetaria · NASA JPL NeoWs · IDIA224</div>'
    '<div class="hero-title">☄️ Vigilancia de Asteroides Cercanos a la Tierra</div>'
    '<p class="hero-subtitle">Análisis interactivo de trayectorias, velocidades de encuentro y umbrales de riesgo orbital</p>'
    '</div>'
    '<div class="hero-badges">'
    '<span class="hero-pill">📅 Campaña: 10 sep – 11 nov 2024</span>'
    '<span class="hero-pill">⚡ API REST JSON · @st.cache_data</span>'
    '</div>'
    '</div>'
    '</div>',
    unsafe_allow_html=True,
)

TOKEN = obtener_token()
df_limpio = pd.DataFrame()

try:
    with st.spinner("Consultando telemetría orbital en la API oficial de la NASA..."):
        df_limpio = consultar_asteroides_nasa(
            FECHA_INICIO_BASE.isoformat(),
            FECHA_FIN_BASE.isoformat(),
            TOKEN,
        )
except PermissionError as err_permiso:
    st.error(f"🔑 **Error de autenticación con la API:** {err_permiso}")
    st.stop()
except requests.exceptions.RequestException:
    st.error(
        "🌐 **No fue posible conectar con la API de la NASA.**\n\n"
        "Revisa tu conexión a internet o intenta nuevamente en unos segundos."
    )
    st.stop()
except Exception as err_general:
    st.error(f"⚠️ **Ocurrió un problema al procesar la respuesta de la API:** {err_general}")
    st.stop()

if df_limpio.empty:
    st.warning("La API respondió correctamente, pero no devolvió registros válidos tras la limpieza.")
    st.stop()

# ==============================================================================
# BARRA LATERAL: CONTROLES INTERACTIVOS FUNCIONALES
# ==============================================================================
with st.sidebar:
    st.markdown(
        """
        <div class="sidebar-brand">
            <div class="sidebar-brand-sub">Panel de exploración</div>
            <div class="sidebar-brand-title">Filtros orbitales</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.caption(
        "Ajusta los controles para recalcular en vivo las métricas y las cuatro visualizaciones."
    )

    fecha_min_datos = df_limpio["fecha"].min().date()
    fecha_max_datos = df_limpio["fecha"].max().date()

    rango_fechas = st.date_input(
        "1. Ventana de fechas",
        value=(fecha_min_datos, fecha_max_datos),
        min_value=fecha_min_datos,
        max_value=fecha_max_datos,
    )

    if isinstance(rango_fechas, (tuple, list)) and len(rango_fechas) == 2:
        fecha_sel_inicio, fecha_sel_fin = rango_fechas
    elif isinstance(rango_fechas, (tuple, list)) and len(rango_fechas) == 1:
        fecha_sel_inicio = fecha_sel_fin = rango_fechas[0]
    else:
        fecha_sel_inicio = fecha_sel_fin = rango_fechas

    categorias_disponibles = [
        cat for cat in ORDEN_CATEGORIAS if cat in df_limpio["categoria_tamano"].unique()
    ]
    categorias_seleccionadas = st.multiselect(
        "2. Categoría de tamaño (m)",
        options=categorias_disponibles,
        default=categorias_disponibles,
    )

    dist_max_global = float(np.ceil(df_limpio["distancia_ld"].max()))
    distancia_max_ld = st.slider(
        "3. Distancia máxima de paso (LD)",
        min_value=1.0,
        max_value=dist_max_global,
        value=dist_max_global,
        step=1.0,
        help="1 distancia lunar (LD) equivale a 384,400 km (distancia media Tierra-Luna).",
    )

    filtro_riesgo = st.radio(
        "4. Clasificación de riesgo NASA",
        options=[
            "Todos los asteroides",
            "Solo potencialmente peligrosos (PHA)",
            "Solo vigilancia estándar (no PHA)",
        ],
        index=0,
    )

# Aplicación real de los cuatro controles sobre el DataFrame
mascara = (
    (df_limpio["fecha"].dt.date >= fecha_sel_inicio)
    & (df_limpio["fecha"].dt.date <= fecha_sel_fin)
    & (df_limpio["categoria_tamano"].isin(categorias_seleccionadas))
    & (df_limpio["distancia_ld"] <= distancia_max_ld)
)

if filtro_riesgo == "Solo potencialmente peligrosos (PHA)":
    mascara = mascara & df_limpio["es_peligroso"]
elif filtro_riesgo == "Solo vigilancia estándar (no PHA)":
    mascara = mascara & (~df_limpio["es_peligroso"])

df_filtrado = df_limpio.loc[mascara].copy()
pct_muestra = (len(df_filtrado) / len(df_limpio)) * 100.0

with st.sidebar:
    st.markdown(
        f"""
        <div class="sidebar-status-box">
            <strong>Muestra activa:</strong> {len(df_filtrado):,} de {len(df_limpio):,} ({pct_muestra:.0f}%)<br>
            <strong>Días cubiertos:</strong> {(fecha_sel_fin - fecha_sel_inicio).days + 1} días<br>
            <strong>Caché API:</strong> Activa (TTL 60 min)
        </div>
        """,
        unsafe_allow_html=True,
    )

if df_filtrado.empty:
    st.warning(
        "🔎 **No hay asteroides que cumplan los filtros seleccionados.**\n\n"
        "Amplía el rango de fechas, incrementa el límite de distancias lunares (LD) "
        "o activa más categorías de tamaño en la barra lateral."
    )
    st.stop()

# ==============================================================================
# INDICADORES ARRIBA (4 TARJETAS st.metric)
# ==============================================================================
dias_unicos = max(df_filtrado["fecha"].dt.date.nunique(), 1)
promedio_diario = len(df_filtrado) / dias_unicos
dist_min_actual = float(df_filtrado["distancia_ld"].min())
dist_min_km = float(df_filtrado.loc[df_filtrado["distancia_ld"].idxmin(), "distancia_mkm"])
vel_mediana = float(df_filtrado["velocidad_kms"].median())
vel_maxima = float(df_filtrado["velocidad_kms"].max())
total_pha = int(df_filtrado["es_peligroso"].sum())
pct_pha = (total_pha / len(df_filtrado)) * 100.0

col_m1, col_m2, col_m3, col_m4 = st.columns(4, gap="medium")
col_m1.metric(
    label="Asteroides detectados",
    value=f"{len(df_filtrado):,}",
    delta=f"Promedio: {promedio_diario:.1f} objetos/día",
    delta_color="off",
)
col_m2.metric(
    label="Acercamiento más próximo",
    value=f"{dist_min_actual:.2f} LD",
    delta=f"Equivale a {dist_min_km:.2f} M km",
    delta_color="off",
)
col_m3.metric(
    label="Velocidad relativa mediana",
    value=f"{vel_mediana:.1f} km/s",
    delta=f"Pico máximo: {vel_maxima:.1f} km/s",
    delta_color="off",
)
col_m4.metric(
    label="Objetos peligrosos (PHA)",
    value=f"{total_pha:,}",
    delta=f"{pct_pha:.1f}% de la muestra visible",
    delta_color="off",
)

st.markdown("<div style='height: 10px;'></div>", unsafe_allow_html=True)

# ==============================================================================
# FILA 1: GRÁFICA 1 (EVOLUCIÓN) Y GRÁFICA 2 (COMPARACIÓN)
# ==============================================================================
fila1_izq, fila1_der = st.columns(2, gap="medium")

# --- 1. EVOLUCIÓN: ¿Cómo cambió esto con el tiempo? ---
serie_diaria = (
    df_filtrado.groupby("fecha", as_index=False)
    .agg(asteroides=("id_asteroide", "count"))
    .sort_values("fecha")
)
idx_pico = serie_diaria["asteroides"].idxmax()
fecha_pico = serie_diaria.loc[idx_pico, "fecha"]
conteo_pico = int(serie_diaria.loc[idx_pico, "asteroides"])
serie_diaria["es_pico"] = serie_diaria.index == idx_pico
serie_diaria["media_periodo"] = promedio_diario

meses_es = {
    1: "ene", 2: "feb", 3: "mar", 4: "abr", 5: "may", 6: "jun",
    7: "jul", 8: "ago", 9: "sep", 10: "oct", 11: "nov", 12: "dic",
}
fecha_pico_txt = f"{fecha_pico.day} {meses_es[fecha_pico.month]} {fecha_pico.year}"

if len(serie_diaria) > 1:
    titulo_evolucion = (
        f"El flujo diario alcanzó su máximo el {fecha_pico_txt} con {conteo_pico} asteroides"
    )
else:
    titulo_evolucion = (
        f"El {fecha_pico_txt} se registraron {conteo_pico} asteroides cercanos a la Tierra"
    )

area_sombra = (
    alt.Chart(serie_diaria)
    .mark_area(color=COLOR_CONTEXTO, opacity=0.20)
    .encode(
        x=alt.X(
            "fecha:T",
            title="Fecha de máximo acercamiento (día)",
            axis=alt.Axis(format="%d %b", grid=False),
        ),
        y=alt.Y(
            "asteroides:Q",
            title="Frecuencia diaria (número de asteroides)",
            scale=alt.Scale(domain=[0, max(conteo_pico * 1.18, 5)]),
        ),
    )
)

linea_base = (
    alt.Chart(serie_diaria)
    .mark_line(color=COLOR_CONTEXTO, strokeWidth=2.3)
    .encode(x="fecha:T", y="asteroides:Q")
)

regla_promedio = (
    alt.Chart(pd.DataFrame({"media": [promedio_diario]}))
    .mark_rule(color="#64748B", strokeDash=[5, 4], strokeWidth=1.2, opacity=0.75)
    .encode(y="media:Q")
)

puntos_contexto = (
    alt.Chart(serie_diaria[~serie_diaria["es_pico"]])
    .mark_circle(size=42, color=COLOR_CONTEXTO, opacity=0.95)
    .encode(
        x="fecha:T",
        y="asteroides:Q",
        tooltip=[
            alt.Tooltip("fecha:T", title="Fecha", format="%Y-%m-%d"),
            alt.Tooltip("asteroides:Q", title="Asteroides (objetos)"),
        ],
    )
)

punto_pico = (
    alt.Chart(serie_diaria[serie_diaria["es_pico"]])
    .mark_circle(
        size=185, color=COLOR_DESTACADO, opacity=1.0, stroke="#FFFFFF", strokeWidth=2
    )
    .encode(
        x="fecha:T",
        y="asteroides:Q",
        tooltip=[
            alt.Tooltip("fecha:T", title="Día récord", format="%Y-%m-%d"),
            alt.Tooltip("asteroides:Q", title="Máximo diario (objetos)"),
        ],
    )
)

etiqueta_pico = (
    alt.Chart(serie_diaria[serie_diaria["es_pico"]])
    .mark_text(
        align="center",
        baseline="bottom",
        dy=-11,
        fontWeight="bold",
        fontSize=11.5,
        color=COLOR_DESTACADO,
    )
    .encode(
        x="fecha:T",
        y="asteroides:Q",
        text=alt.Text("asteroides:Q", format="d"),
    )
)

grafica_evolucion = configurar_estilo_altair(
    (
        area_sombra
        + regla_promedio
        + linea_base
        + puntos_contexto
        + punto_pico
        + etiqueta_pico
    ).properties(
        title=alt.TitleParams(
            text=titulo_evolucion,
            subtitle=(
                f"Línea punteada: promedio de {promedio_diario:.1f} objetos/día · "
                "Punto azul: pico máximo del periodo"
            ),
        )
    )
)

with fila1_izq:
    with st.container(border=True, key="card_evolucion"):
        encabezado_tarjeta("01 · Evolución", "¿Cómo cambió esto con el tiempo?")
        st.altair_chart(grafica_evolucion, width="stretch", theme=None)

# --- 2. COMPARACIÓN: ¿Qué grupo tiene más? ¿Cuál se comporta distinto? ---
conteo_grupos = (
    df_filtrado.groupby("categoria_tamano", as_index=False)
    .agg(
        cantidad=("id_asteroide", "count"),
        velocidad_mediana=("velocidad_kms", "median"),
    )
)
conteo_grupos["orden"] = conteo_grupos["categoria_tamano"].map(
    {cat: idx for idx, cat in enumerate(ORDEN_CATEGORIAS)}
)
conteo_grupos = conteo_grupos.sort_values("orden").reset_index(drop=True)
conteo_grupos["porcentaje"] = (conteo_grupos["cantidad"] / len(df_filtrado)) * 100.0
conteo_grupos["etiqueta_barra"] = conteo_grupos.apply(
    lambda r: f"{int(r['cantidad'])} ({r['porcentaje']:.1f}%)", axis=1
)

idx_lider = conteo_grupos["cantidad"].idxmax()
grupo_lider = str(conteo_grupos.loc[idx_lider, "categoria_tamano"])
cant_lider = int(conteo_grupos.loc[idx_lider, "cantidad"])
pct_lider = float(conteo_grupos.loc[idx_lider, "porcentaje"])
conteo_grupos["destacado"] = np.where(
    conteo_grupos["categoria_tamano"] == grupo_lider, "Líder", "Contexto"
)

barras_comp = (
    alt.Chart(conteo_grupos)
    .mark_bar(cornerRadiusEnd=5, height=27)
    .encode(
        x=alt.X(
            "cantidad:Q",
            title="Asteroides observados (número de objetos)",
            scale=alt.Scale(domain=[0, max(cant_lider * 1.26, 5)]),
        ),
        y=alt.Y(
            "categoria_tamano:N",
            sort=ORDEN_CATEGORIAS,
            title="Categoría de diámetro estimado (rango en m)",
            axis=alt.Axis(grid=False),
        ),
        color=alt.Color(
            "destacado:N",
            scale=alt.Scale(
                domain=["Líder", "Contexto"],
                range=[COLOR_DESTACADO, COLOR_CONTEXTO],
            ),
            legend=None,
        ),
        tooltip=[
            alt.Tooltip("categoria_tamano:N", title="Categoría"),
            alt.Tooltip("cantidad:Q", title="Cantidad (objetos)"),
            alt.Tooltip("porcentaje:Q", title="Participación (%)", format=".1f"),
            alt.Tooltip(
                "velocidad_mediana:Q", title="Velocidad mediana (km/s)", format=".1f"
            ),
        ],
    )
)

texto_comp = (
    alt.Chart(conteo_grupos)
    .mark_text(align="left", baseline="middle", dx=7, fontSize=11, fontWeight="bold")
    .encode(
        x="cantidad:Q",
        y=alt.Y("categoria_tamano:N", sort=ORDEN_CATEGORIAS),
        text="etiqueta_barra:N",
        color=alt.Color(
            "destacado:N",
            scale=alt.Scale(
                domain=["Líder", "Contexto"],
                range=[COLOR_DESTACADO, "#475569"],
            ),
            legend=None,
        ),
    )
)

grafica_comparacion = configurar_estilo_altair(
    (barras_comp + texto_comp).properties(
        title=alt.TitleParams(
            text=f"'{grupo_lider}' lidera con {cant_lider} asteroides ({pct_lider:.1f}% del total)",
            subtitle="Los objetos < 15 m son difíciles de captar de lejos; los > 300 m son escasos en órbita",
        )
    )
)

with fila1_der:
    with st.container(border=True, key="card_comparacion"):
        encabezado_tarjeta(
            "02 · Comparación", "¿Qué grupo tiene más? ¿Cuál se comporta distinto?"
        )
        st.altair_chart(grafica_comparacion, width="stretch", theme=None)

st.markdown("<div style='height: 6px;'></div>", unsafe_allow_html=True)

# ==============================================================================
# FILA 2: GRÁFICA 3 (DISTRIBUCIÓN) Y GRÁFICA 4 (RELACIÓN)
# ==============================================================================
fila2_izq, fila2_der = st.columns(2, gap="medium")

# --- 3. DISTRIBUCIÓN: ¿Cómo se reparten los valores? ¿Hay casos extremos? ---
velocidades = df_filtrado["velocidad_kms"].to_numpy()
p90_vel = float(np.percentile(velocidades, 90))
num_bins = min(max(int(np.sqrt(len(velocidades))) + 4, 8), 18)
conteos_hist, bordes_hist = np.histogram(velocidades, bins=num_bins)

df_hist = pd.DataFrame(
    {
        "bin_inicio": bordes_hist[:-1],
        "bin_fin": bordes_hist[1:],
        "frecuencia": conteos_hist,
    }
)
df_hist["zona"] = np.where(
    df_hist["bin_fin"] > p90_vel,
    "Casos extremos (≥ P90)",
    "Rango habitual (< P90)",
)

if len(velocidades) >= 5 and p90_vel > float(velocidades.min()):
    titulo_distribucion = (
        f"La velocidad mediana es {vel_mediana:.1f} km/s; el 10% extremo supera {p90_vel:.1f} km/s"
    )
else:
    titulo_distribucion = (
        f"Las velocidades se concentran en torno a {vel_mediana:.1f} km/s (máx. {vel_maxima:.1f} km/s)"
    )

barras_hist = (
    alt.Chart(df_hist)
    .mark_bar(stroke="#FFFFFF", strokeWidth=1.2)
    .encode(
        x=alt.X(
            "bin_inicio:Q",
            title="Velocidad relativa respecto a la Tierra (km/s)",
            axis=alt.Axis(grid=False),
        ),
        x2="bin_fin:Q",
        y=alt.Y(
            "frecuencia:Q",
            title="Frecuencia (número de asteroides)",
            scale=alt.Scale(domain=[0, max(int(conteos_hist.max()) * 1.18, 5)]),
        ),
        y2=alt.datum(0),
        color=alt.Color(
            "zona:N",
            title="Segmento de velocidad",
            scale=alt.Scale(
                domain=["Rango habitual (< P90)", "Casos extremos (≥ P90)"],
                range=[COLOR_CONTEXTO, COLOR_DESTACADO],
            ),
        ),
        tooltip=[
            alt.Tooltip("bin_inicio:Q", title="Desde (km/s)", format=".1f"),
            alt.Tooltip("bin_fin:Q", title="Hasta (km/s)", format=".1f"),
            alt.Tooltip("frecuencia:Q", title="Asteroides (objetos)"),
            alt.Tooltip("zona:N", title="Clasificación"),
        ],
    )
)

regla_mediana = (
    alt.Chart(pd.DataFrame({"mediana": [vel_mediana]}))
    .mark_rule(color="#334155", strokeDash=[5, 4], strokeWidth=1.5)
    .encode(x="mediana:Q")
)

texto_mediana = (
    alt.Chart(
        pd.DataFrame(
            {
                "mediana": [vel_mediana],
                "y_pos": [max(int(conteos_hist.max()) * 1.07, 4)],
                "etiqueta": [f"Mediana: {vel_mediana:.1f} km/s"],
            }
        )
    )
    .mark_text(align="left", dx=6, fontSize=10.5, fontWeight="bold", color="#334155")
    .encode(x="mediana:Q", y="y_pos:Q", text="etiqueta:N")
)

grafica_distribucion = configurar_estilo_altair(
    (barras_hist + regla_mediana + texto_mediana).properties(
        title=alt.TitleParams(
            text=titulo_distribucion,
            subtitle=(
                f"Rango completo observado: de {velocidades.min():.1f} a {vel_maxima:.1f} km/s"
            ),
        )
    )
)

with fila2_izq:
    with st.container(border=True, key="card_distribucion"):
        encabezado_tarjeta(
            "03 · Distribución", "¿Cómo se reparten los valores? ¿Hay casos extremos?"
        )
        st.altair_chart(grafica_distribucion, width="stretch", theme=None)

# --- 4. RELACIÓN: ¿Estas dos variables se mueven juntas? ---
if len(df_filtrado) >= 3 and df_filtrado["distancia_ld"].nunique() > 1:
    corr_spearman = float(
        df_filtrado["distancia_ld"].rank().corr(df_filtrado["diametro_m"].rank())
    )
else:
    corr_spearman = 0.0

if abs(corr_spearman) >= 0.25:
    sentido = "aumenta" if corr_spearman > 0 else "disminuye"
    titulo_relacion = (
        f"Al crecer la distancia {sentido} el diámetro observado (ρ = {corr_spearman:.2f})"
    )
elif total_pha > 0:
    titulo_relacion = (
        f"Distancia y tamaño no se mueven juntos (ρ = {corr_spearman:.2f}); "
        f"los {total_pha} PHA superan ~140 m"
    )
else:
    titulo_relacion = (
        f"El tamaño es independiente de la distancia de paso (ρ = {corr_spearman:.2f})"
    )

df_rel_no_pha = df_filtrado[~df_filtrado["es_peligroso"]]
df_rel_pha = df_filtrado[df_filtrado["es_peligroso"]]

escala_riesgo = alt.Scale(
    domain=[
        "Vigilancia estándar (no PHA)",
        "Potencialmente peligroso (PHA)",
    ],
    range=[COLOR_CONTEXTO, COLOR_DESTACADO],
)

capa_no_pha = (
    alt.Chart(df_rel_no_pha)
    .mark_circle(size=52, opacity=0.68)
    .encode(
        x=alt.X(
            "distancia_ld:Q",
            title="Distancia mínima a la Tierra (distancias lunares, LD)",
        ),
        y=alt.Y(
            "diametro_m:Q",
            title="Diámetro estimado medio (m, escala log)",
            scale=alt.Scale(type="log"),
        ),
        color=alt.Color(
            "nivel_riesgo:N",
            title="Clasificación NASA",
            scale=escala_riesgo,
        ),
        tooltip=[
            alt.Tooltip("nombre:N", title="Asteroide"),
            alt.Tooltip("fecha:T", title="Fecha", format="%Y-%m-%d"),
            alt.Tooltip("distancia_ld:Q", title="Distancia mínima (LD)", format=".2f"),
            alt.Tooltip("diametro_m:Q", title="Diámetro medio (m)", format=".1f"),
            alt.Tooltip("velocidad_kms:Q", title="Velocidad (km/s)", format=".1f"),
            alt.Tooltip("nivel_riesgo:N", title="Clasificación"),
        ],
    )
)

capa_pha = (
    alt.Chart(df_rel_pha)
    .mark_circle(size=96, opacity=0.95, stroke="#FFFFFF", strokeWidth=1.0)
    .encode(
        x="distancia_ld:Q",
        y=alt.Y("diametro_m:Q", scale=alt.Scale(type="log")),
        color=alt.Color(
            "nivel_riesgo:N",
            title="Clasificación NASA",
            scale=escala_riesgo,
        ),
        tooltip=[
            alt.Tooltip("nombre:N", title="Asteroide PHA"),
            alt.Tooltip("fecha:T", title="Fecha", format="%Y-%m-%d"),
            alt.Tooltip("distancia_ld:Q", title="Distancia mínima (LD)", format=".2f"),
            alt.Tooltip("diametro_m:Q", title="Diámetro medio (m)", format=".1f"),
            alt.Tooltip("velocidad_kms:Q", title="Velocidad (km/s)", format=".1f"),
            alt.Tooltip("nivel_riesgo:N", title="Clasificación"),
        ],
    )
)

umbral_pha_linea = (
    alt.Chart(pd.DataFrame({"umbral_m": [140.0]}))
    .mark_rule(color=COLOR_DESTACADO, strokeDash=[5, 4], strokeWidth=1.2, opacity=0.65)
    .encode(y=alt.Y("umbral_m:Q", scale=alt.Scale(type="log")))
)

grafica_relacion = configurar_estilo_altair(
    (umbral_pha_linea + capa_no_pha + capa_pha).properties(
        title=alt.TitleParams(
            text=titulo_relacion,
            subtitle=(
                "Escala logarítmica · Línea punteada: umbral de ~140 m que separa a los objetos PHA"
            ),
        )
    )
)

with fila2_der:
    with st.container(border=True, key="card_relacion"):
        encabezado_tarjeta(
            "04 · Relación", "¿Estas dos variables se mueven juntas?"
        )
        st.altair_chart(grafica_relacion, width="stretch", theme=None)

# ==============================================================================
# PIE DE PÁGINA METODOLÓGICO
# ==============================================================================
st.markdown(
    '<div class="footer-note">'
    '<strong>Nota metodológica y fuente:</strong> Datos obtenidos en tiempo real desde '
    '<em>NASA Jet Propulsion Laboratory (JPL) · Near Earth Object Web Service (NeoWs)</em>. '
    'Una distancia lunar (<strong>1 LD</strong>) equivale a <strong>384,400 km</strong>. '
    'La NASA cataloga como <strong>Asteroide Potencialmente Peligroso (PHA)</strong> a todo cuerpo mayor a '
    '~140 m cuya órbita mínima de intersección terrestre sea inferior a 19.5 LD (0.05 UA).'
    '</div>',
    unsafe_allow_html=True,
)
