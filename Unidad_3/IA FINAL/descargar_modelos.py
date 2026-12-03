"""
Descarga (una sola vez) todos los modelos de IA que usa el Portarretrato.
Son ~2 GB en total y se guardan en la carpeta modelos/.

    python descargar_modelos.py
"""

import time

import nucleo  # noqa: F401  (fija las carpetas de caché antes de descargar)
from nucleo.descriptor import Descriptor
from nucleo.detector_objetos import DetectorObjetos
from nucleo.mejorador_fotos import MejoradorFotos
from nucleo.narrador import Narrador
from nucleo.segmentador import SegmentadorPersonas

TAREAS = [
    ("Detector de objetos (Faster R-CNN MobileNetV3)", DetectorObjetos().precargar),
    ("Segmentación de personas (DeepLabV3 MobileNetV3)", SegmentadorPersonas().precargar),
    ("Super-resolución x2 y x4 (Swin2SR)", MejoradorFotos().precargar),
    ("Descripción (ViT-GPT2) y traducción (MarianMT)", Descriptor().precargar),
    ("Voz en español e inglés (MMS-TTS)", Narrador().precargar),
]


def main():
    for i, (nombre, descargar) in enumerate(TAREAS, 1):
        print(f"[{i}/{len(TAREAS)}] {nombre} ...", flush=True)
        inicio = time.time()
        descargar()
        print(f"      listo en {time.time() - inicio:.0f} s")
    print("\nTodos los modelos están en la carpeta modelos/. Ya puedes ejecutar la app.")


if __name__ == "__main__":
    main()
