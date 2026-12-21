"""Self check for the rules engine. Run: python -m unittest discover -s tests"""
import unittest
from datetime import date
from pathlib import Path

from tenant_drift_doctor.parser import parse_csv, parse_json
from tenant_drift_doctor.report import render_report
from tenant_drift_doctor.rules import ps, run_rules

DATA = Path(__file__).resolve().parent.parent / "data"
TODAY = date(2026, 12, 21)

EXPECTED = {
    "External sharing on a sensitive site": "HR-Payroll",
    "Orphaned site (no active owner)": "Old-Intranet",
    "Guest users with edit rights": "Project-Falcon",
    "Site untouched for 12 months or more": "Team-Offsite-2022",
    "Everyone links": "Marketing-Assets",
}


class RulesTest(unittest.TestCase):
    def findings(self):
        return run_rules(parse_json((DATA / "sample_tenant.json").read_text()), TODAY)

    def test_every_rule_fires_on_planted_site(self):
        found = {(f.rule, f.site_url.rsplit("/", 1)[1]) for f in self.findings()}
        for rule, site in EXPECTED.items():
            self.assertIn((rule, site), found)

    def test_clean_site_has_no_findings(self):
        self.assertFalse([f for f in self.findings() if f.site_url.endswith("IT-Helpdesk")])

    def test_csv_and_json_agree(self):
        j = run_rules(parse_json((DATA / "sample_tenant.json").read_text()), TODAY)
        c = run_rules(parse_csv((DATA / "sample_tenant.csv").read_text()), TODAY)
        self.assertEqual([(f.rule, f.site_url, f.severity) for f in j],
                         [(f.rule, f.site_url, f.severity) for f in c])

    def test_every_finding_has_evidence_and_fix(self):
        for f in self.findings():
            self.assertTrue(f.evidence and f.why and f.fix)

    def test_boundary_is_twelve_months(self):
        for d, n in (("2025-12-21", 1), ("2025-12-22", 0)):
            site = parse_json('[{"url":"u","owners":[{"upn":"a"}],"lastActivity":"%s"}]' % d)
            self.assertEqual(len(run_rules(site, TODAY)), n, d)

    def test_untrusted_values_are_escaped(self):
        self.assertEqual(ps("a'b\nc"), "'a''bc'")
        site = parse_json('[{"url":"<script>x</script>","owners":[]}]')
        html = render_report(run_rules(site, TODAY), 1, TODAY)
        self.assertNotIn("<script>x", html)


if __name__ == "__main__":
    unittest.main()
