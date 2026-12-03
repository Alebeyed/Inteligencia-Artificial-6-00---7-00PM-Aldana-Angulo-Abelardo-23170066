"""Funciones auxiliares: rutas, lectura/escritura de imágenes y muestreo de video."""

import time
from pathlib import Path

import cv2
import numpy as np

from .configuracion import CARPETA_RESULTADOS


def nueva_ruta(prefijo, extension):
    marca = time.strftime("%Y%m%d_%H%M%S") + f"_{int(time.time() * 1000) % 1000:03d}"
    return CARPETA_RESULTADOS / f"{prefijo}_{marca}.{extension}"


def leer_imagen(datos: bytes) -> np.ndarray:
    """Decodifica bytes (jpg/png/webp) a RGB uint8. Respeta la orientación EXIF."""
    img = cv2.imdecode(np.frombuffer(datos, np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError("No se pudo leer la imagen.")
    return cv2.cvtColor(img, cv2.COLOR_BGR2RGB)


def guardar_imagen(rgb: np.ndarray, prefijo: str) -> Path:
    """Guarda en JPG. Se usa imencode para soportar rutas con acentos en Windows."""
    ruta = nueva_ruta(prefijo, "jpg")
    ok, buf = cv2.imencode(".jpg", cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR),
                           [cv2.IMWRITE_JPEG_QUALITY, 92])
    if not ok:
        raise ValueError("No se pudo guardar la imagen.")
    ruta.write_bytes(buf.tobytes())
    return ruta


def duracion_video(ruta) -> float:
    cap = cv2.VideoCapture(str(ruta))
    fps = cap.get(cv2.CAP_PROP_FPS) or 30
    n = cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0
    cap.release()
    return float(n / fps) if fps else 0.0


def muestrear_cuadros(ruta, cantidad=6):
    """Devuelve `cantidad` cuadros RGB repartidos a lo largo del video."""
    cap = cv2.VideoCapture(str(ruta))
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) or 1
    indices = np.linspace(0, max(total - 1, 0), cantidad).astype(int)
    cuadros = []
    for i in dict.fromkeys(indices.tolist()):       # sin repetidos, en orden
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(i))
        ok, cuadro = cap.read()
        if ok:
            cuadros.append(cv2.cvtColor(cuadro, cv2.COLOR_BGR2RGB))
    cap.release()
    return cuadros
