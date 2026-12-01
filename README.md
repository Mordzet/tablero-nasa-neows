# Vigilancia Planetaria: Tablero de Asteroides Cercanos a la Tierra (NASA NeoWs)

Tablero interactivo desarrollado en **Streamlit** y **Altair** para la evaluación de la Unidad III (*Herramientas de Visualización · IDIA224*, Universidad Politécnica de Querétaro).

## API utilizada
- **Servicio:** [NASA Near Earth Object Web Service (NeoWs)](https://api.nasa.gov/) (`/neo/rest/v1/feed`).
- **Autenticación:** Requiere llave (`api_key`) gratuita e instantánea sin tarjeta de crédito.

## Configuración local del token
1. Solicita tu llave gratuita al instante en [https://api.nasa.gov/](https://api.nasa.gov/).
2. Copia `secrets.toml.ejemplo` hacia `.streamlit/secrets.toml`:
   ```toml
   mi_token = "TU_API_KEY_AQUI"
   ```
3. Instala dependencias y ejecuta el tablero:
   ```bash
   pip install -r requirements.txt
   streamlit run app.py
   ```
