# Configuración 100% gratis — estilo «En este pueblo…» 3D articulado

Este repositorio ahora funciona con un **pipeline multi-IA 100% gratuito** (sin tarjeta y sin APIs de video pagas):

## Qué hace ahora automáticamente
1. **Guionista viral (IA #1):** genera historia estilo *«En este pueblo…»* (gancho en 2 segundos, escalada, giro y cierre), título/descripción/hashtags listos para publicar, `mood` musical y marcas de SFX.
2. **Director 3D articulado (IA #2):** genera escenas reales en Three.js usando `web/char3d.js` (personajes articulados con expresiones, poses y movimiento) y el nuevo escenario 3D de pueblo (`W.tw`: plaza, casas, fuente, farolas, torre del reloj animada, parada, autobús misterioso y puerta/portal).
3. **Voz neuronal gratis (`edge-tts`):** locución en español con marcas exactas de tiempo palabra por palabra.
4. **Música de misterio/suspenso y SFX (100% local con `numpy`):** `mystery`, `suspense`, `epic` o `upbeat`, mezclados a ~-20 dB bajo la voz y masterizados a -14 LUFS.
5. **Subtítulos karaoke automáticos (`scripts/make_subtitles.py`):** palabra por palabra en amarillo dorado sobre blanco con borde grueso, en zona segura para TikTok / Reels / Shorts.
6. **Límite automático de Telegram (<47 MB):** si el video sale pesado, se recomprime automáticamente para que Telegram nunca falle al enviarlo.

## Secretos en GitHub Actions (100% gratis)
Ve a **Settings → Secrets and variables → Actions** en tu repositorio.

**Obligatorios (los que ya usas):**
- `BOT_TOKEN`: token de tu bot de Telegram.
- `GEMINI_API_KEY`: clave gratuita de Google AI Studio (con esta sola ya funciona todo).

**Opcionales para sumar más IA gratuitas (respaldo y colaboración automática):**
- `GROQ_API_KEY`: capa gratuita de Groq (`console.groq.com`), rapidísima con Llama 3.3 70B.
- `OPENROUTER_API_KEY`: modelos `:free` de OpenRouter (`openrouter.ai`).
- `CLOUDFLARE_API_TOKEN` + `CLOUDFLARE_ACCOUNT_ID`: 10,000 neurons/día gratis en Cloudflare Workers AI.
- `HF_TOKEN`: router de Inference Providers gratuito de Hugging Face.

Si una IA llega a su límite o falla, `vaya_historia/ai_router.py` salta automáticamente a la siguiente IA gratuita disponible. Y si el director 3D comete un error de código JS, intenta repararlo con otra IA antes de usar el director 3D de respaldo garantizado en el pueblo (`W.tw`).

## Comandos de Telegram
- `/start` — genera automáticamente una historia sorpresa estilo *«En este pueblo…»*.
- `/pueblo <idea>` — crea una historia con tu regla o premisa.
- O escribe cualquier tema directamente en el chat.
