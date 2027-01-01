"""
External API #2: TMDB (The Movie Database), free key at themoviedb.org.
Used for "Where can I watch X in Tunisia?". Watch-provider data is powered by JustWatch
(attribution required).
"""
import os

import requests

BASE = "https://api.themoviedb.org/3"


class TMDBNotConfigured(Exception):
    pass


def _get(path, **params):
    key = os.environ.get("TMDB_API_KEY")
    if not key:
        raise TMDBNotConfigured()
    params["api_key"] = key
    r = requests.get(f"{BASE}{path}", params=params, timeout=8)
    r.raise_for_status()
    return r.json()


def where_to_watch(title, region="TN"):
    """Search a movie/series and return the streaming services that carry it in `region`."""
    results = _get("/search/multi", query=title, include_adult="false").get("results", [])
    results = [r for r in results if r.get("media_type") in ("movie", "tv")]
    if not results:
        return None
    item = results[0]
    media = item["media_type"]
    providers = _get(f"/{media}/{item['id']}/watch/providers").get("results", {}).get(region, {})
    return {
        "title": item.get("title") or item.get("name"),
        "media_type": media,
        "year": (item.get("release_date") or item.get("first_air_date") or "")[:4],
        "poster": f"https://image.tmdb.org/t/p/w200{item['poster_path']}" if item.get("poster_path") else None,
        "streaming": [p["provider_name"] for p in providers.get("flatrate", [])],
        "region": region,
        "attribution": "Streaming data by JustWatch via TMDB",
    }
