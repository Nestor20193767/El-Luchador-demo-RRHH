import argparse

from app.config import get_settings
from app.server import mcp


def main() -> None:
    settings = get_settings()
    parser = argparse.ArgumentParser(
        description="Servidor MCP de WhatsApp (Meta Cloud API) para El Luchador RRHH"
    )
    parser.add_argument(
        "--transport",
        choices=["stdio", "streamable-http"],
        default="stdio",
        help="Transporte MCP: 'stdio' para clientes locales/IDE o 'streamable-http' para red/Azure.",
    )
    parser.add_argument("--host", default=settings.http_host, help="Host HTTP (solo streamable-http)")
    parser.add_argument("--port", type=int, default=settings.http_port, help="Puerto HTTP (solo streamable-http)")
    args = parser.parse_args()

    if args.transport == "streamable-http":
        mcp.settings.host = args.host
        mcp.settings.port = args.port
        mcp.run(transport="streamable-http")
    else:
        mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
