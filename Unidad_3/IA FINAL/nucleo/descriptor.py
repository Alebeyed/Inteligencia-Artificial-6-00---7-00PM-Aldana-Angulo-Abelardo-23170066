"""Describir imágenes: ViT-GPT2 (IA) genera la frase en inglés y MarianMT (IA) la traduce."""

import numpy as np
import torch
from PIL import Image

from .configuracion import DISPOSITIVO
from .gestor_modelos import GestorModelos


class Descriptor:
    REPO_LEYENDA = "nlpconnect/vit-gpt2-image-captioning"
    REPO_TRADUCTOR = "Helsinki-NLP/opus-mt-en-es"

    # ----- carga -----
    def _cargar_leyenda(self):
        from transformers import AutoTokenizer, ViTImageProcessor, VisionEncoderDecoderModel
        proc = ViTImageProcessor.from_pretrained(self.REPO_LEYENDA)
        tok = AutoTokenizer.from_pretrained(self.REPO_LEYENDA)
        modelo = VisionEncoderDecoderModel.from_pretrained(self.REPO_LEYENDA).eval().to(DISPOSITIVO)
        return proc, tok, modelo

    def _cargar_traductor(self):
        from transformers import MarianMTModel, MarianTokenizer
        tok = MarianTokenizer.from_pretrained(self.REPO_TRADUCTOR)
        modelo = MarianMTModel.from_pretrained(self.REPO_TRADUCTOR).eval().to(DISPOSITIVO)
        return tok, modelo

    def precargar(self):
        GestorModelos.obtener("leyenda", self._cargar_leyenda)
        GestorModelos.obtener("traductor", self._cargar_traductor)

    # ----- inferencia -----
    @torch.inference_mode()
    def en_ingles(self, imagenes):
        """Una descripción en inglés por cada imagen RGB (numpy)."""
        proc, tok, modelo = GestorModelos.obtener("leyenda", self._cargar_leyenda)
        pil = [Image.fromarray(np.asarray(i)) for i in imagenes]
        pixeles = proc(images=pil, return_tensors="pt").pixel_values.to(DISPOSITIVO)
        ids = modelo.generate(pixeles, max_length=32, num_beams=4)
        return [t.strip() for t in tok.batch_decode(ids, skip_special_tokens=True)]

    @torch.inference_mode()
    def traducir(self, textos):
        """Inglés -> español."""
        textos = list(textos)
        if not textos:
            return []
        tok, modelo = GestorModelos.obtener("traductor", self._cargar_traductor)
        entrada = tok(textos, return_tensors="pt", padding=True).to(DISPOSITIVO)
        salida = modelo.generate(**entrada, max_new_tokens=80, num_beams=4)
        return [tok.decode(s, skip_special_tokens=True) for s in salida]

    # ----- utilidades de texto -----
    @staticmethod
    def _frase(texto):
        texto = texto.strip().rstrip(".")
        return texto[:1].upper() + texto[1:] + "." if texto else ""

    def traducir_etiquetas(self, etiquetas, idioma):
        return self.traducir(etiquetas) if idioma == "es" else list(etiquetas)

    # ----- API pública -----
    def describir_foto(self, rgb, idioma="es"):
        ingles = self.en_ingles([rgb])[0]
        texto = self.traducir([ingles])[0] if idioma == "es" else ingles
        return self._frase(texto)

    def describir_video(self, cuadros, idioma="es"):
        """Describe varios momentos y arma una narración corta sin frases repetidas."""
        if not cuadros:
            return ""
        ingles = self.en_ingles(cuadros)
        unicas = []
        for frase in ingles:
            palabras = set(frase.lower().split())
            if all(len(palabras & set(u.lower().split())) / max(len(palabras | set(u.lower().split())), 1) < 0.6
                   for u in unicas):
                unicas.append(frase)
        unicas = unicas[:4]
        frases = [self._frase(t) for t in (self.traducir(unicas) if idioma == "es" else unicas)]

        if idioma == "es":
            apertura, medios, cierre, solo = "Primero", ["Luego", "Después", "Más tarde"], "Finalmente", "En el video"
        else:
            apertura, medios, cierre, solo = "First", ["Then", "Next", "Later"], "Finally", "In the video"
        if len(frases) == 1:
            return f"{solo}: {frases[0]}"
        partes = []
        for i, f in enumerate(frases):
            cuerpo = f[:1].lower() + f[1:]
            if i == 0:
                partes.append(f"{apertura}, {cuerpo}")
            elif i == len(frases) - 1:
                partes.append(f"{cierre}, {cuerpo}")
            else:
                partes.append(f"{medios[min(i - 1, len(medios) - 1)]}, {cuerpo}")
        return " ".join(partes)
