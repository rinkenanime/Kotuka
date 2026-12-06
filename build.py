"""Compila Kotuka: datos de versión + PyInstaller (--onedir) + instalador NSIS + zip portable.

Uso:  python build.py            (todo)
      python build.py --sin-instalador
Salida en dist/:
  Kotuka/Kotuka.exe                 programa (carpeta)
  Kotuka-<versión>-Setup.exe        instalador
  Kotuka-<versión>-portable.zip     versión portable (descomprimir y ejecutar)
"""

import os
import shutil
import subprocess
import sys

import version as v

RAIZ = os.path.dirname(os.path.abspath(__file__))
BUILD = os.path.join(RAIZ, "build")
DIST = os.path.join(RAIZ, "dist")


def version_tupla() -> tuple:
    partes = [int(p) for p in v.APP_VERSION.split(".")]
    return tuple((partes + [0, 0, 0, 0])[:4])


def escribir_version_info() -> str:
    t = version_tupla()
    texto = f"""# Generado por build.py a partir de version.py
VSVersionInfo(
  ffi=FixedFileInfo(filevers={t}, prodvers={t}, mask=0x3f, flags=0x0, OS=0x40004,
                    fileType=0x1, subtype=0x0, date=(0, 0)),
  kids=[
    StringFileInfo([StringTable('0C0A04B0', [
      StringStruct('CompanyName', {v.APP_EMPRESA!r}),
      StringStruct('FileDescription', {v.APP_DESCRIPCION!r}),
      StringStruct('FileVersion', {v.APP_VERSION!r}),
      StringStruct('InternalName', {v.APP_NOMBRE!r}),
      StringStruct('LegalCopyright', {v.APP_COPYRIGHT!r}),
      StringStruct('OriginalFilename', '{v.APP_NOMBRE}.exe'),
      StringStruct('ProductName', {v.APP_NOMBRE!r}),
      StringStruct('ProductVersion', {v.APP_VERSION!r})])]),
    VarFileInfo([VarStruct('Translation', [0x0C0A, 1200])])
  ]
)
"""
    os.makedirs(BUILD, exist_ok=True)
    ruta = os.path.join(BUILD, "version_info.txt")
    with open(ruta, "w", encoding="utf-8") as f:
        f.write(texto)
    return ruta


def pyinstaller(version_file: str) -> str:
    icono = os.path.join(RAIZ, "icono.ico")
    subprocess.run([
        sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean",
        "--onedir", "--noconsole", "--name", v.APP_NOMBRE,
        "--icon", icono, "--add-data", f"{icono}{os.pathsep}.",
        "--version-file", version_file,
        "--collect-data", "customtkinter", "--collect-all", "imageio_ffmpeg",
        "--workpath", BUILD, "--specpath", BUILD, "--distpath", DIST,
        os.path.join(RAIZ, "recortador.py"),
    ], check=True)
    return os.path.join(DIST, v.APP_NOMBRE)


def zip_portable(carpeta: str) -> str:
    base = os.path.join(DIST, f"{v.APP_NOMBRE}-{v.APP_VERSION}-portable")
    return shutil.make_archive(base, "zip", DIST, os.path.basename(carpeta))


def buscar_makensis() -> str | None:
    for c in (shutil.which("makensis"),
              r"C:\Program Files (x86)\NSIS\makensis.exe",
              r"C:\Program Files\NSIS\makensis.exe"):
        if c and os.path.isfile(c):
            return c
    return None


def instalador(makensis: str) -> str:
    salida = os.path.join(DIST, f"{v.APP_NOMBRE}-{v.APP_VERSION}-Setup.exe")
    t = ".".join(str(n) for n in version_tupla())
    subprocess.run([
        makensis, "-V2",
        f"-DAPP_NOMBRE={v.APP_NOMBRE}", f"-DAPP_VERSION={v.APP_VERSION}", f"-DAPP_VERSION4={t}",
        f"-DAPP_EMPRESA={v.APP_EMPRESA}", f"-DAPP_DESCRIPCION={v.APP_DESCRIPCION}",
        f"-DAPP_COPYRIGHT={v.APP_COPYRIGHT}",
        f"-DORIGEN={os.path.join(DIST, v.APP_NOMBRE)}", f"-DSALIDA={salida}",
        f"-DICONO={os.path.join(RAIZ, 'icono.ico')}",
        os.path.join(RAIZ, "instalador.nsi"),
    ], check=True)
    return salida


def main() -> None:
    carpeta = pyinstaller(escribir_version_info())
    print("Programa:", os.path.join(carpeta, f"{v.APP_NOMBRE}.exe"))
    print("Portable:", zip_portable(carpeta))
    if "--sin-instalador" in sys.argv:
        return
    makensis = buscar_makensis()
    if not makensis:
        print("AVISO: no se encontró NSIS (makensis). Instálalo desde https://nsis.sourceforge.io "
              "para generar el instalador.")
        return
    print("Instalador:", instalador(makensis))


if __name__ == "__main__":
    main()
