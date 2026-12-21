"""Parse a tenant export (JSON or CSV) into a list of site dicts.

Normalised site shape:
  url, title, sensitivity, external_sharing, last_activity (date or None),
  owners  [{"upn": str, "active": bool}],
  guests  [{"email": str, "permission": str}],
  everyone_links [{"path": str, "permission": str}]
"""
import csv
import io
import json
from datetime import date, datetime

CSV_COLUMNS = ["Url", "Title", "Sensitivity", "ExternalSharing", "LastActivity",
               "Owners", "Guests", "EveryoneLinks"]


class ExportError(ValueError):
    pass


def _date(value):
    value = (value or "").strip()
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).date()
    except ValueError:
        raise ExportError(f"Bad date '{value}'. Use YYYY-MM-DD.")


def _pairs(text):
    """'a|x;b|y' -> [('a','x'),('b','y')]. Missing second part gives ''."""
    out = []
    for part in (text or "").split(";"):
        part = part.strip()
        if part:
            left, _, right = part.partition("|")
            out.append((left.strip(), right.strip()))
    return out


def _site(url, title, sensitivity, sharing, last, owners, guests, links):
    if not url:
        raise ExportError("Every site needs a Url.")
    return {
        "url": url.strip(),
        "title": (title or url).strip(),
        "sensitivity": (sensitivity or "").strip(),
        "external_sharing": (sharing or "").strip(),
        "last_activity": last,
        "owners": owners,
        "guests": guests,
        "everyone_links": links,
    }


def parse_csv(text):
    reader = csv.DictReader(io.StringIO(text))
    missing = [c for c in CSV_COLUMNS if c not in (reader.fieldnames or [])]
    if missing:
        raise ExportError("CSV is missing columns: " + ", ".join(missing))
    sites = []
    for row in reader:
        sites.append(_site(
            row["Url"], row["Title"], row["Sensitivity"], row["ExternalSharing"],
            _date(row["LastActivity"]),
            [{"upn": u, "active": s.lower() != "disabled"} for u, s in _pairs(row["Owners"])],
            [{"email": e, "permission": p or "Read"} for e, p in _pairs(row["Guests"])],
            [{"path": p, "permission": perm or "View"} for p, perm in _pairs(row["EveryoneLinks"])],
        ))
    return sites


def parse_json(text):
    try:
        data = json.loads(text)
    except json.JSONDecodeError as e:
        raise ExportError(f"Invalid JSON: {e}")
    raw = data.get("sites") if isinstance(data, dict) else data
    if not isinstance(raw, list):
        raise ExportError("JSON must be a list of sites or an object with a 'sites' list.")
    sites = []
    for s in raw:
        if not isinstance(s, dict):
            raise ExportError("Each site must be a JSON object.")
        sites.append(_site(
            s.get("url"), s.get("title"), s.get("sensitivity"), s.get("externalSharing"),
            _date(s.get("lastActivity")),
            [{"upn": o.get("upn", ""), "active": o.get("active", True)} for o in s.get("owners", [])],
            [{"email": g.get("email", ""), "permission": g.get("permission", "Read")} for g in s.get("guests", [])],
            [{"path": l.get("path", ""), "permission": l.get("permission", "View")} for l in s.get("everyoneLinks", [])],
        ))
    return sites


def parse_export(text, filename=""):
    """Pick the parser from the file name, falling back to content sniffing."""
    text = text.lstrip("\ufeff")
    name = filename.lower()
    if name.endswith(".csv"):
        return parse_csv(text)
    if name.endswith(".json") or text.lstrip().startswith(("{", "[")):
        return parse_json(text)
    return parse_csv(text)
