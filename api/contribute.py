"""Serve the Common Indices contributor module through the existing Vercel project."""
from contributions.web import deployment_app


def app(environ, start_response):
    return deployment_app()(environ, start_response)
