"""Pruebas de core.py con videos reales generados por ffmpeg.

Ejecutar:  python -m unittest discover -s tests -v
"""

import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import core  # noqa: E402

FORMATOS = {
    ".mp4": ["-c:v", "libx264", "-g", "25", "-c:a", "aac"],
    ".mov": ["-c:v", "libx264", "-g", "25", "-c:a", "aac"],
    ".mkv": ["-c:v", "libx264", "-g", "25", "-c:a", "aac"],
    ".avi": ["-c:v", "mpeg4", "-g", "25", "-c:a", "libmp3lame"],
    ".webm": ["-c:v", "libvpx-vp9", "-g", "25", "-deadline", "realtime", "-cpu-used", "8", "-c:a", "libopus"],
}


def crear_video(ruta, segundos):
    args = [core.ruta_ffmpeg(), "-hide_banner", "-loglevel", "error", "-y",
            "-f", "lavfi", "-i", f"testsrc2=size=320x240:rate=25:duration={segundos}",
            "-f", "lavfi", "-i", f"sine=frequency=440:duration={segundos}",
            *FORMATOS[os.path.splitext(ruta)[1]], "-shortest", ruta]
    r = core._ejecutar(args)
    assert r.returncode == 0, r.stderr.decode(errors="replace")


class CacheVideos:
    """Genera cada video una sola vez y lo copia a cada prueba."""
    dir = tempfile.mkdtemp(prefix="vid_cache_")

    @classmethod
    def copia(cls, destino_dir, nombre, segundos):
        ext = os.path.splitext(nombre)[1]
        base = os.path.join(cls.dir, f"{segundos}{ext}")
        if not os.path.exists(base):
            crear_video(base, segundos)
        dst = os.path.join(destino_dir, nombre)
        shutil.copy(base, dst)
        return dst


class TestRecortador(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="recorte_test_")
        self.origen = os.path.join(self.tmp, "origen")
        self.destino = os.path.join(self.tmp, "destino con espacios ñ")
        os.makedirs(self.origen)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def sin_temporales(self, carpeta):
        restos = [n for n in os.listdir(carpeta) if core.MARCA_TEMPORAL in n]
        self.assertEqual(restos, [], f"Quedaron temporales en {carpeta}")

    def test_parse_segundos(self):
        self.assertEqual(core.parse_segundos("5"), 5)
        self.assertEqual(core.parse_segundos(" 2,5 "), 2.5)
        self.assertEqual(core.parse_segundos("0.75"), 0.75)
        for malo in ("", "abc", "0", "-3", "nan", "inf"):
            self.assertIsNone(core.parse_segundos(malo), malo)

    def test_listado_carpeta(self):
        for n in ("b.MP4", "a.mkv", "c.txt", f"x{core.MARCA_TEMPORAL}.mp4"):
            open(os.path.join(self.origen, n), "wb").close()
        os.makedirs(os.path.join(self.origen, "sub.mp4"))
        self.assertEqual([os.path.basename(v) for v in core.videos_en_carpeta(self.origen)], ["a.mkv", "b.MP4"])

    def test_todos_los_formatos_a_otra_carpeta(self):
        for ext in FORMATOS:
            with self.subTest(ext=ext):
                src = CacheVideos.copia(self.origen, f"clip{ext}", 12)
                antes = os.path.getsize(src)
                r = core.recortar(src, self.destino, 5)
                self.assertEqual(r.estado, "ok", r.mensaje)
                out = os.path.join(self.destino, f"clip{ext}")
                self.assertTrue(os.path.isfile(out))
                d = core.duracion(out)
                self.assertIsNotNone(d)
                self.assertAlmostEqual(d, 7, delta=1.2)  # corte por keyframe (GOP de 1 s)
                self.assertEqual(os.path.getsize(src), antes, "el original debe quedar intacto")
                self.assertAlmostEqual(core.duracion(src), 12, delta=0.2)
        self.sin_temporales(self.destino)

    def test_corte_exacto_todos_los_formatos(self):
        for ext in FORMATOS:
            with self.subTest(ext=ext):
                src = CacheVideos.copia(self.origen, f"exacto{ext}", 12)
                r = core.recortar(src, self.destino, 2.5, exacto=True)
                self.assertEqual(r.estado, "ok", r.mensaje)
                self.assertAlmostEqual(core.duracion(os.path.join(self.destino, f"exacto{ext}")), 9.5, delta=0.15)

    def test_misma_carpeta_reemplaza(self):
        src = CacheVideos.copia(self.origen, "mismo.mp4", 12)
        r = core.recortar(src, self.origen, 5)
        self.assertEqual(r.estado, "ok", r.mensaje)
        self.assertEqual(sorted(os.listdir(self.origen)), ["mismo.mp4"], "no debe haber duplicados")
        self.assertAlmostEqual(core.duracion(src), 7, delta=1.2)
        self.sin_temporales(self.origen)

    def test_misma_carpeta_ruta_escrita_distinta(self):
        src = CacheVideos.copia(self.origen, "mismo.mkv", 12)
        r = core.recortar(src, self.origen + os.sep, 5)
        self.assertEqual(r.estado, "ok", r.mensaje)
        self.assertEqual(os.listdir(self.origen), ["mismo.mkv"])

    def test_video_corto_se_omite(self):
        src = CacheVideos.copia(self.origen, "corto.mp4", 3)
        for seg in (5, 3):
            r = core.recortar(src, self.destino, seg)
            self.assertEqual(r.estado, "omitido")
        self.assertFalse(os.path.exists(os.path.join(self.destino, "corto.mp4")))
        # en la misma carpeta el original no se toca
        r = core.recortar(src, self.origen, 5)
        self.assertEqual(r.estado, "omitido")
        self.assertAlmostEqual(core.duracion(src), 3, delta=0.2)
        self.assertEqual(os.listdir(self.origen), ["corto.mp4"])

    def test_archivo_corrupto_no_deja_basura(self):
        malo = os.path.join(self.origen, "roto.mp4")
        with open(malo, "wb") as f:
            f.write(os.urandom(5000))
        vacio = os.path.join(self.origen, "vacio.mov")
        open(vacio, "wb").close()
        for v, dest in ((malo, self.destino), (vacio, self.destino), (malo, self.origen)):
            r = core.recortar(v, dest, 5)
            self.assertIn(r.estado, ("omitido", "error"))
        self.assertEqual(os.listdir(self.destino), [])
        self.assertEqual(os.path.getsize(malo), 5000, "el original corrupto se conserva")
        self.sin_temporales(self.origen)

    def test_lote_resumen_y_nombres_repetidos(self):
        otra = os.path.join(self.tmp, "otra")
        os.makedirs(otra)
        videos = [CacheVideos.copia(self.origen, f"clip_{i:02d}.mp4", 12) for i in range(1, 4)]
        videos.append(CacheVideos.copia(otra, "clip_01.mp4", 12))  # mismo nombre, otra carpeta
        videos.append(CacheVideos.copia(self.origen, "corto.webm", 2))
        llamadas = []
        res = core.procesar_lote(videos, self.destino, 5, False, lambda *a: llamadas.append(a))
        self.assertEqual((res.ok, res.omitidos, res.errores), (4, 1, 0))
        self.assertEqual(res.texto(), "¡Listo! 4 recortados, 1 omitido")
        self.assertEqual(sorted(os.listdir(self.destino)),
                         ["clip_01 (2).mp4", "clip_01.mp4", "clip_02.mp4", "clip_03.mp4"])
        self.assertEqual(llamadas[0], (1, 5, "clip_01.mp4"))
        self.assertEqual(llamadas[-1], (5, 5, ""))

    def test_cancelar(self):
        videos = [CacheVideos.copia(self.origen, f"c{i}.mp4", 12) for i in range(3)]
        hechos = []
        res = core.procesar_lote(videos, self.destino, 5, False, lambda i, t, n: hechos.append(i),
                                 cancelado=lambda: len(hechos) >= 1)
        self.assertEqual(res.ok, 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
