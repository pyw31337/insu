
import json
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
EXPECTED = {
    "insurer-001": "org-7ba1691e2d7a",
    "insurer-002": "org-4f424406dc8b",
    "insurer-003": "org-f1abd64ce029",
    "insurer-004": "org-60508ca47b27",
    "insurer-005": "org-ad65f80777c2",
    "insurer-006": "org-55f61bbbd7da",
    "insurer-007": "org-211a7e42944f",
    "insurer-008": "org-5c4e0164a400",
    "insurer-009": "org-25e514bad062",
    "insurer-010": "org-22dadbc97a54",
    "insurer-011": "org-34cefcbdbc9b",
    "insurer-012": "org-bb51d6472964",
    "insurer-013": "org-390f2b3e6dce",
    "insurer-014": "org-62a809a107d6",
    "insurer-015": "org-bd29814ed31a",
    "insurer-016": "org-edf662d812d5",
    "insurer-017": "org-f80311697e21",
    "insurer-018": "org-b40ab49a553e",
    "insurer-019": "org-ca077cff64ef",
    "insurer-020": "org-33913904d9c2",
    "insurer-021": "org-1212947ac465",
    "insurer-022": "org-23ef7d1deae3",
    "insurer-023": "org-e8ffb5e30417",
    "insurer-024": "org-b49f511fd78a",
    "insurer-025": "org-d55fbf6fa831",
    "insurer-026": "org-364c816fd130",
    "insurer-027": "org-d103a1c71ee7",
    "insurer-028": "org-db3a65c6f6b3",
    "insurer-029": "org-95d3d9c7da7d",
    "insurer-030": "org-5ed2e7f41dfb",
    "insurer-031": "org-16c209931b03",
    "insurer-032": "org-7d85b79e3c2a",
    "insurer-033": "org-8f8177db718b"
}


class InsurerPeopleLinksTest(unittest.TestCase):
    def setUp(self):
        self.mapping = json.loads((ROOT / "data/insurer_entity_map.json").read_text(encoding="utf-8"))
        self.rows = self.mapping["insurers"]

    def test_33_insurers_have_unique_verified_people_ids(self):
        self.assertEqual(len(self.rows), 33)
        self.assertEqual({r["insurer_id"]: r["people_org_id"] for r in self.rows}, EXPECTED)
        ids = [r["people_org_id"] for r in self.rows]
        self.assertNotIn(None, ids)
        self.assertEqual(len(set(ids)), 33)
        self.assertEqual(self.mapping["counts"]["people_mapped"], 33)
        for r in self.rows:
            self.assertRegex(r["people_org_id"], r"^org-[0-9a-f]{12}$")
            self.assertEqual(r["people_url"], "https://pyw31337.github.io/people/org.html?id=" + r["people_org_id"])
            self.assertIsNone(r["people_note"])

    def test_every_insurer_ledger_entry_carries_people_mapping(self):
        seen = set()
        for path in sorted((ROOT / "ledger/name-shards/insurer").glob("*.json")):
            table = json.loads(path.read_text(encoding="utf-8"))
            for entries in table.values():
                for e in entries:
                    oid = EXPECTED[e["insurer_id"]]
                    self.assertEqual(e["people_org_id"], oid)
                    self.assertEqual(e["people_url"], "https://pyw31337.github.io/people/org.html?id=" + oid)
                    seen.add(e["insurer_id"])
        self.assertEqual(seen, set(EXPECTED))

    def test_insurer_hub_uses_direct_ids(self):
        html = (ROOT / "insurers.html").read_text(encoding="utf-8")
        self.assertNotIn("people/orgs.html?q=", html)
        items = re.findall(r'<li data-people-insurer="(insurer-\d{3})">(.*?)</li>', html, flags=re.S)
        self.assertEqual(len(items), 49)
        # 기존 허브에 함께 있던 AIA생명·캐롯손해보험·악사손해보험은 매핑 대상 33곳에 없다.
        for name in ("AIA생명", "캐롯손해보험", "악사손해보험"):
            self.assertIn('<li><span data-lets-entity="insu_insurer" data-name="' + name + '">' + name + '</span></li>', html)
        for iid, body in items:
            links = re.findall(r'<a class="lds-entity insurer-people-link" data-kind="org" href="([^"]+)"', body)
            self.assertEqual(links, ["https://pyw31337.github.io/people/org.html?id=" + EXPECTED[iid]])
        self.assertEqual({iid for iid, _ in items}, set(EXPECTED))


if __name__ == "__main__":
    unittest.main()
