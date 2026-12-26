# Actualización: motor de animación 3D articulada

Esta actualización cambia la ruta de producción del bot para usar el motor Three.js de `vaya_historia/template`, con personajes 3D construidos por piezas articuladas (cabeza, brazos y piernas), poses, expresiones y escenarios 3D. Ya no usa el flujo de imágenes 2D con cámara 2.5D como render principal.

## Instalar desde Android/GitHub

1. Descarga y descomprime este ZIP.
2. En tu repositorio GitHub abre la carpeta `.github/workflows/` y reemplaza `render_short.yml` por el del ZIP.
3. Abre `vaya_historia/` y reemplaza `generate_story.py` por el del ZIP.
4. Conserva el resto de archivos y carpetas; no borres el proyecto.
5. Pulsa **Commit changes**.

El bot seguirá recibiendo `/start` o un tema por Telegram. El workflow generará guion largo, voz, sincronización y render vertical con el motor 3D articulado, y enviará el MP4 al chat.

## Calidad y límites

El render se hace en GitHub Actions usando Chromium/SwiftShader por CPU, a 720x1280 para mantener un equilibrio entre calidad y tiempo. Los personajes son modelos 3D geométricos articulados del motor incluido, no modelos humanos de captura de movimiento ni animación de estudio. El resultado puede variar según la escena que genere el modelo narrativo. La duración se valida para evitar vídeos demasiado cortos o excesivamente largos.
