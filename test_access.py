import json
import shutil
import tempfile
import unittest
from pathlib import Path

import access


class AccessTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root)
        (self.root / "people").mkdir()
        (self.root / "systems").mkdir()
        self.accounts = [f"p{i}@example.com" for i in range(12)]
        self.write("systems/company-accounts.json", json.dumps(self.accounts))
        self.write("systems/salesforce.json", json.dumps({"users": self.accounts[:4]}))
        self.write("systems/github.json", json.dumps({"developers": ["zero"]}))
        github = {"system": "github", "access": "developers", "approver": "Lead"}
        self.write("people/github.yaml", json.dumps({**github, "members": ["p0@example.com"]}))
        self.people(self.accounts[:4])
        links = {"p0@example.com": "zero", "p1@example.com": "one"}
        self.write("systems/github-sign-ins.json", json.dumps(links))

    def write(self, name, text):
        (self.root / name).write_text(text)

    def people(self, members, system="salesforce", name="users"):
        file = "github" if system == "github" else "list"
        entry = {"system": system, "access": name, "approver": "Lead", "members": members}
        self.write(f"people/{file}.yaml", json.dumps(entry))

    def plan(self):
        return access.make_plan(self.root)

    def test_no_change(self):
        self.people(self.accounts[:4])
        self.assertEqual(self.plan(), ([], []))

    def test_add_and_remove(self):
        self.people(self.accounts[1:5])
        (change,), problems = self.plan()
        self.assertEqual((change.add, change.remove), ({"p4@example.com"}, {"p0@example.com"}))
        self.assertEqual(problems, [])

    def test_github_plan_shows_emails_and_apply_uses_usernames(self):
        self.people(self.accounts[1:2], "github", "developers")
        (change,), problems = self.plan()
        self.assertEqual((change.add, change.remove), ({"p1@example.com"}, {"p0@example.com"}))
        self.assertEqual(problems, [])
        access.connect(self.root, "github").change("developers", change.add, change.remove)
        saved = json.loads((self.root / "systems/github.json").read_text())
        self.assertEqual(saved, {"developers": ["one"]})
        self.assertEqual(self.plan(), ([], []))

    def test_removes_a_github_member_who_never_signed_in(self):
        self.write("systems/github.json", json.dumps({"developers": ["zero", "unknown"]}))
        (change,), problems = self.plan()
        self.assertEqual((change.add, change.remove, problems), (set(), {"unknown"}, []))
        access.connect(self.root, "github").change("developers", change.add, change.remove)
        self.assertEqual(self.plan(), ([], []))

    def test_applied_change_leaves_nothing_to_do(self):
        self.people(self.accounts[1:5])
        (change,), _ = self.plan()
        access.FakeSystem(self.root, "salesforce").change("users", change.add, change.remove)
        self.assertEqual(self.plan(), ([], []))

    def assertBlocked(self, text):
        _, problems = self.plan()
        self.assertTrue(any(text in p for p in problems), problems)

    def test_blocks_unknown_account(self):
        self.people(self.accounts[:4] + ["stranger@example.com"])
        self.assertBlocked("no company account")

    def test_blocks_someone_who_never_signed_in_to_github(self):
        self.people(["p0@example.com", "p5@example.com"], "github", "developers")
        self.assertBlocked("has not signed in to GitHub")

    def test_blocks_duplicates(self):
        self.people(self.accounts[:4] + self.accounts[:1])
        self.assertBlocked("more than once")

    def test_blocks_protected_access(self):
        self.people(["p0@example.com"], "github", "admins")
        self.assertBlocked("protected")

    def test_blocks_large_removal(self):
        self.people(self.accounts[:1])
        self.assertBlocked("safety limit")

    def test_blocks_a_deleted_list(self):
        (self.root / "people/list.yaml").unlink()
        self.assertBlocked("describes salesforce users")

    def test_removal_limit(self):
        self.assertFalse(access.too_many_removed(2, 2))
        self.assertFalse(access.too_many_removed(3, 6))
        self.assertTrue(access.too_many_removed(3, 5))


if __name__ == "__main__":
    unittest.main()
