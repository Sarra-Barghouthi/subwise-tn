"""Where to watch a movie/series in Tunisia, and the cheapest way to get it (TMDB + our prices)."""
import logging

import requests
from flask import Blueprint, jsonify, request

from ..models import Service
from ..services.pricing import plan_to_dict
from ..services.tmdb import TMDBNotConfigured, where_to_watch
from .utils import error

bp = Blueprint("watch", __name__)
log = logging.getLogger("subwise.watch")


@bp.get("/watch")
def watch():
    """Where can I watch a title in Tunisia, and what is the cheapest option?
    ---
    tags: [Watch]
    parameters:
      - {in: query, name: title, type: string, required: true, example: Squid Game}
      - {in: query, name: region, type: string, default: TN}
    security: [{}, {ApiKey: []}]
    responses:
      200: {description: Streaming services carrying the title + cheapest SubWise plan for each, schema: {$ref: '#/definitions/WatchResult'}}
      400: {description: title missing or too long, schema: {$ref: '#/definitions/Error'}}
      404: {description: Title not found, schema: {$ref: '#/definitions/Error'}}
      503: {description: TMDB key not configured or TMDB unreachable, schema: {$ref: '#/definitions/Error'}}
    """
    title = request.args.get("title")
    if not title or len(title) > 100:
        return error("give a title (1-100 characters), e.g. ?title=Squid Game", 400, "invalid_parameter",
                     parameter="title")
    try:
        info = where_to_watch(title, request.args.get("region", "TN").upper())
    except TMDBNotConfigured:
        return error("TMDB_API_KEY is not configured on the server", 503, "tmdb_not_configured")
    except (requests.RequestException, ValueError, KeyError):
        log.warning("TMDB call failed for %r", title)
        return error("TMDB is unreachable right now", 503, "tmdb_unavailable")
    if not info:
        return error("title not found on TMDB", 404, "title_not_found")

    known = {s.tmdb_provider.lower(): s for s in Service.query.filter(Service.tmdb_provider.isnot(None))}
    options = []
    for provider in info["streaming"]:
        s = known.get(provider.lower())
        if not s:
            options.append({"provider": provider, "in_subwise": False})
            continue
        priced = sorted([d for d in (plan_to_dict(p) for p in s.plans) if d["true_monthly_tnd"] is not None],
                        key=lambda d: d["true_monthly_tnd"])
        options.append({"provider": provider, "in_subwise": True, "service_id": s.id,
                        "cheapest_plan": priced[0]["name"] if priced else None,
                        "true_monthly_tnd": priced[0]["true_monthly_tnd"] if priced else None})
    options.sort(key=lambda o: (o.get("true_monthly_tnd") is None, o.get("true_monthly_tnd") or 0))
    info["options"] = options
    return jsonify(info)
