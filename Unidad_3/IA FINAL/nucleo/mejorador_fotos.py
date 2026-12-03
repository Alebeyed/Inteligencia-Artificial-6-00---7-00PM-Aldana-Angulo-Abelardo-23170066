"""Mejora de fotos: super-resolución (Swin2SR, IA) + ajustes y filtros con OpenCV."""

import cv2
import numpy as np
import torch
import torch.nn.functional as F

from .configuracion import DISPOSITIVO, USA_GPU
from .gestor_modelos import GestorModelos
from .tipos import OpcionesFoto


# ----------------------------------------------------------------------
class FiltrosArtisticos:
    """Filtros de estilo hechos con procesamiento clásico (sin IA)."""

    NOMBRES = {
        "Ninguno": "ninguno",
        "Lápiz": "lapiz",
        "Lápiz a color": "lapiz_color",
        "Acuarela": "acuarela",
        "Caricatura": "caricatura",
        "Sepia": "sepia",
        "Blanco y negro": "bn",
    }

    @classmethod
    def aplicar(cls, rgb, nombre):
        metodo = getattr(cls, f"_{nombre}", None)
        return metodo(rgb) if metodo else rgb

    @staticmethod
    def _lapiz(rgb):
        gris, _ = cv2.pencilSketch(rgb, sigma_s=60, sigma_r=0.07, shade_factor=0.05)
        return cv2.cvtColor(gris, cv2.COLOR_GRAY2RGB) if gris.ndim == 2 else gris

    @staticmethod
    def _lapiz_color(rgb):
        _, color = cv2.pencilSketch(rgb, sigma_s=60, sigma_r=0.07, shade_factor=0.05)
        return color

    @staticmethod
    def _acuarela(rgb):
        return cv2.stylization(rgb, sigma_s=60, sigma_r=0.45)

    @staticmethod
    def _caricatura(rgb):
        gris = cv2.medianBlur(cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY), 7)
        bordes = cv2.adaptiveThreshold(gris, 255, cv2.ADAPTIVE_THRESH_MEAN_C,
                                       cv2.THRESH_BINARY, 9, 9)
        color = rgb
        for _ in range(3):
            color = cv2.bilateralFilter(color, 9, 120, 120)
        return cv2.bitwise_and(color, color, mask=bordes)

    @staticmethod
    def _sepia(rgb):
        m = np.array([[0.393, 0.769, 0.189],
                      [0.349, 0.686, 0.168],
                      [0.272, 0.534, 0.131]], np.float32)
        return np.clip(rgb.astype(np.float32) @ m.T, 0, 255).astype(np.uint8)

    @staticmethod
    def _bn(rgb):
        return cv2.cvtColor(cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY), cv2.COLOR_GRAY2RGB)


# ----------------------------------------------------------------------
class MejoradorFotos:
    REPOS_SR = {2: "caidas/swin2SR-classical-sr-x2-64",
                4: "caidas/swin2SR-classical-sr-x4-64"}
    LADO_MAX_ENTRADA = {2: 1024, 4: 512}     # para no agotar la VRAM (RTX 2060 = 6 GB)
    MOSAICO = 128
    MARGEN = 16

    # ----- modelo -----
    def _cargar_sr(self, escala):
        from transformers import Swin2SRForImageSuperResolution
        return Swin2SRForImageSuperResolution.from_pretrained(self.REPOS_SR[escala]).eval().to(DISPOSITIVO)

    def precargar(self):
        for escala in self.REPOS_SR:
            GestorModelos.obtener(f"sr_x{escala}", lambda e=escala: self._cargar_sr(e))

    # ----- super-resolución por mosaicos -----
    @torch.inference_mode()
    def ampliar(self, rgb, escala=2, progreso=None):
        modelo = GestorModelos.obtener(f"sr_x{escala}", lambda: self._cargar_sr(escala))
        h, w = rgb.shape[:2]
        tope = self.LADO_MAX_ENTRADA[escala]
        if max(h, w) > tope:
            f = tope / max(h, w)
            rgb = cv2.resize(rgb, (round(w * f), round(h * f)), interpolation=cv2.INTER_AREA)
            h, w = rgb.shape[:2]

        entrada = torch.from_numpy(rgb).permute(2, 0, 1).float().div(255).unsqueeze(0)
        salida = torch.zeros(1, 3, h * escala, w * escala)
        pasos = [(y, x) for y in range(0, h, self.MOSAICO) for x in range(0, w, self.MOSAICO)]
        for i, (y, x) in enumerate(pasos):
            y0, x0 = max(y - self.MARGEN, 0), max(x - self.MARGEN, 0)
            y1, x1 = min(y + self.MOSAICO + self.MARGEN, h), min(x + self.MOSAICO + self.MARGEN, w)
            sr = self._inferir(modelo, entrada[:, :, y0:y1, x0:x1].to(DISPOSITIVO), escala).cpu()
            ty, tx = (y - y0) * escala, (x - x0) * escala
            alto = (min(y + self.MOSAICO, h) - y) * escala
            ancho = (min(x + self.MOSAICO, w) - x) * escala
            salida[:, :, y * escala:y * escala + alto, x * escala:x * escala + ancho] = \
                sr[:, :, ty:ty + alto, tx:tx + ancho]
            if progreso:
                progreso((i + 1) / len(pasos), f"Ampliando ×{escala}")
        return salida[0].permute(1, 2, 0).clamp(0, 1).mul(255).round().byte().numpy()

    @staticmethod
    def _inferir(modelo, trozo, escala):
        """Swin2SR necesita lados múltiplos de 8: se rellena y luego se recorta."""
        _, _, h, w = trozo.shape
        ph, pw = (-h) % 8, (-w) % 8
        x = F.pad(trozo, (0, pw, 0, ph), mode="reflect")
        with torch.autocast(device_type="cuda", dtype=torch.float16, enabled=USA_GPU):
            y = modelo(pixel_values=x).reconstruction
        return y[:, :, :h * escala, :w * escala].float().clamp(0, 1)

    # ----- procesamiento clásico -----
    @staticmethod
    def reducir_ruido(rgb, fuerza):
        return cv2.fastNlMeansDenoisingColored(rgb, None, fuerza, fuerza, 7, 21)

    @staticmethod
    def ajustar(rgb, brillo=0, contraste=0, saturacion=1.0, nitidez=0.0):
        img = rgb
        if contraste > 0:                                     # CLAHE sobre la luminosidad
            lab = cv2.cvtColor(img, cv2.COLOR_RGB2LAB)
            clahe = cv2.createCLAHE(clipLimit=1.0 + contraste * 0.3, tileGridSize=(8, 8))
            lab[..., 0] = clahe.apply(lab[..., 0])
            img = cv2.cvtColor(lab, cv2.COLOR_LAB2RGB)
        if brillo != 0:                                       # gamma: >0 aclara, <0 oscurece
            gamma = 2 ** (-brillo / 50)
            tabla = (np.linspace(0, 1, 256) ** gamma * 255).clip(0, 255).astype(np.uint8)
            img = cv2.LUT(img, tabla)
        if abs(saturacion - 1.0) > 1e-3:
            hsv = cv2.cvtColor(img, cv2.COLOR_RGB2HSV).astype(np.float32)
            hsv[..., 1] = np.clip(hsv[..., 1] * saturacion, 0, 255)
            img = cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2RGB)
        if nitidez > 0:                                       # máscara de enfoque
            suave = cv2.GaussianBlur(img, (0, 0), 2.0)
            img = cv2.addWeighted(img, 1 + nitidez, suave, -nitidez, 0)
        return img

    @staticmethod
    def vineta(rgb, fuerza):
        h, w = rgb.shape[:2]
        m = cv2.getGaussianKernel(h, h * 0.6) @ cv2.getGaussianKernel(w, w * 0.6).T
        m = 1 - fuerza * (1 - m / m.max())
        return (rgb.astype(np.float32) * m[..., None]).clip(0, 255).astype(np.uint8)

    # ----- proceso completo -----
    def mejorar(self, rgb, opc: OpcionesFoto, progreso=None):
        """Aplica los pasos elegidos. Devuelve (imagen, lista_de_pasos)."""
        def avisar(p, t):
            if progreso:
                progreso(p, t)

        pasos = []
        img = rgb
        if opc.ruido > 0:
            avisar(0.0, "Reduciendo ruido")
            img = self.reducir_ruido(img, opc.ruido)
            pasos.append(f"ruido -{opc.ruido}")
        if opc.escala in (2, 4):
            img = self.ampliar(img, opc.escala, progreso=lambda p, t: avisar(0.1 + 0.7 * p, t))
            pasos.append(f"resolución ×{opc.escala} (Swin2SR)")
        if opc.brillo or opc.contraste or opc.nitidez or abs(opc.saturacion - 1.0) > 1e-3:
            avisar(0.85, "Ajustando colores")
            img = self.ajustar(img, opc.brillo, opc.contraste, opc.saturacion, opc.nitidez)
            pasos.append("ajustes de color y nitidez")
        avisar(1.0, "Listo")
        return img, pasos

    def estilizar(self, rgb, opc: OpcionesFoto):
        """Filtro artístico y viñeta. Se aplican al final, después de detectar y describir,
        para que los modelos de IA vean la foto real y no el dibujo."""
        img, pasos = rgb, []
        if opc.filtro != "ninguno":
            img = FiltrosArtisticos.aplicar(img, opc.filtro)
            pasos.append(f"filtro {opc.filtro}")
        if opc.vineta > 0:
            img = self.vineta(img, opc.vineta)
            pasos.append("viñeta")
        return img, pasos
