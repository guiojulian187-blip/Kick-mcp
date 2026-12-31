# Kick MCP + Lyxel Pro Editor

Servidor Model Context Protocol (MCP) en Python para consultar datos públicos de Kick y convertir grabaciones locales autorizadas en clips verticales.

## Qué incluye

### Kick MCP
- Buscar transmisiones en directo.
- Consultar transmisiones de un canal por ID de usuario.
- Consultar información pública de canales.

**Límite importante:** la API pública oficial de Kick no documenta endpoints para listar ni descargar VODs o clips. Este proyecto no simula esa capacidad. Para editar un directo, usa un archivo local que tengas derecho a descargar/usar o una fuente autorizada.

### Lyxel Pro Editor
- Inspección de vídeos con FFprobe.
- Transcripción local en español con Faster-Whisper (modelo tiny, CPU/INT8 por defecto).
- Ranking inicial de momentos mediante densidad de voz, palabras de emoción y puntuación.
- Exportación vertical 1080×1920 para Shorts/Reels/TikTok.
- Audio normalizado y subtítulos incrustados cuando se proporciona la transcripción.
- Herramientas disponibles desde MCP para que un cliente compatible pueda orquestar el flujo.

La puntuación es una primera heurística asistida por transcripción, no una garantía de viralidad. Revisa los momentos antes de publicarlos. El seguimiento de caras, edición multipista, efectos avanzados y detección multimodal quedan para siguientes versiones.

## Requisitos

- Python 3.10+
- FFmpeg y FFprobe instalados y disponibles en PATH.
- Token OAuth de Kick para las consultas que lo requieran.
- Faster-Whisper es opcional y se instala aparte para análisis/transcripción.

Debian/Kali:
    sudo apt update
    sudo apt install -y ffmpeg python3-venv

## Instalar

    git clone https://github.com/guiojulian187-blip/Kick-mcp.git
    cd Kick-mcp
    python -m venv .venv
    source .venv/bin/activate
    pip install -r requirements.txt
    # Solo si quieres transcripción y ranking de momentos:
    pip install faster-whisper

## Configurar

    cp .env.example .env

Añade tu token OAuth de Kick a .env si vas a usar la API. No subas tokens ni secretos a GitHub.

## Ejecutar

    python server.py

Configura tu cliente MCP para ejecutar python /ruta/completa/Kick-mcp/server.py desde el directorio del proyecto.

## Herramientas MCP

| Herramienta | Función |
|---|---|
| kick_api_status | Estado de configuración de Kick |
| kick_get_channel | Datos públicos de un canal |
| kick_search_livestreams | Buscar directos |
| kick_get_user_livestreams | Directos de un usuario por ID |
| lyxel_probe_video | Leer metadatos de un vídeo local |
| lyxel_find_highlights | Transcribir y proponer momentos destacados |
| lyxel_render_clip | Exportar un clip vertical con audio normalizado y subtítulos |
| lyxel_auto_edit | Analizar una grabación y exportar automáticamente los mejores clips |

### Flujo de edición

1. Consigue el archivo de vídeo mediante una descarga permitida por Kick/el creador.
2. Ejecuta lyxel_probe_video para comprobar duración y resolución.
3. Ejecuta lyxel_find_highlights con el archivo local. El modelo tiny reduce consumo de RAM/CPU.
4. Revisa las marcas de tiempo sugeridas.
5. Ejecuta lyxel_render_clip con el inicio, duración y transcripción devuelta para crear un MP4 vertical.\n\nTambién puedes usar lyxel_auto_edit para analizar y exportar en una sola operación los mejores 5 clips (ajustable), listos en formato vertical.

## Seguridad y privacidad

- El análisis de vídeo se ejecuta localmente; no sube el archivo a un servicio externo.
- No pongas tokens en prompts, commits o registros.
- Usa solo grabaciones para las que tengas permiso de edición y publicación.

## Referencias

- [Kick Developer Docs](https://docs.kick.com/)
- [Kick Public API Swagger](https://api.kick.com/swagger/index.html)
- [MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk)
- [Faster-Whisper](https://github.com/SYSTRAN/faster-whisper)
