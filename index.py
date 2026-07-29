"""Vercel entry point — handles /api/*; static pages come from public/."""

from galaxy_api import GalaxyAPIHandler


class handler(GalaxyAPIHandler):
    pass
