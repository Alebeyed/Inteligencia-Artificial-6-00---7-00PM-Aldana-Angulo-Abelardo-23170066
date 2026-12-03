"""Separar a la persona del fondo (DeepLabV3 MobileNetV3) y recomponer el fondo."""

import cv2
import numpy as np
import torch
import torch.nn.functional as F
from torchvision.models.segmentation import (DeepLabV3_MobileNet_V3_Large_Weights,
                                             deeplabv3_mobilenet_v3_large)

from .configuracion import DISPOSITIVO, USA_GPU
from .gestor_modelos import GestorModelos


class SegmentadorPersonas:
    CLASE_PERSONA = 15            # índice de "person" en las 21 clases de Pascal VOC
    _MEDIA = torch.tensor([0.485, 0.456, 0.406]).view(3, 1, 1)
    _DESV = torch.tensor([0.229, 0.224, 0.225]).view(3, 1, 1)

    def __init__(self, lado_red=512):
        self.lado_red = lado_red

    @staticmethod
    def _cargar():
        pesos = DeepLabV3_MobileNet_V3_Large_Weights.DEFAULT
        return deeplabv3_mobilenet_v3_large(weights=pesos).eval().to(DISPOSITIVO)

    def precargar(self):
        GestorModelos.obtener("segmentador", self._cargar)

    @torch.inference_mode()
    def mascara(self, rgb: np.ndarray) -> np.ndarray:
        """Devuelve un mapa float32 (alto x ancho) con valores 0..1 (1 = persona)."""
        red = GestorModelos.obtener("segmentador", self._cargar)
        h, w = rgb.shape[:2]
        f = self.lado_red / max(h, w)
        entrada = cv2.resize(rgb, (round(w * f), round(h * f)), interpolation=cv2.INTER_AREA) if f < 1 else rgb
        x = torch.from_numpy(entrada).permute(2, 0, 1).float().div(255)
        x = ((x - self._MEDIA) / self._DESV).unsqueeze(0).to(DISPOSITIVO)
        with torch.autocast(device_type="cuda", dtype=torch.float16, enabled=USA_GPU):
            salida = red(x)["out"]
        prob = salida.float().softmax(1)[:, self.CLASE_PERSONA:self.CLASE_PERSONA + 1]
        prob = F.interpolate(prob, size=(h, w), mode="bilinear", align_corners=False)
        m = prob[0, 0].cpu().numpy()
        m = cv2.GaussianBlur(m, (0, 0), 2)                       # bordes suaves
        return np.clip((m - 0.5) * 1.6 + 0.5, 0, 1).astype(np.float32)


class EditorFondo:
    """Combina persona + fondo nuevo. Sirve para fotos y para cada cuadro de un video."""

    MODOS = ("desenfocar", "imagen", "color", "gris")

    def __init__(self, segmentador: SegmentadorPersonas):
        self.segmentador = segmentador

    @staticmethod
    def preparar_fondo(modo, tam, imagen_fondo=None, color=(0, 177, 64)):
        """Fondo fijo (imagen o color) al tamaño (ancho, alto); None si se calcula por cuadro."""
        w, h = tam
        if modo == "imagen" and imagen_fondo is not None:
            return cv2.resize(imagen_fondo[..., :3], (w, h), interpolation=cv2.INTER_AREA).astype(np.float32)
        if modo == "color":
            return np.full((h, w, 3), color, np.float32)
        return None

    @staticmethod
    def aplicar(rgb, mascara, modo, fondo_fijo=None, intensidad=31):
        alfa = mascara[..., None]
        if fondo_fijo is not None:
            fondo = fondo_fijo
        elif modo == "gris":
            gris = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
            fondo = np.dstack([gris] * 3).astype(np.float32)
        else:                                                    # desenfocar
            k = int(intensidad) | 1
            fondo = cv2.GaussianBlur(rgb, (k, k), 0).astype(np.float32)
        return (rgb * alfa + fondo * (1 - alfa)).clip(0, 255).astype(np.uint8)

    def editar_foto(self, rgb, modo, imagen_fondo=None, color=(0, 177, 64), intensidad=31):
        h, w = rgb.shape[:2]
        fijo = self.preparar_fondo(modo, (w, h), imagen_fondo, color)
        return self.aplicar(rgb, self.segmentador.mascara(rgb), modo, fijo, intensidad)
