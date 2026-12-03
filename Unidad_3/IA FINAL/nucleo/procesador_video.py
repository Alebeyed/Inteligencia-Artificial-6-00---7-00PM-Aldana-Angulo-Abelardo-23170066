"""Video: cambia el fondo cuadro por cuadro usando el segmentador de personas."""

import subprocess
from pathlib import Path

import cv2
import numpy as np
from imageio_ffmpeg import get_ffmpeg_exe, write_frames

from .configuracion import MAX_LADO_VIDEO, MAX_SEGUNDOS_VIDEO
from .segmentador import EditorFondo


class ProcesadorVideo:
    def __init__(self, editor: EditorFondo, max_lado=MAX_LADO_VIDEO, max_segundos=MAX_SEGUNDOS_VIDEO):
        self.editor = editor
        self.max_lado = max_lado
        self.max_segundos = max_segundos

    def procesar(self, entrada, salida, modo="desenfocar", imagen_fondo=None,
                 color=(0, 177, 64), intensidad=31, progreso=None):
        """Devuelve la ruta del MP4 resultante (H.264, con el audio original si lo tiene)."""
        entrada, salida = Path(entrada), Path(salida)
        cap = cv2.VideoCapture(str(entrada))
        if not cap.isOpened():
            raise ValueError("No se pudo abrir el video.")
        fps = cap.get(cv2.CAP_PROP_FPS) or 30
        total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) or 1
        w0, h0 = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        f = min(1.0, self.max_lado / max(w0, h0))
        w, h = int(w0 * f) // 2 * 2, int(h0 * f) // 2 * 2          # H.264 pide medidas pares
        limite = min(total, int(fps * self.max_segundos))

        fondo_fijo = self.editor.preparar_fondo(modo, (w, h), imagen_fondo, color)
        temporal = salida.with_suffix(".tmp.mp4")
        escritor = write_frames(str(temporal), (w, h), fps=fps, codec="libx264",
                                pix_fmt_in="rgb24", macro_block_size=2, quality=6)
        escritor.send(None)                                         # arranca el generador

        mascara_previa = None
        try:
            for i in range(limite):
                ok, cuadro = cap.read()
                if not ok:
                    break
                rgb = cv2.cvtColor(cv2.resize(cuadro, (w, h), interpolation=cv2.INTER_AREA),
                                   cv2.COLOR_BGR2RGB)
                if modo == "ninguno":                               # sin cambios de fondo
                    resultado = rgb
                else:
                    m = self.editor.segmentador.mascara(rgb)
                    if mascara_previa is not None:                  # evita parpadeo entre cuadros
                        m = 0.65 * m + 0.35 * mascara_previa
                    mascara_previa = m
                    resultado = self.editor.aplicar(rgb, m, modo, fondo_fijo, intensidad)
                escritor.send(resultado.tobytes())
                if progreso and i % 5 == 0:
                    progreso((i + 1) / limite, f"Cuadro {i + 1}/{limite}")
        finally:
            cap.release()
            escritor.close()

        # Copia el audio original (si existe) al video nuevo
        r = subprocess.run([get_ffmpeg_exe(), "-y", "-loglevel", "error",
                            "-i", str(temporal), "-i", str(entrada), "-t", str(self.max_segundos),
                            "-map", "0:v:0", "-map", "1:a:0?", "-c:v", "copy", "-c:a", "aac",
                            "-shortest", str(salida)])
        if r.returncode != 0:
            temporal.replace(salida)
        else:
            temporal.unlink(missing_ok=True)
        return salida
