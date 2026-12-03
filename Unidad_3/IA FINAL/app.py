"""
Portarretrato Digital con IA - interfaz Streamlit.

Ejecutar:   python -m streamlit run app.py
"""

import time

import nucleo  # noqa: F401  (configura carpetas antes de cargar los modelos)
import streamlit as st

from nucleo.configuracion import SEGUNDOS_POR_FOTO
from nucleo.mejorador_fotos import FiltrosArtisticos
from nucleo.orquestador import Orquestador
from nucleo.tipos import OpcionesFoto, OpcionesVideo
from nucleo.utilidades import leer_imagen, nueva_ruta

IDIOMA = "es"          # idioma de la descripción y de la voz
VELOCIDAD_VOZ = 1.0    # 1.0 = velocidad normal

st.set_page_config(page_title="Portarretrato IA", layout="wide")

st.markdown("""
<style>
div[data-testid="stImage"] img, div[data-testid="stVideo"] video {
    border: 14px solid #8a6a2f; border-radius: 6px; box-shadow: 0 8px 24px rgba(0,0,0,.4);
}
</style>
""", unsafe_allow_html=True)

FONDOS = {"Sin cambio": "ninguno", "Desenfocar": "desenfocar", "Imagen": "imagen",
          "Color liso": "color", "Persona a color, fondo gris": "gris"}


@st.cache_resource(show_spinner="Preparando el portarretrato...")
def obtener_app() -> Orquestador:
    return Orquestador()


def hex_a_rgb(h):
    return tuple(int(h.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4))


# ======================================================================
# Pestaña: Portarretrato (rotación)
# ======================================================================
def _ir(delta, n):
    st.session_state.indice = (st.session_state.indice + delta) % n
    st.session_state.inicio = time.time()


def _dibujar(el, i, n, con_voz):
    if el.tipo == "foto":
        st.image(el.resultado, use_container_width=True)
    else:
        st.video(el.resultado, autoplay=True, muted=bool(con_voz and el.narracion))
    if el.descripcion:
        st.markdown(f"<h3 style='text-align:center'>{el.descripcion}</h3>", unsafe_allow_html=True)
    if el.etiquetas:
        st.markdown(f"<p style='text-align:center;opacity:.7'>{' · '.join(el.etiquetas)}</p>",
                    unsafe_allow_html=True)
    st.caption(f"{'Favorito · ' if el.favorito else ''}{i + 1} de {n}")
    if con_voz and el.narracion:
        st.audio(el.narracion, autoplay=True)


def pestana_marco(app):
    solo_fav = st.toggle("Solo favoritos", key="solo_fav")
    elementos = app.album.listar(solo_favoritos=solo_fav)
    if not elementos:
        st.info("Aún no hay elementos. Procesa fotos o videos en las otras pestañas.")
        return

    st.session_state.setdefault("indice", 0)
    st.session_state.setdefault("rotando", False)
    st.session_state.setdefault("inicio", time.time())
    n = len(elementos)

    c = st.columns(4)
    if c[0].button("Anterior", use_container_width=True):
        _ir(-1, n)
    if c[1].button("Pausar" if st.session_state.rotando else "Rotar", use_container_width=True):
        st.session_state.rotando = not st.session_state.rotando
        st.session_state.inicio = time.time()
    if c[2].button("Siguiente", use_container_width=True):
        _ir(1, n)
    con_voz = c[3].toggle("Narración", value=True)

    @st.fragment(run_every=1 if st.session_state.rotando else None)
    def marco():
        i = st.session_state.indice % n
        el = elementos[i]
        espera = SEGUNDOS_POR_FOTO
        if el.tipo == "video":
            espera = max(espera, el.duracion + 1)
        if st.session_state.rotando and time.time() - st.session_state.inicio >= espera:
            st.session_state.indice = (i + 1) % n
            st.session_state.inicio = time.time()
            i = st.session_state.indice
            el = elementos[i]
        _dibujar(el, i, n, con_voz)

    marco()


# ======================================================================
# Pestaña: Fotos
# ======================================================================
def pestana_fotos(app):
    izq, der = st.columns([1, 1.3])
    with izq:
        archivo = st.file_uploader("Foto", type=["jpg", "jpeg", "png", "webp"])
        escala = st.radio("Resolución (Swin2SR)", ["Original", "×2", "×4"], horizontal=True)
        ruido = st.slider("Reducir ruido", 0, 10, 0)
        c1, c2 = st.columns(2)
        brillo = c1.slider("Brillo", -50, 50, 0, 5)
        contraste = c2.slider("Contraste local", 0, 10, 2)
        saturacion = c1.slider("Saturación", 0.0, 2.0, 1.0, 0.1)
        nitidez = c2.slider("Nitidez", 0.0, 2.0, 0.3, 0.1)
        vineta = st.slider("Viñeta", 0.0, 1.0, 0.0, 0.1)
        filtro = st.selectbox("Filtro artístico", list(FiltrosArtisticos.NOMBRES))
        fondo = st.selectbox("Fondo (solo si hay personas)", list(FONDOS))
        imagen_fondo, color = None, (0, 177, 64)
        if FONDOS[fondo] == "imagen":
            ar = st.file_uploader("Imagen de fondo", type=["jpg", "jpeg", "png", "webp"], key="fondo_foto")
            imagen_fondo = leer_imagen(ar.getvalue()) if ar else None
        elif FONDOS[fondo] == "color":
            color = hex_a_rgb(st.color_picker("Color de fondo", "#00b140", key="color_foto"))
        intensidad = st.slider("Intensidad del desenfoque", 5, 61, 31, 2) \
            if FONDOS[fondo] == "desenfocar" else 31
        c3, c4, c5 = st.columns(3)
        detectar = c3.checkbox("Detectar objetos", True)
        describir = c4.checkbox("Describir", True)
        narrar = c5.checkbox("Narrar", False)
        lanzar = st.button("Procesar y agregar al álbum", type="primary", disabled=archivo is None)

    if lanzar and archivo:
        if FONDOS[fondo] == "imagen" and imagen_fondo is None:
            st.error("Sube la imagen que quieres de fondo.")
        else:
            rgb = leer_imagen(archivo.getvalue())
            opc = OpcionesFoto(
                escala={"Original": 1, "×2": 2, "×4": 4}[escala], ruido=ruido, brillo=brillo,
                contraste=contraste, saturacion=saturacion, nitidez=nitidez, vineta=vineta,
                filtro=FiltrosArtisticos.NOMBRES[filtro], fondo=FONDOS[fondo],
                color_fondo=color, imagen_fondo=imagen_fondo, intensidad_fondo=intensidad,
                detectar=detectar, describir=describir, narrar=narrar,
                idioma=IDIOMA, velocidad=VELOCIDAD_VOZ)
            barra = st.progress(0.0, text="Empezando...")
            try:
                res = app.procesar_foto(rgb, opc, progreso=lambda p, t: barra.progress(min(max(p, 0), 1), text=t))
                st.session_state.ultima_foto = (rgb, res)
            except Exception as error:  # noqa: BLE001
                st.error(f"No se pudo procesar la foto: {error}")
            barra.empty()

    with der:
        if "ultima_foto" in st.session_state:
            antes, res = st.session_state.ultima_foto
            t1, t2 = st.tabs(["Antes / después", "Objetos detectados"])
            with t1:
                a, b = st.columns(2)
                a.image(antes, caption="Antes", use_container_width=True)
                b.image(res.imagen, caption="Después", use_container_width=True)
            with t2:
                if res.imagen_detecciones is not None:
                    st.image(res.imagen_detecciones, use_container_width=True)
                else:
                    st.caption("No activaste la detección de objetos.")
            st.markdown("**Pasos:** " + ", ".join(res.pasos))
            if res.descripcion:
                st.markdown(f"**Descripción:** {res.descripcion}")
            if res.etiquetas:
                st.markdown("**Etiquetas:** " + ", ".join(res.etiquetas))
            if res.narracion:
                st.audio(res.narracion)
            st.success("✅ Agregada al álbum.")


# ======================================================================
# Pestaña: Videos
# ======================================================================
def pestana_videos(app):
    izq, der = st.columns(2)
    with izq:
        archivo = st.file_uploader("Video (se procesan máximo 20 s)", type=["mp4", "mov", "avi", "mkv", "webm"])
        modo = st.selectbox("Fondo", list(FONDOS), key="modo_video")
        imagen_fondo, color = None, (0, 177, 64)
        if FONDOS[modo] == "imagen":
            ar = st.file_uploader("Imagen de fondo", type=["jpg", "jpeg", "png", "webp"], key="fondo_video")
            imagen_fondo = leer_imagen(ar.getvalue()) if ar else None
        elif FONDOS[modo] == "color":
            color = hex_a_rgb(st.color_picker("Color de fondo", "#00b140", key="color_video"))
        intensidad = st.slider("Intensidad del desenfoque", 5, 61, 31, 2, key="blur_video") \
            if FONDOS[modo] == "desenfocar" else 31
        c1, c2 = st.columns(2)
        describir = c1.checkbox("Describir", True, key="desc_video")
        narrar = c2.checkbox("Narrar", True, key="narr_video")
        lanzar = st.button("Procesar y agregar al álbum", type="primary", disabled=archivo is None,
                           key="boton_video")

    if lanzar and archivo:
        if FONDOS[modo] == "imagen" and imagen_fondo is None:
            st.error("Sube la imagen que quieres de fondo.")
        else:
            sufijo = archivo.name.rsplit(".", 1)[-1].lower()
            original = nueva_ruta("video_original", sufijo)
            original.write_bytes(archivo.getvalue())
            opc = OpcionesVideo(modo=FONDOS[modo], color_fondo=color, imagen_fondo=imagen_fondo,
                                intensidad=intensidad, describir=describir, narrar=narrar,
                                idioma=IDIOMA, velocidad=VELOCIDAD_VOZ)
            barra = st.progress(0.0, text="Empezando...")
            try:
                st.session_state.ultimo_video = app.procesar_video(
                    original, opc, progreso=lambda p, t: barra.progress(min(max(p, 0), 1), text=t))
            except Exception as error:  # noqa: BLE001
                st.error(f"No se pudo procesar el video: {error}")
            barra.empty()

    with der:
        if "ultimo_video" in st.session_state:
            res = st.session_state.ultimo_video
            st.video(res.ruta)
            if res.descripcion:
                st.markdown(f"**Descripción:** {res.descripcion}")
            if res.etiquetas:
                st.markdown("**Etiquetas:** " + ", ".join(res.etiquetas))
            if res.narracion:
                st.audio(res.narracion)
            st.success("✅ Agregado al álbum.")


# ======================================================================
# Pestaña: Álbum
# ======================================================================
def pestana_album(app):
    texto = st.text_input("Buscar por descripción o etiqueta")
    elementos = app.album.listar(texto=texto)
    c1, c2 = st.columns([1, 3])
    if c1.button("Preparar ZIP del álbum"):
        st.session_state.zip_album = app.album.exportar_zip()
    if "zip_album" in st.session_state:
        c2.download_button("Descargar mi_portarretrato.zip", st.session_state.zip_album,
                           file_name="mi_portarretrato.zip", mime="application/zip")
    st.caption(f"{len(elementos)} elemento(s)")

    for el in elementos:
        col_a, col_b, col_c = st.columns([1, 3, 1])
        with col_a:
            if el.tipo == "foto":
                st.image(el.resultado, width=150)
            else:
                st.video(el.resultado)
        with col_b:
            st.markdown(f"**{'🖼️ Foto' if el.tipo == 'foto' else '🎬 Video'} #{el.id}** · {el.creado}")
            if el.descripcion:
                st.write(el.descripcion)
            if el.etiquetas:
                st.caption("Etiquetas: " + ", ".join(el.etiquetas))
            if el.pasos:
                st.caption("Proceso: " + ", ".join(el.pasos))
        with col_c:
            if st.button("Quitar favorito" if el.favorito else "Favorito", key=f"fav{el.id}"):
                app.album.marcar_favorito(el.id, not el.favorito)
                st.rerun()
            if st.button("Eliminar", key=f"del{el.id}"):
                app.album.eliminar(el.id)
                st.rerun()
        st.divider()


# ======================================================================
def main():
    st.title("Portarretrato Digital con IA")
    app = obtener_app()
    t1, t2, t3, t4 = st.tabs(["Portarretrato", "Fotos", "Videos", "Álbum"])
    with t1:
        pestana_marco(app)
    with t2:
        pestana_fotos(app)
    with t3:
        pestana_videos(app)
    with t4:
        pestana_album(app)


main()
