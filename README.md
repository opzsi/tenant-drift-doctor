# Tenant Drift Doctor

Upload a SharePoint / Microsoft 365 tenant export. Get a risk report grouped by severity, with evidence and copy-ready PnP PowerShell fixes, in under a minute.

## Problem

A tenant nobody has audited collects drift: sensitive sites open to outsiders, sites with no owner, guests who can edit, abandoned sites, and "Everyone" links. Finding these by hand across hundreds of sites takes days.

## User

An M365 admin who has just been handed a tenant and needs to know what is risky first.

## Approach

Python standard library only. No install step, no paid service, no network calls.

- `parser.py` reads a JSON or CSV export into one site shape.
- `rules.py` runs five rules and returns findings with severity, evidence, a plain-words reason, and a PnP PowerShell fix.
- `report.py` renders one self-contained HTML file.
- `app.py` is a local web UI (127.0.0.1 only) and a CLI.

| Rule | Severity |
|---|---|
| External sharing on a sensitive site (label Confidential, Highly Confidential, Restricted) | High |
| Orphaned site: no owner, or every owner disabled | High |
| Guests with Edit or higher | Medium (High on a sensitive site) |
| Everyone links | Medium (High if Edit, or on a sensitive site) |
| No activity for 12 or more months | Low |

Fixes are text only. The tool never connects to a tenant and never runs PowerShell. Values from the export are quoted as PowerShell literals and HTML-escaped.

## Run the demo

Needs Python 3.9 or newer.

```
python -m tenant_drift_doctor.app
```

Open http://127.0.0.1:8000, click **Run demo (synthetic data)**, then **Download report**. The report is one HTML file.

Or from the command line:

```
python -m tenant_drift_doctor.app data/sample_tenant.json -o report.html
```

Run the self check:

```
python -m unittest discover -s tests
```

## Export format

JSON: `{"sites": [{"url", "title", "sensitivity", "externalSharing", "lastActivity", "owners": [{"upn", "active"}], "guests": [{"email", "permission"}], "everyoneLinks": [{"path", "permission"}]}]}`

CSV: one row per site with columns `Url, Title, Sensitivity, ExternalSharing, LastActivity, Owners, Guests, EveryoneLinks`. List columns use `;` between items and `|` inside an item: `Owners` is `upn|active` or `upn|disabled`, `Guests` is `email|Edit`, `EveryoneLinks` is `path|Edit`.

See `data/sample_tenant.json` and `data/sample_tenant.csv`. Both are synthetic (fake `contoso-demo` tenant, `example.com` addresses) with a problem planted for each rule and one clean site. Dates in the sample are fixed, so after about December 2027 the "clean" sites will also show as untouched.

## Limits

- This is not an official Microsoft export format. You may need to map your own export (for example from the SharePoint admin center, Graph, or PnP scripts) into the JSON or CSV shape above.
- "Sensitive" is decided by the label in the export only. Site names are not guessed.
- Everyone links are listed per item as given in the export. The tool does not discover them.
- The PnP fixes were written from the PnP.PowerShell documentation and have not been run against a live tenant. PowerShell was not available where this was built. Check each with `Get-Help <cmdlet>`, try it on a test site, and confirm the cmdlet exists in your PnP.PowerShell version. The orphaned-owner fix contains a placeholder address you must replace.
- Five rules only. Output is a review aid, not a compliance verdict.
- 10 MB upload limit. Single user, local only. Not for hosting on the internet.

## AI disclosure

Built with Kiro (AI assistant). Reviewed by Muhamad Fahrurrozi.

## Money path

This is a public portfolio project for Opzsi, a SharePoint consulting practice, and for my job hunt. It shows how I audit a tenant: define the risks, find them with evidence, and give the admin a safe, reviewable fix. It uses synthetic data only and holds no credentials.
