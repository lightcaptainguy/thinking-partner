import requests
from config import LASTFM_API_KEY, LASTFM_USERNAME

BASE_URL = "http://ws.audioscrobbler.com/2.0/"


def _get(method: str, params: dict) -> dict:
    params.update({
        "method":  method,
        "api_key": LASTFM_API_KEY,
        "user":    LASTFM_USERNAME,
        "format":  "json",
    })
    r = requests.get(BASE_URL, params=params, timeout=10)
    r.raise_for_status()
    return r.json()


def get_music_taste(period: str = "overall") -> str:
    """
    Fetch top artists, top tracks, and recent scrobbles from Last.fm.
    period: overall | 7day | 1month | 3month | 6month | 12month
    """
    try:
        # Top artists
        artists_data = _get("user.gettopartists", {"limit": 10, "period": period})
        artists = artists_data.get("topartists", {}).get("artist", [])
        artist_lines = [
            f"  {i+1}. {a['name']} ({a['playcount']} plays)"
            for i, a in enumerate(artists)
        ]

        # Top tracks
        tracks_data = _get("user.gettoptracks", {"limit": 10, "period": period})
        tracks = tracks_data.get("toptracks", {}).get("track", [])
        track_lines = [
            f"  {i+1}. {t['name']} — {t['artist']['name']} ({t['playcount']} plays)"
            for i, t in enumerate(tracks)
        ]

        # User info (total scrobbles)
        info_data = _get("user.getinfo", {})
        info = info_data.get("user", {})
        total   = info.get("playcount", "?")
        country = info.get("country", "?")
        registered = info.get("registered", {}).get("#text", "?")

        # Top tags from top 5 artists
        tag_counts: dict[str, int] = {}
        for a in artists[:5]:
            try:
                tag_data = requests.get(BASE_URL, params={
                    "method":  "artist.gettoptags",
                    "artist":  a["name"],
                    "api_key": LASTFM_API_KEY,
                    "format":  "json",
                }, timeout=8).json()
                tags = tag_data.get("toptags", {}).get("tag", [])[:3]
                for t in tags:
                    name = t["name"].lower()
                    tag_counts[name] = tag_counts.get(name, 0) + int(t.get("count", 1))
            except Exception:
                pass

        top_tags = sorted(tag_counts.items(), key=lambda x: x[1], reverse=True)[:8]
        tag_line = ", ".join(t[0] for t in top_tags)

        period_label = {
            "overall": "all time",
            "7day":    "last 7 days",
            "1month":  "last month",
            "3month":  "last 3 months",
            "6month":  "last 6 months",
            "12month": "last year",
        }.get(period, period)

        result = f"""[Last.fm — {LASTFM_USERNAME} — {period_label}]
Total scrobbles: {total} | Country: {country} | Member since: {registered}

Top artists:
{chr(10).join(artist_lines)}

Top tracks:
{chr(10).join(track_lines)}

Genre tags (from top artists): {tag_line}
"""
        return result

    except requests.exceptions.RequestException as e:
        return f"[Last.fm error: {e}]"
    except Exception as e:
        return f"[Last.fm unexpected error: {e}]"
