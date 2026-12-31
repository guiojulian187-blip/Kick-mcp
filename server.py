"""Kick MCP: read-only tools for Kick's documented public API.

VOD and clip downloads are intentionally not implemented here: Kick's
official public API currently documents no VOD/clip listing or download
endpoints. Keep any future downloader as a separate, clearly identified
adapter and respect Kick's terms and creator permissions.
"""
from __future__ import annotations

import os
from typing import Any

import httpx
from dotenv import load_dotenv
from mcp.server.fastmcp import FastMCP

from lyxel_editor import analyze_video, auto_edit_video, probe_video, render_clip

load_dotenv()

mcp = FastMCP("Kick MCP")
API_BASE = os.getenv("KICK_API_BASE", "https://api.kick.com").rstrip("/")
TIMEOUT = httpx.Timeout(20.0, connect=10.0)


def _headers() -> dict[str, str]:
    headers = {"Accept": "application/json", "User-Agent": "Kick-MCP/0.1"}
    token = os.getenv("KICK_ACCESS_TOKEN", "").strip()
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


async def _get(path: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
    url = f"{API_BASE}{path}"
    async with httpx.AsyncClient(timeout=TIMEOUT, follow_redirects=True) as client:
        response = await client.get(url, params=params, headers=_headers())
        if response.status_code == 401:
            return {
                "ok": False,
                "error": "Kick rechazó la autenticación. Configura un token OAuth válido en KICK_ACCESS_TOKEN.",
                "status_code": 401,
            }
        if response.status_code == 403:
            return {
                "ok": False,
                "error": "Kick denegó el acceso. Revisa los permisos/scopes de tu aplicación.",
                "status_code": 403,
            }
        if response.status_code == 429:
            return {
                "ok": False,
                "error": "Límite de solicitudes de Kick alcanzado. Espera antes de reintentar.",
                "status_code": 429,
            }
        response.raise_for_status()
        try:
            data = response.json()
        except ValueError:
            return {"ok": False, "error": "Kick devolvió una respuesta que no es JSON."}
        return {"ok": True, "data": data}


@mcp.tool()
async def kick_api_status() -> dict[str, Any]:
    """Comprueba configuración básica del servidor y presencia de token (sin mostrarlo)."""
    return {
        "server": "Kick MCP",
        "api_base": API_BASE,
        "token_configured": bool(os.getenv("KICK_ACCESS_TOKEN", "").strip()),
        "capabilities": [
            "buscar transmisiones en directo",
            "consultar directos por ID de usuario",
            "analizar grabaciones locales con transcripción",
            "clasificar momentos destacados",
            "exportar clips verticales con subtítulos y audio normalizado",
        ],
        "not_available_in_official_api": [
            "listar VODs",
            "descargar VODs",
            "listar clips",
            "descargar clips",
        ],
    }


@mcp.tool()
async def kick_search_livestreams(
    category_id: list[int] | None = None,
    language_code: list[str] | None = None,
    limit: int = 100,
    cursor: str | None = None,
) -> dict[str, Any]:
    """Lista directos activos con filtros oficiales y paginación por cursor.

    Para buscar un canal concreto, usa kick_get_channel y luego
    kick_get_user_livestreams con su broadcaster_user_id.
    """
    safe_limit = max(1, min(int(limit), 1000))
    params: dict[str, Any] = {"limit": safe_limit}
    if category_id:
        params["category_id"] = [int(value) for value in category_id[:25]]
    if language_code:
        params["language_code"] = [value.strip() for value in language_code[:25] if value.strip()]
    if cursor:
        params["cursor"] = cursor
    return await _get("/public/v2/livestreams", params)


@mcp.tool()
async def kick_get_channel(slug: str) -> dict[str, Any]:
    """Consulta información pública de un canal usando su nombre de usuario/slug."""
    clean_slug = slug.strip().lower().lstrip("@")
    if not clean_slug:
        return {"ok": False, "error": "Debes indicar el nombre del canal."}
    return await _get("/public/v1/channels", {"slug": clean_slug})


@mcp.tool()
async def kick_get_user_livestreams(user_ids: list[int]) -> dict[str, Any]:
    """Obtiene directos activos para uno o varios broadcaster user IDs."""
    ids = list(dict.fromkeys(int(value) for value in user_ids))[:50]
    if not ids:
        return {"ok": False, "error": "Debes proporcionar al menos un user ID de Kick."}
    params: list[tuple[str, str]] = [("broadcaster_user_id", str(value)) for value in ids]
    url = f"{API_BASE}/public/v1/users/livestreams"
    async with httpx.AsyncClient(timeout=TIMEOUT, follow_redirects=True) as client:
        response = await client.get(url, params=params, headers=_headers())
        if response.status_code in (401, 403, 429):
            return {"ok": False, "status_code": response.status_code, "error": response.text[:500]}
        response.raise_for_status()
        return {"ok": True, "data": response.json()}



@mcp.tool()
async def lyxel_probe_video(video_path: str) -> dict[str, Any]:
    """Lee metadatos de un archivo de vídeo local usando FFprobe."""
    try:
        return {"ok": True, **probe_video(video_path)}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


@mcp.tool()
async def lyxel_find_highlights(
    video_path: str,
    clip_seconds: int = 35,
    model_size: str = "tiny",
    language: str = "es",
    top_n: int = 8,
) -> dict[str, Any]:
    """Transcribe un vídeo local y propone momentos destacados ordenados por puntuación."""
    try:
        return {"ok": True, **analyze_video(video_path, clip_seconds, model_size, language, top_n)}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


@mcp.tool()
async def lyxel_render_clip(
    video_path: str,
    output_path: str,
    start_seconds: float,
    duration_seconds: float = 35,
    transcript: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Exporta un clip vertical 1080x1920 con audio normalizado y subtítulos si hay transcripción."""
    try:
        return render_clip(video_path, output_path, start_seconds, duration_seconds, transcript)
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


@mcp.tool()
async def lyxel_auto_edit(
    video_path: str,
    output_dir: str,
    clip_seconds: int = 35,
    top_n: int = 5,
    model_size: str = "tiny",
    language: str = "es",
) -> dict[str, Any]:
    """Analiza una grabación local y exporta automáticamente los mejores clips verticales."""
    try:
        return auto_edit_video(video_path, output_dir, clip_seconds, top_n, model_size, language)
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


if __name__ == "__main__":
    mcp.run()
