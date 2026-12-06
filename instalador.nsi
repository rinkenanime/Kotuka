; Instalador de Kotuka (NSIS 3). Lo invoca build.py, que pasa los valores con -D.
; Se instala solo para el usuario actual: no pide permisos de administrador.

Unicode true
Target amd64-unicode   ; Kotuka es de 64 bits; el instalador también
SetCompressor /SOLID lzma
RequestExecutionLevel user

!include "MUI2.nsh"

!define CLAVE_DESINSTALAR "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APP_NOMBRE}"

Name "${APP_NOMBRE} ${APP_VERSION}"
OutFile "${SALIDA}"
InstallDir "$LOCALAPPDATA\Programs\${APP_NOMBRE}"
InstallDirRegKey HKCU "Software\${APP_NOMBRE}" "Carpeta"
BrandingText "${APP_NOMBRE} ${APP_VERSION}"

; Datos de versión del propio instalador (Propiedades > Detalles)
VIProductVersion "${APP_VERSION4}"
VIFileVersion "${APP_VERSION4}"
VIAddVersionKey /LANG=0 "ProductName" "${APP_NOMBRE}"
VIAddVersionKey /LANG=0 "CompanyName" "${APP_EMPRESA}"
VIAddVersionKey /LANG=0 "FileDescription" "Instalador de ${APP_DESCRIPCION}"
VIAddVersionKey /LANG=0 "FileVersion" "${APP_VERSION}"
VIAddVersionKey /LANG=0 "ProductVersion" "${APP_VERSION}"
VIAddVersionKey /LANG=0 "LegalCopyright" "${APP_COPYRIGHT}"

!define MUI_ICON "${ICONO}"
!define MUI_UNICON "${ICONO}"
!define MUI_ABORTWARNING
!define MUI_FINISHPAGE_RUN "$INSTDIR\${APP_NOMBRE}.exe"
!define MUI_FINISHPAGE_RUN_TEXT "Abrir ${APP_NOMBRE} ahora"

!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_COMPONENTS
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "Spanish"

Section "${APP_NOMBRE} (necesario)" SecPrograma
  SectionIn RO
  ; Cierra la app si está abierta para poder actualizar
  nsExec::Exec 'taskkill /F /IM "${APP_NOMBRE}.exe"'
  ; Borra la versión anterior del programa (no toca videos del usuario)
  RMDir /r "$INSTDIR\_internal"
  SetOutPath "$INSTDIR"
  File /r "${ORIGEN}\*.*"
  WriteUninstaller "$INSTDIR\Desinstalar.exe"

  CreateShortcut "$SMPROGRAMS\${APP_NOMBRE}.lnk" "$INSTDIR\${APP_NOMBRE}.exe"

  WriteRegStr HKCU "Software\${APP_NOMBRE}" "Carpeta" "$INSTDIR"
  WriteRegStr HKCU "${CLAVE_DESINSTALAR}" "DisplayName" "${APP_NOMBRE}"
  WriteRegStr HKCU "${CLAVE_DESINSTALAR}" "DisplayVersion" "${APP_VERSION}"
  WriteRegStr HKCU "${CLAVE_DESINSTALAR}" "Publisher" "${APP_EMPRESA}"
  WriteRegStr HKCU "${CLAVE_DESINSTALAR}" "DisplayIcon" "$INSTDIR\${APP_NOMBRE}.exe"
  WriteRegStr HKCU "${CLAVE_DESINSTALAR}" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "${CLAVE_DESINSTALAR}" "UninstallString" '"$INSTDIR\Desinstalar.exe"'
  WriteRegDWORD HKCU "${CLAVE_DESINSTALAR}" "NoModify" 1
  WriteRegDWORD HKCU "${CLAVE_DESINSTALAR}" "NoRepair" 1
SectionEnd

Section "Acceso directo en el escritorio" SecEscritorio
  CreateShortcut "$DESKTOP\${APP_NOMBRE}.lnk" "$INSTDIR\${APP_NOMBRE}.exe"
SectionEnd

!insertmacro MUI_FUNCTION_DESCRIPTION_BEGIN
  !insertmacro MUI_DESCRIPTION_TEXT ${SecPrograma} "El programa y ffmpeg."
  !insertmacro MUI_DESCRIPTION_TEXT ${SecEscritorio} "Crea un icono de ${APP_NOMBRE} en el escritorio."
!insertmacro MUI_FUNCTION_DESCRIPTION_END

Section "Uninstall"
  nsExec::Exec 'taskkill /F /IM "${APP_NOMBRE}.exe"'
  Delete "$DESKTOP\${APP_NOMBRE}.lnk"
  Delete "$SMPROGRAMS\${APP_NOMBRE}.lnk"
  RMDir /r "$INSTDIR\_internal"
  Delete "$INSTDIR\${APP_NOMBRE}.exe"
  Delete "$INSTDIR\Desinstalar.exe"
  RMDir "$INSTDIR"
  DeleteRegKey HKCU "${CLAVE_DESINSTALAR}"
  DeleteRegKey HKCU "Software\${APP_NOMBRE}"
SectionEnd
