"""Caché central de modelos: cada modelo se carga la primera vez que se pide."""

import gc
import threading

import torch


class GestorModelos:
    _modelos = {}
    _candado = threading.Lock()

    @classmethod
    def obtener(cls, nombre, fabrica):
        with cls._candado:
            if nombre not in cls._modelos:
                cls._modelos[nombre] = fabrica()
            return cls._modelos[nombre]

    @classmethod
    def liberar(cls, nombre=None):
        """Libera un modelo (o todos) de la memoria."""
        with cls._candado:
            if nombre is None:
                cls._modelos.clear()
            else:
                cls._modelos.pop(nombre, None)
        gc.collect()
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
