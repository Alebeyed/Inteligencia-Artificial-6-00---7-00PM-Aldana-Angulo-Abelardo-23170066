"""Configuración global: carpetas, dispositivo (GPU/CPU) y límites."""

import os
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
CARPETA_MODELOS = RAIZ / "modelos"
CARPETA_RESULTADOS = RAIZ / "resultados"
CARPETA_MODELOS.mkdir(exist_ok=True)
CARPETA_RESULTADOS.mkdir(exist_ok=True)

# Deben fijarse antes de importar transformers
os.environ.setdefault("HF_HOME", str(CARPETA_MODELOS / "hf"))
os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")

import torch  # noqa: E402

torch.hub.set_dir(str(CARPETA_MODELOS / "torch"))

DISPOSITIVO = torch.device("cuda" if torch.cuda.is_available() else "cpu")
USA_GPU = DISPOSITIVO.type == "cuda"

SEGUNDOS_POR_FOTO = 8
MAX_SEGUNDOS_VIDEO = 20
MAX_LADO_VIDEO = 720
