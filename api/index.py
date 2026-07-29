"""Vercel serverless entry — all /api/* requests are rewritten here."""

from galaxy_api import GalaxyAPIHandler


class handler(GalaxyAPIHandler):
    pass
