"""Public, read-only Common Indices MCP endpoint."""
from agent_gateway import serve_mcp
from catalog_http import deployment_catalog

store = deployment_catalog()


def app(environ, start_response):
    return serve_mcp(store, environ, start_response)
