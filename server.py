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
    query: str = "",
    category_id: int | None = None,
    language: str | None = None,
    limit: int = 20,
) -> dict[str, Any]:
    """Busca directos usando el endpoint oficial paginado de Kick.

    query puede contener texto de búsqueda si el endpoint lo admite.
    limit se limita a 1..50 para evitar solicitudes excesivas.
    """
    safe_limit = max(1, min(int(limit), 50))
    params: dict[str, Any] = {"limit": safe_limit}
    if query.strip():
        params["query"] = query.strip()
    if category_id is not None:
        params["category_id"] = int(category_id)
    if language and language.strip():
        params["language"] = language.strip()
    return await _get("/public/v2/livestreams", params)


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


if __name__ == "__main__":
    mcp.run()
