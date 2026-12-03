"""Tipos de datos que comparten todos los módulos."""

from dataclasses import dataclass, field
from typing import Optional

import numpy as np


@dataclass
class Deteccion:
    etiqueta: str
    confianza: float
    caja: tuple  # (x1, y1, x2, y2)


@dataclass
class OpcionesFoto:
    # mejora
    escala: int = 1              # 1 = sin cambio, 2 o 4
    ruido: int = 0               # 0..10 (reducción de ruido)
    brillo: int = 0              # -50..50
    contraste: int = 0           # 0..10 (CLAHE)
    saturacion: float = 1.0      # 0..2
    nitidez: float = 0.0         # 0..2
    vineta: float = 0.0          # 0..1
    filtro: str = "ninguno"
    # fondo (solo personas)
    fondo: str = "ninguno"       # ninguno | desenfocar | imagen | color | gris
    color_fondo: tuple = (0, 177, 64)
    imagen_fondo: Optional[np.ndarray] = None
    intensidad_fondo: int = 31
    # texto y voz
    detectar: bool = True
    describir: bool = True
    narrar: bool = False
    idioma: str = "es"           # es | en
    velocidad: float = 1.0


@dataclass
class OpcionesVideo:
    modo: str = "desenfocar"     # desenfocar | imagen | color | gris
    color_fondo: tuple = (0, 177, 64)
    imagen_fondo: Optional[np.ndarray] = None
    intensidad: int = 31
    describir: bool = True
    narrar: bool = True
    idioma: str = "es"
    velocidad: float = 1.0


@dataclass
class ResultadoFoto:
    imagen: np.ndarray
    imagen_detecciones: Optional[np.ndarray] = None
    descripcion: str = ""
    etiquetas: list = field(default_factory=list)
    pasos: list = field(default_factory=list)
    narracion: Optional[str] = None
    id_album: int = 0


@dataclass
class ResultadoVideo:
    ruta: str
    descripcion: str = ""
    etiquetas: list = field(default_factory=list)
    pasos: list = field(default_factory=list)
    narracion: Optional[str] = None
    id_album: int = 0


@dataclass
class ElementoAlbum:
    tipo: str                    # "foto" | "video"
    resultado: str
    original: str = ""
    descripcion: str = ""
    etiquetas: list = field(default_factory=list)
    pasos: list = field(default_factory=list)
    narracion: Optional[str] = None
    duracion: float = 0.0
    favorito: bool = False
    creado: str = ""
    id: int = 0
