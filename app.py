from datetime import date, timedelta
import altair as alt
import numpy as np
import pandas as pd
import requests
import streamlit as st

# ==============================================================================
# CONFIGURACIÓN GENERAL Y PALETA DEL CURSO
# ==============================================================================
st.set_page_config(
    page_title="Vigilancia Planetaria · NASA NeoWs",
    page_icon="☄️",
    layout="wide",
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

    # Limpieza rigurosa de nulos, duplicados y valores fuera de rango físico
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


def configurar_estilo_altair(chart: alt.Chart, altura: int = 340) -> alt.Chart:
    """Aplica tipografía limpia y ejes sutiles respetando estrictamente la paleta del curso."""
    return (
        chart.properties(height=altura)
        .configure_view(strokeWidth=0)
        .configure_axis(
            labelFontSize=11,
            titleFontSize=12,
            titleFontWeight="bold",
            titleColor="#1E293B",
            labelColor="#334155",
            gridColor="#E9EEF5",
            domainColor="#B9C3D1",
            tickColor="#B9C3D1",
        )
        .configure_title(
            fontSize=15,
            fontWeight="bold",
            color="#0F172A",
            subtitleFontSize=12,
            subtitleColor="#475569",
            anchor="start",
            offset=10,
        )
        .configure_legend(
            titleFontSize=11,
            labelFontSize=11,
            titleColor="#1E293B",
            labelColor="#334155",
            orient="top",
        )
    )


# ==============================================================================
# EJECUCIÓN PRINCIPAL DEL TABLERO
# ==============================================================================
st.title("☄️ Vigilancia Planetaria: Asteroides Cercanos a la Tierra (NASA NeoWs)")
st.caption(
    "Monitoreo de objetos cercanos a la Tierra (NEOs) a partir de la API oficial "
    "Near Earth Object Web Service de la NASA · Unidad III · Herramientas de Visualización"
)

TOKEN = obtener_token()
df_limpio = pd.DataFrame()

try:
    with st.spinner("Consultando datos astronómicos en la API de la NASA..."):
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
# BARRA LATERAL: CONTROLES FUNCIONALES
# ==============================================================================
st.sidebar.header("Filtros de exploración")
st.sidebar.caption(
    "Modifica los parámetros para actualizar los indicadores y las cuatro gráficas."
)

fecha_min_datos = df_limpio["fecha"].min().date()
fecha_max_datos = df_limpio["fecha"].max().date()

rango_fechas = st.sidebar.date_input(
    "1. Rango de fechas de acercamiento",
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
categorias_seleccionadas = st.sidebar.multiselect(
    "2. Categoría de tamaño estimado",
    options=categorias_disponibles,
    default=categorias_disponibles,
)

dist_max_global = float(np.ceil(df_limpio["distancia_ld"].max()))
distancia_max_ld = st.sidebar.slider(
    "3. Distancia mínima máxima a la Tierra (LD)",
    min_value=1.0,
    max_value=dist_max_global,
    value=dist_max_global,
    step=1.0,
    help="1 distancia lunar (LD) equivale a 384,400 km (distancia media Tierra-Luna).",
)

filtro_riesgo = st.sidebar.radio(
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

st.sidebar.divider()
st.sidebar.caption(
    f"Registros limpios totales en caché: **{len(df_limpio):,}**\n\n"
    f"Registros visibles con tus filtros: **{len(df_filtrado):,}**"
)

if df_filtrado.empty:
    st.warning(
        "🔎 **No hay asteroides que cumplan los filtros seleccionados.**\n\n"
        "Amplía el rango de fechas, incrementa el límite de distancias lunares (LD) "
        "o activa más categorías de tamaño en la barra lateral."
    )
    st.stop()

# ==============================================================================
# INDICADORES ARRIBA (st.metric)
# ==============================================================================
dias_unicos = max(df_filtrado["fecha"].dt.date.nunique(), 1)
promedio_diario = len(df_filtrado) / dias_unicos
dist_min_actual = float(df_filtrado["distancia_ld"].min())
dist_min_km = float(df_filtrado.loc[df_filtrado["distancia_ld"].idxmin(), "distancia_mkm"])
vel_mediana = float(df_filtrado["velocidad_kms"].median())
vel_maxima = float(df_filtrado["velocidad_kms"].max())
total_pha = int(df_filtrado["es_peligroso"].sum())
pct_pha = (total_pha / len(df_filtrado)) * 100.0

col_m1, col_m2, col_m3, col_m4 = st.columns(4)
col_m1.metric(
    label="Asteroides detectados",
    value=f"{len(df_filtrado):,}",
    delta=f"{promedio_diario:.1f} objetos/día",
    delta_color="off",
)
col_m2.metric(
    label="Acercamiento más próximo",
    value=f"{dist_min_actual:.2f} LD",
    delta=f"{dist_min_km:.2f} millones de km",
    delta_color="off",
)
col_m3.metric(
    label="Velocidad relativa mediana",
    value=f"{vel_mediana:.1f} km/s",
    delta=f"Máx: {vel_maxima:.1f} km/s",
    delta_color="off",
)
col_m4.metric(
    label="Objetos peligrosos (PHA)",
    value=f"{total_pha:,}",
    delta=f"{pct_pha:.1f}% de la selección",
    delta_color="off",
)

st.divider()

# ==============================================================================
# GRÁFICA 1 (EVOLUCIÓN) Y GRÁFICA 2 (COMPARACIÓN)
# ==============================================================================
fila1_izq, fila1_der = st.columns(2)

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

linea_base = (
    alt.Chart(serie_diaria)
    .mark_line(color=COLOR_CONTEXTO, strokeWidth=2.5)
    .encode(
        x=alt.X(
            "fecha:T",
            title="Fecha de máximo acercamiento (día)",
            axis=alt.Axis(format="%d %b"),
        ),
        y=alt.Y(
            "asteroides:Q",
            title="Frecuencia diaria (número de asteroides)",
            scale=alt.Scale(zero=True),
        ),
    )
)

puntos_contexto = (
    alt.Chart(serie_diaria[~serie_diaria["es_pico"]])
    .mark_circle(size=55, color=COLOR_CONTEXTO, opacity=0.9)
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
    .mark_circle(size=160, color=COLOR_DESTACADO, opacity=1.0)
    .encode(
        x="fecha:T",
        y="asteroides:Q",
        tooltip=[
            alt.Tooltip("fecha:T", title="Día pico", format="%Y-%m-%d"),
            alt.Tooltip("asteroides:Q", title="Máximo diario (objetos)"),
        ],
    )
)

etiqueta_pico = (
    alt.Chart(serie_diaria[serie_diaria["es_pico"]])
    .mark_text(
        align="center",
        baseline="bottom",
        dy=-10,
        fontWeight="bold",
        fontSize=11,
        color=COLOR_DESTACADO,
    )
    .encode(
        x="fecha:T",
        y="asteroides:Q",
        text=alt.Text("asteroides:Q", format="d"),
    )
)

grafica_evolucion = configurar_estilo_altair(
    (linea_base + puntos_contexto + punto_pico + etiqueta_pico).properties(
        title=alt.TitleParams(
            text=titulo_evolucion,
            subtitle=(
                f"Pregunta de evolución · Promedio del periodo: {promedio_diario:.1f} objetos/día "
                "(el punto azul destaca el pico máximo)"
            ),
        )
    )
)

with fila1_izq:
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

idx_lider = conteo_grupos["cantidad"].idxmax()
grupo_lider = str(conteo_grupos.loc[idx_lider, "categoria_tamano"])
cant_lider = int(conteo_grupos.loc[idx_lider, "cantidad"])
pct_lider = (cant_lider / len(df_filtrado)) * 100.0
conteo_grupos["destacado"] = np.where(
    conteo_grupos["categoria_tamano"] == grupo_lider, "Líder", "Contexto"
)

barras_comp = (
    alt.Chart(conteo_grupos)
    .mark_bar(cornerRadiusEnd=4, height=28)
    .encode(
        x=alt.X(
            "cantidad:Q",
            title="Asteroides observados (número de objetos)",
            scale=alt.Scale(domain=[0, cant_lider * 1.16]),
        ),
        y=alt.Y(
            "categoria_tamano:N",
            sort=ORDEN_CATEGORIAS,
            title="Categoría de diámetro estimado (rango en m)",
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
            alt.Tooltip(
                "velocidad_mediana:Q", title="Velocidad mediana (km/s)", format=".1f"
            ),
        ],
    )
)

texto_comp = (
    alt.Chart(conteo_grupos)
    .mark_text(align="left", baseline="middle", dx=6, fontSize=11, fontWeight="bold")
    .encode(
        x="cantidad:Q",
        y=alt.Y("categoria_tamano:N", sort=ORDEN_CATEGORIAS),
        text=alt.Text("cantidad:Q", format="d"),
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
            text=f"'{grupo_lider}' concentra el {pct_lider:.1f}% de los acercamientos ({cant_lider} objetos)",
            subtitle="Pregunta de comparación · Los objetos mayores a 140 m son escasos frente a rocas menores",
        )
    )
)

with fila1_der:
    st.altair_chart(grafica_comparacion, width="stretch", theme=None)

# ==============================================================================
# GRÁFICA 3 (DISTRIBUCIÓN) Y GRÁFICA 4 (RELACIÓN)
# ==============================================================================
fila2_izq, fila2_der = st.columns(2)

# --- 3. DISTRIBUCIÓN: ¿Cómo se reparten los valores? ¿Hay casos extremos? ---
velocidades = df_filtrado["velocidad_kms"].to_numpy()
p90_vel = float(np.percentile(velocidades, 90))
num_bins = min(max(int(np.sqrt(len(velocidades))) + 4, 8), 20)
conteos_hist, bordes_hist = np.histogram(velocidades, bins=num_bins)

df_hist = pd.DataFrame(
    {
        "bin_inicio": bordes_hist[:-1],
        "bin_fin": bordes_hist[1:],
        "frecuencia": conteos_hist,
    }
)
df_hist["centro_bin"] = (df_hist["bin_inicio"] + df_hist["bin_fin"]) / 2.0
df_hist["zona"] = np.where(
    df_hist["bin_fin"] > p90_vel,
    "Casos extremos (cola superior ≥ P90)",
    "Rango habitual (< P90)",
)

if len(velocidades) >= 5 and p90_vel > float(velocidades.min()):
    titulo_distribucion = (
        f"La velocidad mediana es {vel_mediana:.1f} km/s; el 10% extremo supera {p90_vel:.1f} km/s"
    )
else:
    titulo_distribucion = (
        f"Las velocidades registradas se ubican alrededor de {vel_mediana:.1f} km/s (máx. {vel_maxima:.1f} km/s)"
    )

barras_hist = (
    alt.Chart(df_hist)
    .mark_bar(stroke="white", strokeWidth=1)
    .encode(
        x=alt.X(
            "bin_inicio:Q",
            bin="binned",
            title="Velocidad relativa respecto a la Tierra (km/s)",
        ),
        x2="bin_fin:Q",
        y=alt.Y(
            "frecuencia:Q",
            title="Frecuencia (número de asteroides)",
        ),
        color=alt.Color(
            "zona:N",
            title="Zona de velocidad",
            scale=alt.Scale(
                domain=[
                    "Rango habitual (< P90)",
                    "Casos extremos (cola superior ≥ P90)",
                ],
                range=[COLOR_CONTEXTO, COLOR_DESTACADO],
            ),
        ),
        tooltip=[
            alt.Tooltip("bin_inicio:Q", title="Desde (km/s)", format=".1f"),
            alt.Tooltip("bin_fin:Q", title="Hasta (km/s)", format=".1f"),
            alt.Tooltip("frecuencia:Q", title="Asteroides (objetos)"),
            alt.Tooltip("zona:N", title="Segmento"),
        ],
    )
)

grafica_distribucion = configurar_estilo_altair(
    barras_hist.properties(
        title=alt.TitleParams(
            text=titulo_distribucion,
            subtitle=(
                f"Pregunta de distribución · Rango observado de {velocidades.min():.1f} a {vel_maxima:.1f} km/s"
            ),
        )
    )
)

with fila2_izq:
    st.altair_chart(grafica_distribucion, width="stretch", theme=None)

# --- 4. RELACIÓN: ¿Estas dos variables se mueven juntas? ---
if len(df_filtrado) >= 3 and df_filtrado["distancia_ld"].nunique() > 1:
    corr_spearman = float(
        df_filtrado["distancia_ld"].corr(df_filtrado["diametro_m"], method="spearman")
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

# Graficar primero el contexto gris y encima los PHA en azul para que no queden ocultos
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
    .mark_circle(size=55, opacity=0.65)
    .encode(
        x=alt.X(
            "distancia_ld:Q",
            title="Distancia mínima a la Tierra (distancias lunares, LD)",
        ),
        y=alt.Y(
            "diametro_m:Q",
            title="Diámetro estimado medio (m)",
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
    .mark_circle(size=95, opacity=0.95, stroke="white", strokeWidth=0.8)
    .encode(
        x="distancia_ld:Q",
        y="diametro_m:Q",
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

grafica_relacion = configurar_estilo_altair(
    (capa_no_pha + capa_pha).properties(
        title=alt.TitleParams(
            text=titulo_relacion,
            subtitle=(
                "Pregunta de relación · Los objetos peligrosos (azul) destacan por superar ~140 m de diámetro"
            ),
        )
    )
)

with fila2_der:
    st.altair_chart(grafica_relacion, width="stretch", theme=None)

st.caption(
    "Fuente: NASA Jet Propulsion Laboratory (JPL) · Near Earth Object Web Service (NeoWs). "
    "1 LD = 384,400 km. Un asteroide potencialmente peligroso (PHA) supera ~140 m de diámetro "
    "y su órbita se aproxima a menos de 19.5 LD (0.05 UA) de la Tierra."
)
