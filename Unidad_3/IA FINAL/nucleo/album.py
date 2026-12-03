"""Álbum del portarretrato guardado en SQLite (resultados/album.db)."""

import io
import json
import sqlite3
import time
import zipfile
from pathlib import Path

from .configuracion import CARPETA_RESULTADOS
from .tipos import ElementoAlbum

_ESQUEMA = """
CREATE TABLE IF NOT EXISTS elementos (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    tipo        TEXT NOT NULL,
    original    TEXT DEFAULT '',
    resultado   TEXT NOT NULL,
    descripcion TEXT DEFAULT '',
    etiquetas   TEXT DEFAULT '[]',
    pasos       TEXT DEFAULT '[]',
    narracion   TEXT,
    duracion    REAL DEFAULT 0,
    favorito    INTEGER DEFAULT 0,
    creado      TEXT
)
"""


class Album:
    def __init__(self, ruta_db=None):
        self.ruta_db = Path(ruta_db) if ruta_db else CARPETA_RESULTADOS / "album.db"
        with self._conectar() as con:
            con.execute(_ESQUEMA)

    def _conectar(self):
        con = sqlite3.connect(str(self.ruta_db))
        con.row_factory = sqlite3.Row
        return con

    @staticmethod
    def _a_elemento(f):
        return ElementoAlbum(
            id=f["id"], tipo=f["tipo"], original=f["original"] or "", resultado=f["resultado"],
            descripcion=f["descripcion"] or "", etiquetas=json.loads(f["etiquetas"] or "[]"),
            pasos=json.loads(f["pasos"] or "[]"), narracion=f["narracion"],
            duracion=f["duracion"] or 0.0, favorito=bool(f["favorito"]), creado=f["creado"] or "")

    def agregar(self, e: ElementoAlbum) -> int:
        con = self._conectar()
        try:
            with con:
                cur = con.execute(
                    "INSERT INTO elementos (tipo, original, resultado, descripcion, etiquetas, pasos,"
                    " narracion, duracion, favorito, creado) VALUES (?,?,?,?,?,?,?,?,?,?)",
                    (e.tipo, e.original, e.resultado, e.descripcion,
                     json.dumps(e.etiquetas, ensure_ascii=False),
                     json.dumps(e.pasos, ensure_ascii=False),
                     e.narracion, e.duracion, int(e.favorito), time.strftime("%Y-%m-%d %H:%M")))
                return cur.lastrowid
        finally:
            con.close()

    def listar(self, solo_favoritos=False, texto=""):
        consulta, params = "SELECT * FROM elementos WHERE 1=1", []
        if solo_favoritos:
            consulta += " AND favorito = 1"
        if texto.strip():
            consulta += " AND (descripcion LIKE ? OR etiquetas LIKE ?)"
            params += [f"%{texto.strip()}%"] * 2
        consulta += " ORDER BY id ASC"
        con = self._conectar()
        try:
            filas = con.execute(consulta, params).fetchall()
        finally:
            con.close()
        elementos = [self._a_elemento(f) for f in filas]
        return [e for e in elementos if Path(e.resultado).exists()]   # ignora archivos borrados

    def marcar_favorito(self, id_, valor=True):
        con = self._conectar()
        try:
            with con:
                con.execute("UPDATE elementos SET favorito = ? WHERE id = ?", (int(valor), id_))
        finally:
            con.close()

    def eliminar(self, id_):
        con = self._conectar()
        try:
            fila = con.execute("SELECT * FROM elementos WHERE id = ?", (id_,)).fetchone()
            if fila is None:
                return
            e = self._a_elemento(fila)
            for ruta in (e.original, e.resultado, e.narracion):
                p = Path(ruta) if ruta else None
                if p and p.exists() and p.parent == CARPETA_RESULTADOS:
                    p.unlink()
            with con:
                con.execute("DELETE FROM elementos WHERE id = ?", (id_,))
        finally:
            con.close()

    def exportar_zip(self) -> bytes:
        """ZIP con todos los resultados y un archivo de descripciones."""
        memoria = io.BytesIO()
        with zipfile.ZipFile(memoria, "w", zipfile.ZIP_DEFLATED) as z:
            lineas = []
            for e in self.listar():
                z.write(e.resultado, Path(e.resultado).name)
                lineas.append(f"{Path(e.resultado).name}: {e.descripcion} [{', '.join(e.etiquetas)}]")
            z.writestr("descripciones.txt", "\n".join(lineas))
        return memoria.getvalue()
