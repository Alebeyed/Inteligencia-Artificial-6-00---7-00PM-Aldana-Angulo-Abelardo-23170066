"""Narración con voz: MMS-TTS (VITS) de Meta, en español o inglés. Guarda un WAV."""

import re
from pathlib import Path

import numpy as np
import scipy.io.wavfile
import torch

from .configuracion import DISPOSITIVO
from .gestor_modelos import GestorModelos


class Narrador:
    REPOS = {"es": "facebook/mms-tts-spa", "en": "facebook/mms-tts-eng"}

    def _cargar(self, idioma):
        from transformers import AutoTokenizer, VitsModel
        repo = self.REPOS[idioma]
        return AutoTokenizer.from_pretrained(repo), VitsModel.from_pretrained(repo).eval().to(DISPOSITIVO)

    def precargar(self):
        for idioma in self.REPOS:
            GestorModelos.obtener(f"voz_{idioma}", lambda i=idioma: self._cargar(i))

    @torch.inference_mode()
    def hablar(self, texto, ruta, idioma="es", velocidad=1.0):
        """Convierte `texto` en voz y lo guarda en `ruta` (WAV). Devuelve la ruta."""
        tok, modelo = GestorModelos.obtener(f"voz_{idioma}", lambda: self._cargar(idioma))
        modelo.speaking_rate = float(velocidad)          # 1.0 normal; <1 más lento

        frases = [f.strip() for f in re.split(r"(?<=[.!?])\s+", texto) if re.search(r"\w", f)]
        if not frases:
            raise ValueError("No hay texto para narrar.")
        pausa = np.zeros(int(modelo.config.sampling_rate * 0.35), dtype=np.float32)
        partes = []
        for frase in frases:                              # frase por frase = mejor entonación
            entrada = tok(frase, return_tensors="pt").to(DISPOSITIVO)
            torch.manual_seed(0)                          # misma voz cada vez
            partes += [modelo(**entrada).waveform[0].float().cpu().numpy(), pausa]
        audio = np.concatenate(partes)
        audio = (audio / max(float(np.abs(audio).max()), 1e-6) * 0.9 * 32767).astype(np.int16)
        scipy.io.wavfile.write(str(ruta), modelo.config.sampling_rate, audio)
        return Path(ruta)
