# Kick MCP

Servidor Model Context Protocol (MCP) en Python para consultar datos públicos de Kick y preparar un flujo de trabajo con VODs.

## Estado inicial

Esta primera versión implementa consultas de la API pública oficial de Kick:
- Buscar transmisiones en directo.
- Consultar las transmisiones de un canal por ID de usuario.
- Consultar datos de canales/usuarios cuando el endpoint oficial lo permita.

**VOD y clips:** la API pública oficial de Kick no documenta endpoints para listar ni descargar VODs o clips. No fingimos que esa función está lista. Se añadirá un adaptador independiente y opcional para proveedores/descargas autorizadas, porque los endpoints internos de la web pueden cambiar o bloquear solicitudes.

## Requisitos

- Python 3.10+
- Token OAuth de Kick (recomendado; permisos según las operaciones que quieras usar).

## Instalar

```bash
git clone https://github.com/guiojulian187-blip/Kick-mcp.git
cd Kick-mcp
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Configurar

Copia `.env.example` a `.env` y define tu token:

```bash
cp .env.example .env
```

No subas tokens ni secretos a GitHub.

## Ejecutar localmente (MCP stdio)

```bash
python server.py
```

Configura tu cliente MCP para ejecutar `python /ruta/completa/Kick-mcp/server.py`.

## Herramientas MCP

- `kick_get_channel`
- `kick_search_livestreams`
- `kick_get_user_livestreams`
- `kick_api_status`

## Próximas etapas

1. Añadir OAuth seguro para Kick.
2. Añadir adaptador de VOD/clip con fuente autorizada.
3. Añadir extracción por segmentos y análisis de momentos.
4. Integrar edición/exportación de clips.

## Referencias

- [Kick Developer Docs](https://docs.kick.com/)
- [Kick Public API Swagger](https://api.kick.com/swagger/index.html)
- [MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk)
