"""Rules engine. Each finding has evidence, plain-words impact, and a PnP fix.

Fixes are text only. Nothing here runs PowerShell.
"""
from dataclasses import dataclass, field
from datetime import date

SEVERITIES = ["High", "Medium", "Low"]
SENSITIVE_LABELS = {"confidential", "highly confidential", "restricted"}
STALE_MONTHS = 12


@dataclass
class Finding:
    rule: str
    severity: str
    site_url: str
    site_title: str
    evidence: str
    why: str
    fix: str


def ps(value):
    """Quote a value as a PowerShell single-quoted literal (untrusted input)."""
    clean = "".join(ch for ch in str(value) if ch.isprintable())
    return "'" + clean.replace("'", "''") + "'"


def _months_between(older, newer):
    return (newer.year - older.year) * 12 + (newer.month - older.month) - (1 if newer.day < older.day else 0)


def _admin_note():
    return "# Connect to the tenant admin site first, for example:\n# Connect-PnPOnline -Url https://<tenant>-admin.sharepoint.com -Interactive\n"


def check_site(site, today):
    out = []
    url, title = site["url"], site["title"]
    sensitive = site["sensitivity"].lower() in SENSITIVE_LABELS

    def add(rule, sev, evidence, why, fix):
        out.append(Finding(rule, sev, url, title, evidence, why, fix))

    # 1. External sharing on a sensitive site
    if sensitive and site["external_sharing"].lower() not in ("", "disabled", "off"):
        add("External sharing on a sensitive site", "High",
            f"Label '{site['sensitivity']}', external sharing set to '{site['external_sharing']}'.",
            "Content marked sensitive can be shared with people outside your company.",
            _admin_note() + f"Set-PnPTenantSite -Identity {ps(url)} -SharingCapability Disabled")

    # 2. Orphaned owner
    active = [o for o in site["owners"] if o["active"]]
    if not active:
        if site["owners"]:
            ev = "All owners are disabled or deleted: " + ", ".join(o["upn"] for o in site["owners"]) + "."
        else:
            ev = "The site has no owners."
        add("Orphaned site (no active owner)", "High", ev,
            "Nobody is responsible for access reviews or clean-up, and nobody can approve requests.",
            _admin_note() + f"Set-PnPTenantSite -Identity {ps(url)} -Owners {ps('<new.owner@yourtenant.com>')}"
            "  # replace with a real active user")

    # 3. Guests with edit rights
    editors = [g for g in site["guests"] if g["permission"].lower() in ("edit", "contribute", "full control", "owner")]
    if editors:
        lines = [f"Connect-PnPOnline -Url {ps(url)} -Interactive"]
        for g in editors:
            lines.append(f"$u = Get-PnPUser | Where-Object {{ $_.Email -eq {ps(g['email'])} }}")
            lines.append("Set-PnPWebPermission -User $u -RemoveRole 'Edit'")
            lines.append("Set-PnPWebPermission -User $u -AddRole 'Read'")
        add("Guest users with edit rights", "High" if sensitive else "Medium",
            "Guests with edit or higher: " + ", ".join(f"{g['email']} ({g['permission']})" for g in editors) + ".",
            "People outside your company can change or delete your files.",
            "\n".join(lines))

    # 4. Untouched 12+ months
    last = site["last_activity"]
    if last is None:
        add("Site with no activity date", "Low", "No last activity date in the export.",
            "Cannot tell if the site is still used.", _admin_note() + f"Get-PnPTenantSite -Identity {ps(url)} | Select Url, LastContentModifiedDate")
    elif _months_between(last, today) >= STALE_MONTHS:
        m = _months_between(last, today)
        add("Site untouched for 12 months or more", "Low",
            f"Last activity {last.isoformat()} ({m} months ago).",
            "Unused sites keep old permissions and data that nobody watches. Set read-only now, delete later after owner sign-off.",
            _admin_note() + f"Set-PnPTenantSite -Identity {ps(url)} -LockState ReadOnly"
            "  # undo with -LockState Unlock")

    # 5. Everyone links
    if site["everyone_links"]:
        edit = any(l["permission"].lower() == "edit" for l in site["everyone_links"])
        lines = [f"Connect-PnPOnline -Url {ps(url)} -Interactive"]
        for l in site["everyone_links"]:
            lines.append(f"Remove-PnPFileSharingLink -FileUrl {ps(url.rstrip('/') + '/' + l['path'].lstrip('/'))} -Force")
        add("Everyone links", "High" if (edit or sensitive) else "Medium",
            "Links open to everyone: " + ", ".join(f"{l['path']} ({l['permission']})" for l in site["everyone_links"]) + ".",
            "Anyone in the company, or anyone with the link, can open these items. They are easy to forward and hard to track.",
            "\n".join(lines))
    return out


def run_rules(sites, today=None):
    today = today or date.today()
    findings = [f for s in sites for f in check_site(s, today)]
    findings.sort(key=lambda f: (SEVERITIES.index(f.severity), f.site_url, f.rule))
    return findings
