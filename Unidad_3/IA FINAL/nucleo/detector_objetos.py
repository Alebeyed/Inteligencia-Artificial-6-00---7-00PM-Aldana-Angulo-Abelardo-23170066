"""Detección de objetos con Faster R-CNN MobileNetV3 (torchvision, entrenado en COCO)."""

import cv2
import numpy as np
import torch
from torchvision.models.detection import (FasterRCNN_MobileNet_V3_Large_FPN_Weights,
                                          fasterrcnn_mobilenet_v3_large_fpn)

from .configuracion import DISPOSITIVO
from .gestor_modelos import GestorModelos
from .tipos import Deteccion


class DetectorObjetos:
    def __init__(self, umbral=0.6):
        self.umbral = umbral

    @staticmethod
    def _cargar():
        pesos = FasterRCNN_MobileNet_V3_Large_FPN_Weights.DEFAULT
        red = fasterrcnn_mobilenet_v3_large_fpn(weights=pesos).eval().to(DISPOSITIVO)
        return red, pesos.meta["categories"]

    def precargar(self):
        GestorModelos.obtener("detector", self._cargar)

    @torch.inference_mode()
    def detectar(self, rgb: np.ndarray):
        red, categorias = GestorModelos.obtener("detector", self._cargar)
        x = torch.from_numpy(rgb).permute(2, 0, 1).float().div(255).to(DISPOSITIVO)
        r = red([x])[0]
        detecciones = []
        for caja, id_cat, punt in zip(r["boxes"].cpu().numpy(), r["labels"].cpu().numpy(),
                                      r["scores"].cpu().numpy()):
            nombre = categorias[int(id_cat)]
            if punt >= self.umbral and nombre not in ("N/A", "__background__"):
                detecciones.append(Deteccion(nombre, float(punt), tuple(int(v) for v in caja)))
        return detecciones

    @staticmethod
    def etiquetas(detecciones):
        """Lista de etiquetas únicas ordenadas por frecuencia."""
        conteo = {}
        for d in detecciones:
            conteo[d.etiqueta] = conteo.get(d.etiqueta, 0) + 1
        return sorted(conteo, key=lambda k: -conteo[k])

    @staticmethod
    def dibujar(rgb: np.ndarray, detecciones):
        salida = rgb.copy()
        grosor = max(2, round(max(rgb.shape[:2]) / 400))
        escala = max(0.5, max(rgb.shape[:2]) / 1200)
        for d in detecciones:
            x1, y1, x2, y2 = d.caja
            cv2.rectangle(salida, (x1, y1), (x2, y2), (255, 200, 0), grosor)
            texto = f"{d.etiqueta} {d.confianza:.0%}"
            cv2.putText(salida, texto, (x1 + 3, max(y1 - 6, 14)), cv2.FONT_HERSHEY_SIMPLEX,
                        escala, (255, 200, 0), max(1, grosor - 1), cv2.LINE_AA)
        return salida
