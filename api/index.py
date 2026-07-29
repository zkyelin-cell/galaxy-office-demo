"""Vercel serverless entry — API only; static pages are served from public/."""

from galaxy_api import GalaxyAPIHandler


class handler(GalaxyAPIHandler):
    pass
