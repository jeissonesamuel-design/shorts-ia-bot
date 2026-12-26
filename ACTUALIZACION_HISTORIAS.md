# Actualización del bot de historias

Esta versión configura el bot para:

- Responder a `/start` iniciando automáticamente una historia sorpresa.
- Aceptar un tema escrito directamente en el chat (por ejemplo: `La historia de Odiseo`).
- Generar un guion de aproximadamente 200–245 palabras, con objetivo de 90–120 segundos.
- Dividirlo en 14 escenas, con gancho inicial, desarrollo, giro y cierre.
- Dar más tiempo a GitHub Actions para completar el render (hasta 180 minutos).

## Instalación desde Android

1. Descarga este ZIP y descomprímelo.
2. En el repositorio de GitHub `shorts-ia-bot`, entra en cada archivo que aparece en la carpeta `shorts-ia-bot-main` y reemplázalo con el archivo del mismo nombre de esta versión. Para esta actualización, los archivos modificados son:
   - `app.py`
   - `generar_short.py`
   - `.github/workflows/render_short.yml`
3. En GitHub, confirma los cambios con **Commit changes**.
4. Render debe desplegar la nueva versión del puente automáticamente si está conectado al repositorio.

No borres el resto de archivos del proyecto: el ZIP incluye el proyecto completo para conservar la estructura.

## Importante sobre el resultado visual

El flujo `render_short.yml` que usa este bot genera escenas con imágenes IA, movimiento de cámara 2.5D, partículas, subtítulos, voz y música. No equivale todavía a animación 3D completa de personajes articulados como una película. Esta actualización resuelve el modo automático y la duración solicitada; no promete una calidad visual que el motor actual aún no produce.
