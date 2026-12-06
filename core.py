"""Lógica de recorte de videos (sin interfaz gráfica).

Todo lo que toca archivos y ffmpeg vive aquí para poder probarlo por separado.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass, field

EXTENSIONES = (".mp4", ".mov", ".mkv", ".avi", ".webm")
MARCA_TEMPORAL = ".recorte_tmp"  # parte del nombre de los archivos temporales

# Oculta la consola de ffmpeg en Windows (en otros sistemas vale 0).
CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000) if os.name == "nt" else 0

# Tolerancia para considerar que el recorte produjo un video válido (segundos).
DURACION_MINIMA_SALIDA = 0.05


# --------------------------------------------------------------------------- ffmpeg
_ffmpeg_cache: str | None = None


def ruta_ffmpeg() -> str:
    """Devuelve la ruta a ffmpeg: primero el incluido (imageio-ffmpeg), luego el del sistema."""
    global _ffmpeg_cache
    if _ffmpeg_cache:
        return _ffmpeg_cache
    candidatos: list[str] = []
    # ffmpeg.exe suelto junto al ejecutable o al script (opción manual).
    base = os.path.dirname(sys.executable if getattr(sys, "frozen", False) else os.path.abspath(__file__))
    candidatos.append(os.path.join(base, "ffmpeg.exe" if os.name == "nt" else "ffmpeg"))
    try:
        import imageio_ffmpeg

        candidatos.append(imageio_ffmpeg.get_ffmpeg_exe())
    except Exception:
        pass
    sistema = shutil.which("ffmpeg")
    if sistema:
        candidatos.append(sistema)
    for c in candidatos:
        if c and os.path.isfile(c):
            _ffmpeg_cache = c
            return c
    raise FileNotFoundError("No se encontró ffmpeg.")


def _ejecutar(args: list[str], timeout: float | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(
        args,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        creationflags=CREATE_NO_WINDOW,
        timeout=timeout,
    )


_RE_DURACION = re.compile(rb"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)")


def duracion(ruta: str) -> float | None:
    """Duración en segundos según el contenedor, o None si no se puede saber."""
    try:
        r = _ejecutar([ruta_ffmpeg(), "-hide_banner", "-i", ruta], timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return None
    m = _RE_DURACION.search(r.stderr)
    if not m:
        return None
    h, mi, s = m.groups()
    return int(h) * 3600 + int(mi) * 60 + float(s)


# --------------------------------------------------------------------------- archivos
def es_video(ruta: str) -> bool:
    nombre = os.path.basename(ruta)
    return nombre.lower().endswith(EXTENSIONES) and MARCA_TEMPORAL not in nombre


def videos_en_carpeta(carpeta: str) -> list[str]:
    """Videos soportados directamente dentro de la carpeta (sin subcarpetas), ordenados."""
    try:
        nombres = sorted(os.listdir(carpeta), key=str.lower)
    except OSError:
        return []
    return [os.path.join(carpeta, n) for n in nombres if es_video(n) and os.path.isfile(os.path.join(carpeta, n))]


def misma_carpeta(a: str, b: str) -> bool:
    na = os.path.normcase(os.path.realpath(a))
    nb = os.path.normcase(os.path.realpath(b))
    return na == nb


def _borrar(ruta: str) -> None:
    try:
        if os.path.exists(ruta):
            os.remove(ruta)
    except OSError:
        pass


def parse_segundos(texto: str) -> float | None:
    """Acepta '5', '2.5' o '2,5'. Devuelve None si no es un número > 0."""
    try:
        valor = float(texto.strip().replace(",", "."))
    except ValueError:
        return None
    if valor != valor or valor <= 0 or valor == float("inf"):  # NaN / negativos / inf
        return None
    return valor


# --------------------------------------------------------------------------- recorte
@dataclass
class Resultado:
    estado: str  # "ok" | "omitido" | "error"
    mensaje: str = ""
    salida: str | None = None


def _argumentos_ffmpeg(origen: str, destino: str, segundos: float, exacto: bool, con_subs: bool) -> list[str]:
    ext = os.path.splitext(destino)[1].lower()
    ss = f"{segundos:.3f}"
    args = [ruta_ffmpeg(), "-hide_banner", "-loglevel", "error", "-y", "-ss", ss, "-i", origen,
            "-map", "0:v?", "-map", "0:a?"]
    if con_subs:
        args += ["-map", "0:s?"]
    args += ["-dn", "-map_metadata", "0", "-map_chapters", "-1"]

    if not exacto:
        # Copia directa de los flujos: rapidísimo y sin pérdida (corta en el keyframe más cercano).
        args += ["-c", "copy", "-avoid_negative_ts", "make_zero"]
    else:
        # Re-codifica para cortar en el fotograma exacto.
        if ext == ".webm":
            args += ["-c:v", "libvpx-vp9", "-crf", "32", "-b:v", "0", "-deadline", "realtime",
                     "-cpu-used", "8", "-row-mt", "1", "-c:a", "libopus", "-b:a", "128k"]
        elif ext == ".avi":
            args += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
                     "-c:a", "libmp3lame", "-b:a", "192k"]
        else:  # mp4 / mov / mkv
            args += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
                      "-c:a", "aac", "-b:a", "192k"]
        if con_subs:
            args += ["-c:s", "copy"]

    if ext in (".mp4", ".mov"):
        args += ["-movflags", "+faststart"]
    args.append(destino)
    return args


def _salida_valida(ruta: str, esperada: float | None) -> bool:
    if not os.path.isfile(ruta) or os.path.getsize(ruta) <= 0:
        return False
    d = duracion(ruta)
    if d is None:
        # Algunos contenedores (p. ej. webm por copia) no guardan duración: basta con que pese algo.
        return os.path.getsize(ruta) > 1024
    if d < DURACION_MINIMA_SALIDA:
        return False
    if esperada is not None and esperada > 1 and d < esperada * 0.5:
        return False  # salida sospechosamente corta (corrupción / corte incompleto)
    return True


def _nombre_temporal(carpeta: str, nombre: str) -> str:
    raiz, ext = os.path.splitext(nombre)
    i = 0
    while True:
        sufijo = MARCA_TEMPORAL if i == 0 else f"{MARCA_TEMPORAL}{i}"
        candidato = os.path.join(carpeta, f"{raiz}{sufijo}{ext}")
        if not os.path.exists(candidato):
            return candidato
        i += 1


def recortar(origen: str, carpeta_destino: str, segundos: float, exacto: bool = False,
             nombre_salida: str | None = None) -> Resultado:
    """Quita los primeros `segundos` de `origen` y lo guarda en `carpeta_destino`.

    - Carpeta distinta: crea `carpeta_destino/<nombre original>`; el original queda intacto.
    - Misma carpeta: escribe un temporal, lo verifica y solo entonces reemplaza al original.
    - Si el video dura <= segundos, se omite sin crear archivos.
    """
    if not os.path.isfile(origen):
        return Resultado("error", "El archivo ya no existe")

    total = duracion(origen)
    if total is not None and total <= segundos:
        return Resultado("omitido", f"Dura {total:.1f}s (≤ {segundos:g}s)")

    try:
        os.makedirs(carpeta_destino, exist_ok=True)
    except OSError as e:
        return Resultado("error", f"No se pudo crear la carpeta destino: {e}")

    nombre = nombre_salida or os.path.basename(origen)
    reemplazar_original = misma_carpeta(os.path.dirname(origen), carpeta_destino) and \
        os.path.normcase(nombre) == os.path.normcase(os.path.basename(origen))
    final = origen if reemplazar_original else os.path.join(carpeta_destino, nombre)
    temporal = _nombre_temporal(carpeta_destino, nombre)
    esperada = (total - segundos) if total is not None else None

    try:
        ok = False
        detalle = ""
        for con_subs in (True, False):  # si los subtítulos dan problemas, reintenta sin ellos
            _borrar(temporal)
            try:
                r = _ejecutar(_argumentos_ffmpeg(origen, temporal, segundos, exacto, con_subs))
            except OSError as e:
                return Resultado("error", f"No se pudo ejecutar ffmpeg: {e}")
            if r.returncode == 0 and _salida_valida(temporal, esperada):
                ok = True
                break
            lineas = r.stderr.decode("utf-8", "replace").strip().splitlines()
            detalle = lineas[-1] if lineas else "salida vacía o inválida"
        if not ok:
            _borrar(temporal)
            if total is None:
                return Resultado("omitido", "No se pudo leer la duración o el video es más corto que el corte")
            return Resultado("error", f"ffmpeg falló: {detalle}")

        # El temporal es válido: colocarlo en su sitio.
        try:
            os.replace(temporal, final)  # en la misma carpeta sustituye al original de forma atómica
        except OSError as e:
            _borrar(temporal)
            if reemplazar_original:
                return Resultado("error", f"No se pudo reemplazar el original (se conserva intacto): {e}")
            return Resultado("error", f"No se pudo guardar: {e}")
        return Resultado("ok", salida=final)
    except Exception as e:  # cualquier imprevisto: nunca dejar temporales
        _borrar(temporal)
        return Resultado("error", str(e))


# --------------------------------------------------------------------------- lote
@dataclass
class Resumen:
    ok: int = 0
    omitidos: int = 0
    errores: int = 0
    detalles: list[str] = field(default_factory=list)

    def texto(self) -> str:
        partes = [f"{self.ok} recortado{'s' if self.ok != 1 else ''}"]
        if self.omitidos:
            partes.append(f"{self.omitidos} omitido{'s' if self.omitidos != 1 else ''}")
        if self.errores:
            partes.append(f"{self.errores} con error")
        return "¡Listo! " + ", ".join(partes)


def nombres_unicos(videos: list[str], carpeta_destino: str) -> dict[str, str]:
    """Evita que dos videos con el mismo nombre (de carpetas distintas) se pisen en el destino."""
    usados: set[str] = set()
    salida: dict[str, str] = {}
    for v in videos:
        nombre = os.path.basename(v)
        if misma_carpeta(os.path.dirname(v), carpeta_destino):
            salida[v] = nombre  # reemplazo en sitio
            usados.add(os.path.normcase(nombre))
            continue
        raiz, ext = os.path.splitext(nombre)
        candidato, n = nombre, 2
        while os.path.normcase(candidato) in usados:
            candidato = f"{raiz} ({n}){ext}"
            n += 1
        usados.add(os.path.normcase(candidato))
        salida[v] = candidato
    return salida


def procesar_lote(videos: list[str], carpeta_destino: str, segundos: float, exacto: bool,
                  progreso=None, cancelado=lambda: False) -> Resumen:
    """Procesa todos los videos. `progreso(i, total, nombre)` se llama antes de cada uno."""
    resumen = Resumen()
    nombres = nombres_unicos(videos, carpeta_destino)
    total = len(videos)
    for i, v in enumerate(videos, start=1):
        if cancelado():
            break
        if progreso:
            progreso(i, total, os.path.basename(v))
        r = recortar(v, carpeta_destino, segundos, exacto, nombre_salida=nombres[v])
        if r.estado == "ok":
            resumen.ok += 1
        elif r.estado == "omitido":
            resumen.omitidos += 1
            resumen.detalles.append(f"Omitido  {os.path.basename(v)}: {r.mensaje}")
        else:
            resumen.errores += 1
            resumen.detalles.append(f"Error    {os.path.basename(v)}: {r.mensaje}")
    if progreso and not cancelado():
        progreso(total, total, "")
    return resumen
