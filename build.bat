@echo off
REM Compila Kotuka: dist\Kotuka\ (programa), instalador y zip portable.
REM Requiere Python 3.10+ (python.org) y, para el instalador, NSIS (nsis.sourceforge.io).
cd /d "%~dp0"
python -m pip install -r requirements.txt || goto :error
python build.py || goto :error
echo.
echo Listo. Revisa la carpeta dist\
goto :eof
:error
echo Error al compilar.
exit /b 1
