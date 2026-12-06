"""Kotuka — recortador de videos: quita los primeros segundos de varios videos en lote."""

from __future__ import annotations

import os
import queue
import subprocess
import sys
import threading
from tkinter import filedialog, messagebox

import customtkinter as ctk

import core

from version import APP_NOMBRE, APP_VERSION

APP_SUBTITULO = "Recortador de videos"
ACENTO = "#2563eb"
ACENTO_HOVER = "#1d4ed8"
VERDE = "#16a34a"
VERDE_HOVER = "#15803d"
GRIS = "#6b7280"


def recurso(rel: str) -> str:
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, rel)


class App(ctk.CTk):
    def __init__(self) -> None:
        super().__init__()
        ctk.set_appearance_mode("light")
        self.title(f"{APP_NOMBRE} — {APP_SUBTITULO}")
        self.geometry("560x615")
        self.minsize(520, 600)
        try:
            self.iconbitmap(recurso("icono.ico"))
        except Exception:
            pass

        self.videos: list[str] = []
        self.destino_manual = False
        self.trabajando = False
        self.cancelar = threading.Event()
        self.eventos: queue.Queue = queue.Queue()

        self._construir()
        self.after(100, self._leer_eventos)

    # ------------------------------------------------------------------ interfaz
    def _seccion(self, fila: int, numero: str, titulo: str) -> ctk.CTkFrame:
        marco = ctk.CTkFrame(self, corner_radius=10, fg_color="#ffffff", border_width=1, border_color="#e5e7eb")
        marco.grid(row=fila, column=0, sticky="ew", padx=16, pady=(0, 10))
        marco.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(marco, text=f"{numero}  {titulo}", font=ctk.CTkFont(size=14, weight="bold"),
                     anchor="w").grid(row=0, column=0, columnspan=4, sticky="w", padx=12, pady=(8, 4))
        return marco

    def _construir(self) -> None:
        self.configure(fg_color="#f3f4f6")
        self.grid_columnconfigure(0, weight=1)
        f_normal = ctk.CTkFont(size=13)

        cab = ctk.CTkFrame(self, fg_color="transparent")
        cab.grid(row=0, column=0, sticky="ew", padx=18, pady=(14, 10))
        ctk.CTkLabel(cab, text="✂  " + APP_NOMBRE, font=ctk.CTkFont(size=20, weight="bold")).pack(side="left")
        ctk.CTkLabel(cab, text=f"  {APP_SUBTITULO}", text_color=GRIS, font=ctk.CTkFont(size=13)).pack(side="left", pady=(4, 0))
        ctk.CTkLabel(cab, text=f"v{APP_VERSION}", text_color=GRIS, font=ctk.CTkFont(size=11)).pack(side="right")

        # 1. Videos
        s1 = self._seccion(1, "1", "Videos")
        self.btn_archivos = ctk.CTkButton(s1, text="Seleccionar videos", command=self.elegir_archivos,
                                          fg_color=ACENTO, hover_color=ACENTO_HOVER, height=34)
        self.btn_archivos.grid(row=1, column=0, padx=(12, 6), pady=(0, 6), sticky="w")
        self.btn_carpeta = ctk.CTkButton(s1, text="Seleccionar carpeta de origen", command=self.elegir_carpeta_origen,
                                         fg_color=ACENTO, hover_color=ACENTO_HOVER, height=34)
        self.btn_carpeta.grid(row=1, column=1, padx=6, pady=(0, 6), sticky="w")
        self.lbl_videos = ctk.CTkLabel(s1, text="Ningún video seleccionado", text_color=GRIS, font=f_normal, anchor="w")
        self.lbl_videos.grid(row=2, column=0, columnspan=3, sticky="w", padx=12, pady=(0, 10))

        # 2. Segundos
        s2 = self._seccion(2, "2", "Segundos a quitar al inicio")
        self.var_seg = ctk.StringVar(value="5")
        self.ent_seg = ctk.CTkEntry(s2, textvariable=self.var_seg, width=90, height=34, justify="center",
                                    font=ctk.CTkFont(size=15, weight="bold"))
        self.ent_seg.grid(row=1, column=0, padx=(12, 6), pady=(0, 10), sticky="w")
        rapidos = ctk.CTkFrame(s2, fg_color="transparent")
        rapidos.grid(row=1, column=1, sticky="w", pady=(0, 10))
        self.btns_rapidos = []
        for v in ("5", "10"):
            b = ctk.CTkButton(rapidos, text=f"{v}s", width=56, height=34, fg_color="#e5e7eb", text_color="#111827",
                              hover_color="#d1d5db", command=lambda v=v: self.var_seg.set(v))
            b.pack(side="left", padx=4)
            self.btns_rapidos.append(b)
        self.var_seg.trace_add("write", lambda *_: self._validar_segundos())

        # 3. Destino
        s3 = self._seccion(3, "3", "Carpeta de destino")
        self.var_dest = ctk.StringVar()
        self.ent_dest = ctk.CTkEntry(s3, textvariable=self.var_dest, height=34,
                                     placeholder_text="Se sugerirá al elegir los videos")
        self.ent_dest.grid(row=1, column=0, columnspan=2, sticky="ew", padx=(12, 6), pady=(0, 6))
        self.ent_dest.bind("<Key>", lambda _e: setattr(self, "destino_manual", True))
        self.btn_dest = ctk.CTkButton(s3, text="Elegir carpeta destino", command=self.elegir_destino,
                                      fg_color=ACENTO, hover_color=ACENTO_HOVER, height=34)
        self.btn_dest.grid(row=1, column=2, padx=(0, 12), pady=(0, 6))
        self.lbl_dest_info = ctk.CTkLabel(s3, text="", text_color=GRIS, font=ctk.CTkFont(size=12), anchor="w")
        self.lbl_dest_info.grid(row=2, column=0, columnspan=3, sticky="w", padx=12, pady=(0, 8))
        self.var_dest.trace_add("write", lambda *_: self._info_destino())

        # 4. Opciones
        s4 = self._seccion(4, "4", "Opciones")
        self.var_exacto = ctk.BooleanVar(value=False)
        self.chk_exacto = ctk.CTkCheckBox(s4, text="Corte exacto  (más lento: vuelve a codificar)",
                                          variable=self.var_exacto, font=f_normal)
        self.chk_exacto.grid(row=1, column=0, columnspan=3, sticky="w", padx=12, pady=(0, 10))

        # 5. Acción
        self.btn_recortar = ctk.CTkButton(self, text="Recortar ahora", command=self.iniciar, height=50,
                                          font=ctk.CTkFont(size=17, weight="bold"),
                                          fg_color=VERDE, hover_color=VERDE_HOVER)
        self.btn_recortar.grid(row=5, column=0, sticky="ew", padx=16, pady=(4, 10))

        # 6. Progreso
        self.barra = ctk.CTkProgressBar(self, height=12, progress_color=VERDE)
        self.barra.set(0)
        self.barra.grid(row=6, column=0, sticky="ew", padx=16)
        pie = ctk.CTkFrame(self, fg_color="transparent")
        pie.grid(row=7, column=0, sticky="ew", padx=16, pady=(6, 12))
        pie.grid_columnconfigure(0, weight=1)
        self.lbl_estado = ctk.CTkLabel(pie, text="Listo para empezar", anchor="w", font=f_normal)
        self.lbl_estado.grid(row=0, column=0, sticky="ew")
        self.btn_abrir = ctk.CTkButton(pie, text="Abrir destino", width=110, height=28, fg_color="#e5e7eb",
                                       text_color="#111827", hover_color="#d1d5db", command=self.abrir_destino)
        self.btn_abrir.grid(row=0, column=1, padx=(6, 0))
        self.btn_abrir.grid_remove()

    # ------------------------------------------------------------------ acciones
    def _poner_videos(self, videos: list[str]) -> None:
        vistos, unicos = set(), []
        for v in videos:
            clave = os.path.normcase(os.path.abspath(v))
            if clave not in vistos and core.es_video(v):
                vistos.add(clave)
                unicos.append(os.path.abspath(v))
        self.videos = unicos
        n = len(unicos)
        if n:
            self.lbl_videos.configure(text=f"✔  {n} video{'s' if n != 1 else ''} listo{'s' if n != 1 else ''}",
                                      text_color=VERDE)
            if not self.destino_manual or not self.var_dest.get().strip():
                origen = os.path.dirname(unicos[0])
                self.var_dest.set(os.path.join(origen, "Recortados"))
                self.destino_manual = False
        else:
            self.lbl_videos.configure(text="No se encontraron videos compatibles (.mp4 .mov .mkv .avi .webm)",
                                      text_color="#b45309")
        self.btn_abrir.grid_remove()

    def elegir_archivos(self) -> None:
        tipos = [("Videos", " ".join(f"*{e}" for e in core.EXTENSIONES)), ("Todos los archivos", "*.*")]
        archivos = filedialog.askopenfilenames(title="Selecciona los videos", filetypes=tipos)
        if archivos:
            self._poner_videos(list(archivos))

    def elegir_carpeta_origen(self) -> None:
        carpeta = filedialog.askdirectory(title="Selecciona la carpeta con los videos")
        if carpeta:
            self._poner_videos(core.videos_en_carpeta(carpeta))

    def elegir_destino(self) -> None:
        inicial = self.var_dest.get().strip()
        if not os.path.isdir(inicial):
            inicial = os.path.dirname(inicial) if inicial else ""
        carpeta = filedialog.askdirectory(title="Carpeta donde guardar los videos recortados",
                                          initialdir=inicial or None)
        if carpeta:
            self.var_dest.set(os.path.normpath(carpeta))
            self.destino_manual = True

    def _validar_segundos(self) -> None:
        ok = core.parse_segundos(self.var_seg.get()) is not None
        self.ent_seg.configure(border_color="#d1d5db" if ok else "#dc2626")

    def _info_destino(self) -> None:
        dest = self.var_dest.get().strip()
        if not dest or not self.videos:
            self.lbl_dest_info.configure(text="")
            return
        en_sitio = sum(1 for v in self.videos if os.path.isdir(dest) and core.misma_carpeta(os.path.dirname(v), dest))
        if en_sitio:
            self.lbl_dest_info.configure(text="⚠  Misma carpeta que el origen: los originales se reemplazarán.",
                                         text_color="#b45309")
        else:
            self.lbl_dest_info.configure(text="Los originales no se modifican.", text_color=GRIS)

    def abrir_destino(self) -> None:
        dest = self.var_dest.get().strip()
        if os.path.isdir(dest):
            if os.name == "nt":
                os.startfile(dest)  # type: ignore[attr-defined]
            else:
                subprocess.Popen(["xdg-open", dest])

    def _bloquear(self, bloquear: bool) -> None:
        estado = "disabled" if bloquear else "normal"
        for w in (self.btn_archivos, self.btn_carpeta, self.btn_dest, self.ent_seg, self.ent_dest,
                  self.chk_exacto, *self.btns_rapidos):
            w.configure(state=estado)
        if bloquear:
            self.btn_recortar.configure(text="Cancelar", fg_color="#dc2626", hover_color="#b91c1c")
        else:
            self.btn_recortar.configure(text="Recortar ahora", fg_color=VERDE, hover_color=VERDE_HOVER, state="normal")

    def iniciar(self) -> None:
        if self.trabajando:
            self.cancelar.set()
            self.btn_recortar.configure(text="Cancelando…", state="disabled")
            return
        if not self.videos:
            messagebox.showwarning(APP_NOMBRE, "Primero selecciona videos o una carpeta de origen.")
            return
        segundos = core.parse_segundos(self.var_seg.get())
        if segundos is None:
            messagebox.showwarning(APP_NOMBRE, "Escribe un número de segundos válido (por ejemplo 5 o 2.5).")
            return
        destino = os.path.normpath(self.var_dest.get().strip()) if self.var_dest.get().strip() else ""
        if not destino:
            messagebox.showwarning(APP_NOMBRE, "Elige una carpeta de destino.")
            return
        try:
            os.makedirs(destino, exist_ok=True)
        except OSError as e:
            messagebox.showerror(APP_NOMBRE, f"No se pudo crear la carpeta destino:\n{e}")
            return
        try:
            core.ruta_ffmpeg()
        except FileNotFoundError:
            messagebox.showerror(APP_NOMBRE, "No se encontró ffmpeg.")
            return

        self.trabajando = True
        self.cancelar.clear()
        self._bloquear(True)
        self.btn_abrir.grid_remove()
        self.barra.set(0)
        videos = list(self.videos)
        exacto = self.var_exacto.get()
        threading.Thread(target=self._trabajo, args=(videos, destino, segundos, exacto), daemon=True).start()

    # ------------------------------------------------------------------ hilo secundario
    def _trabajo(self, videos, destino, segundos, exacto) -> None:
        def progreso(i, total, nombre):
            self.eventos.put(("progreso", i, total, nombre))

        try:
            resumen = core.procesar_lote(videos, destino, segundos, exacto, progreso, self.cancelar.is_set)
            self.eventos.put(("fin", resumen, self.cancelar.is_set()))
        except Exception as e:  # no debería ocurrir, pero nunca dejar la interfaz bloqueada
            self.eventos.put(("fallo", str(e)))

    def _leer_eventos(self) -> None:
        try:
            while True:
                ev = self.eventos.get_nowait()
                if ev[0] == "progreso":
                    _, i, total, nombre = ev
                    if nombre:
                        self.barra.set((i - 1) / total)
                        self.lbl_estado.configure(text=f"Procesando {i}/{total}: {nombre}", text_color="#111827")
                    else:
                        self.barra.set(1)
                elif ev[0] == "fin":
                    _, resumen, cancelado = ev
                    self._terminar(resumen, cancelado)
                elif ev[0] == "fallo":
                    self.trabajando = False
                    self._bloquear(False)
                    self.lbl_estado.configure(text="Error inesperado", text_color="#dc2626")
                    messagebox.showerror(APP_NOMBRE, ev[1])
        except queue.Empty:
            pass
        self.after(100, self._leer_eventos)

    def _terminar(self, resumen: core.Resumen, cancelado: bool) -> None:
        self.trabajando = False
        self._bloquear(False)
        texto = resumen.texto() + (" (cancelado)" if cancelado else "")
        color = VERDE if not (resumen.errores or resumen.omitidos) else "#b45309"
        self.lbl_estado.configure(text=texto, text_color=color)
        if resumen.ok:
            self.btn_abrir.grid()
        if resumen.detalles:
            lista = "\n".join(resumen.detalles[:25])
            if len(resumen.detalles) > 25:
                lista += f"\n… y {len(resumen.detalles) - 25} más"
            messagebox.showinfo(APP_NOMBRE, f"{texto}\n\n{lista}")


def main() -> None:
    App().mainloop()


if __name__ == "__main__":
    main()
