# Kotuka 1.0.1 — Recortador de videos

Quita los primeros segundos de muchos videos a la vez. Funciona en Windows 10/11 de 64 bits, ya trae ffmpeg y no hay que instalar nada más.

![Captura](captura.png)

## Descargas (carpeta `dist/`)

| Archivo | Para qué |
|---|---|
| `Kotuka-1.0.1-Setup.exe` | **Instalador (recomendado).** Se instala solo para tu usuario, sin pedir permisos de administrador. Crea un acceso directo en el menú Inicio y, si quieres, otro en el escritorio, y se puede desinstalar desde "Configuración → Aplicaciones". |
| `Kotuka-1.0.1-portable.zip` | Versión portable: descomprime el zip y abre `Kotuka\Kotuka.exe`. |
| `Kotuka/` | La misma carpeta del programa, sin comprimir. |

En "Propiedades → Detalles", el `.exe` muestra nombre, versión 1.0.1, empresa y copyright.

![Instalador](captura_instalador.png)

## Uso

1. **Seleccionar videos** (puedes elegir varios) o **Seleccionar carpeta de origen** (toma los videos de esa carpeta, sin subcarpetas). Formatos: `.mp4 .mov .mkv .avi .webm`.
2. Escribe los **segundos a quitar**, con enteros o decimales (`5`, `2.5` o `2,5`), o pulsa **5s** / **10s**.
3. Elige la **carpeta de destino**. Por defecto la app propone `<carpeta de origen>\Recortados`, pero puedes cambiarla o escribirla a mano.
4. Opcional: marca **Corte exacto**.
5. Pulsa **Recortar ahora**. Mientras trabaja, el mismo botón sirve para **cancelar**.

### Cómo se guardan los archivos

| Situación | Resultado |
|---|---|
| Destino ≠ carpeta del video | Se crea `destino\<mismo nombre>` y el original no se toca. Si dos videos de carpetas distintas tienen el mismo nombre, el segundo se guarda como `nombre (2).mp4`. |
| Destino = carpeta del video | Reemplazo seguro: primero se escribe un temporal y se verifica que existe, que pesa más de 0 bytes y que tiene una duración válida. Solo entonces sustituye al original con un reemplazo atómico. Si algo falla, se borra el temporal y el original se conserva. La app avisa en pantalla de que se reemplazarán los originales. |
| El video dura lo mismo o menos que los segundos indicados | Se omite sin crear ningún archivo y cuenta como "omitido" en el resumen. |
| El archivo está dañado o ffmpeg falla | Se omite o se marca como error, sin dejar archivos vacíos ni temporales. |

### Rápido o exacto

- **Desmarcado (por defecto):** usa `ffmpeg -ss … -c copy`. Es casi instantáneo y no pierde calidad, pero el corte cae en el fotograma clave más cercano, así que puede variar algunas décimas o, a veces, hasta un par de segundos según el video.
- **Corte exacto:** vuelve a codificar el video (H.264 + AAC; VP9 + Opus para `.webm`; H.264 + MP3 para `.avi`) con muy alta calidad (CRF 18). Corta en el fotograma exacto, pero tarda más.

## Compilar (en Windows)

Necesitas:
- Python 3.10 o superior desde python.org (incluye tkinter);
- [NSIS 3](https://nsis.sourceforge.io), solo si quieres generar el instalador.

```bat
build.bat
```

Genera en `dist\` la carpeta del programa, el zip portable y el instalador. Si NSIS no está instalado, se genera todo menos el instalador.

**Cambiar el nombre o la versión:** edita `version.py`. La interfaz, los datos del `.exe` y el instalador toman los valores de ahí.

**Firmar** (cuando tengas un certificado de firma de código): firma `dist\Kotuka\Kotuka.exe`, vuelve a generar el instalador con `python -c "import build; build.instalador(build.buscar_makensis())"` y firma también `Kotuka-x.y.z-Setup.exe`:

```bat
signtool sign /fd SHA256 /tr http://timestamp.digicert.com /td SHA256 /a <archivo.exe>
```

Para probar sin compilar: `python recortador.py`.

## Pruebas

```bat
python -m unittest discover -s tests -v
```

## Estructura

```
recortador.py       Interfaz (CustomTkinter); el lote corre en un hilo secundario
core.py             Lógica: listado, duración, recorte con ffmpeg, reemplazo seguro
version.py          Nombre, versión, empresa (fuente única)
build.py            Datos de versión + PyInstaller (--onedir) + zip + instalador
instalador.nsi      Script del instalador (NSIS, 64 bits, por usuario)
build.bat           Atajo para compilar en Windows
tests/test_core.py  Pruebas
icono.ico, requirements.txt
```
