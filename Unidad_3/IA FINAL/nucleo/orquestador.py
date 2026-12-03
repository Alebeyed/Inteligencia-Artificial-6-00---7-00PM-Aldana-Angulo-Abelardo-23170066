"""Orquestador: une todos los módulos de IA y guarda el resultado en el álbum."""

from pathlib import Path

from .album import Album
from .descriptor import Descriptor
from .detector_objetos import DetectorObjetos
from .mejorador_fotos import MejoradorFotos
from .narrador import Narrador
from .procesador_video import ProcesadorVideo
from .segmentador import EditorFondo, SegmentadorPersonas
from .tipos import (ElementoAlbum, OpcionesFoto, OpcionesVideo, ResultadoFoto, ResultadoVideo)
from .utilidades import duracion_video, guardar_imagen, muestrear_cuadros, nueva_ruta


def _avisar(callback, p, texto):
    if callback:
        callback(p, texto)


class Orquestador:
    def __init__(self):
        self.album = Album()
        self.detector = DetectorObjetos()
        self.segmentador = SegmentadorPersonas()
        self.editor = EditorFondo(self.segmentador)
        self.mejorador = MejoradorFotos()
        self.video = ProcesadorVideo(self.editor)
        self.descriptor = Descriptor()
        self.narrador = Narrador()

    # ------------------------------------------------------------------
    def procesar_foto(self, rgb, opc: OpcionesFoto, progreso=None) -> ResultadoFoto:
        img = rgb[..., :3]
        pasos = []

        if opc.fondo != "ninguno":
            _avisar(progreso, 0.02, "Separando a la persona del fondo")
            img = self.editor.editar_foto(img, opc.fondo, opc.imagen_fondo,
                                          opc.color_fondo, opc.intensidad_fondo)
            pasos.append(f"fondo: {opc.fondo} (DeepLabV3)")

        img, hechos = self.mejorador.mejorar(img, opc, progreso=lambda p, t: _avisar(progreso, 0.05 + 0.65 * p, t))
        pasos += hechos

        etiquetas, imagen_det = [], None
        if opc.detectar:
            _avisar(progreso, 0.75, "Detectando objetos")
            detecciones = self.detector.detectar(img)
            etiquetas = self.descriptor.traducir_etiquetas(self.detector.etiquetas(detecciones), opc.idioma) \
                if detecciones else []
            imagen_det = self.detector.dibujar(img, detecciones)
            pasos.append(f"{len(detecciones)} objeto(s) detectado(s) (Faster R-CNN)")

        descripcion = ""
        if opc.describir:
            _avisar(progreso, 0.85, "Describiendo la foto")
            descripcion = self.descriptor.describir_foto(img, opc.idioma)

        img, pasos_estilo = self.mejorador.estilizar(img, opc)   # filtro y viñeta al final
        pasos += pasos_estilo

        narracion = None
        if opc.narrar and descripcion:
            _avisar(progreso, 0.93, "Generando narración")
            narracion = str(self.narrador.hablar(descripcion, nueva_ruta("narracion", "wav"),
                                                 opc.idioma, opc.velocidad))

        _avisar(progreso, 0.98, "Guardando en el álbum")
        id_album = self.album.agregar(ElementoAlbum(
            tipo="foto", original=str(guardar_imagen(rgb, "foto_original")),
            resultado=str(guardar_imagen(img, "foto_mejorada")), descripcion=descripcion,
            etiquetas=etiquetas, pasos=pasos, narracion=narracion))
        _avisar(progreso, 1.0, "Listo")
        return ResultadoFoto(img, imagen_det, descripcion, etiquetas, pasos, narracion, id_album)

    # ------------------------------------------------------------------
    def procesar_video(self, ruta_original, opc: OpcionesVideo, progreso=None) -> ResultadoVideo:
        salida = nueva_ruta("video_fondo", "mp4")
        self.video.procesar(ruta_original, salida, modo=opc.modo, imagen_fondo=opc.imagen_fondo,
                            color=opc.color_fondo, intensidad=opc.intensidad,
                            progreso=lambda p, t: _avisar(progreso, 0.8 * p, t))
        pasos = ["fondo sin cambios"] if opc.modo == "ninguno" else [f"fondo: {opc.modo} (DeepLabV3)"]

        cuadros = muestrear_cuadros(salida, 6)
        etiquetas, descripcion, narracion = [], "", None
        if opc.describir and cuadros:
            _avisar(progreso, 0.82, "Describiendo el video")
            detecciones = [d for c in cuadros[:3] for d in self.detector.detectar(c)]
            etiquetas = self.descriptor.traducir_etiquetas(self.detector.etiquetas(detecciones), opc.idioma) \
                if detecciones else []
            descripcion = self.descriptor.describir_video(cuadros, opc.idioma)
            if opc.narrar and descripcion:
                _avisar(progreso, 0.93, "Generando narración")
                narracion = str(self.narrador.hablar(descripcion, nueva_ruta("narracion", "wav"),
                                                     opc.idioma, opc.velocidad))

        id_album = self.album.agregar(ElementoAlbum(
            tipo="video", original=str(ruta_original), resultado=str(salida), descripcion=descripcion,
            etiquetas=etiquetas, pasos=pasos, narracion=narracion, duracion=duracion_video(salida)))
        _avisar(progreso, 1.0, "Listo")
        return ResultadoVideo(str(salida), descripcion, etiquetas, pasos, narracion, id_album)
