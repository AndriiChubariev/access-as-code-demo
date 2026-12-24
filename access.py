"""Compare the lists in people/ with the systems, show the difference, and apply it.

python access.py plan    show what would change, and fail if a check fails
python access.py apply   run the same checks, then make the changes
"""

import json
import sys
from dataclasses import dataclass, field
from pathlib import Path

import yaml

ROOT = Path(__file__).parent
PROTECTED = {"admins"}  # nobody gets these through a pull request
RECORDS = {"company-accounts", "github-sign-ins"}  # facts about people, not access


class FakeSystem:
    """Plays the part of a provider: it lists, adds and removes people.

    A real one would call the API of GitHub, Google or Salesforce here.
    This one keeps its members in a JSON file.
    """

    def __init__(self, root, name):
        self.path = root / "systems" / f"{name}.json"

    def _read(self):
        return json.loads(self.path.read_text())

    def exists(self):
        return self.path.exists()

    def members(self, access):
        return set(self._read().get(access, []))

    def change(self, access, add, remove):
        data = self._read()
        data[access] = sorted((set(data.get(access, [])) | add) - remove)
        self.path.write_text(json.dumps(data, indent=2) + "\n")


class FakeGitHub(FakeSystem):
    """GitHub knows people by username, while the lists know only emails.

    When someone signs in to GitHub with their company account, GitHub remembers
    which username belongs to that email. A real provider would read that link.
    """

    def __init__(self, root, name):
        super().__init__(root, name)
        self.usernames = json.loads((root / "systems/github-sign-ins.json").read_text())

    def members(self, access):
        emails = {username: email for email, username in self.usernames.items()}
        return {emails.get(m, m) for m in super().members(access)}

    def change(self, access, add, remove):
        super().change(
            access,
            {self.usernames[p] for p in add},
            {self.usernames.get(p, p) for p in remove},
        )


def connect(root, name):
    return FakeGitHub(root, name) if name == "github" else FakeSystem(root, name)


@dataclass
class Change:
    file: str
    system: str
    access: str
    approver: str
    add: set = field(default_factory=set)
    remove: set = field(default_factory=set)


def too_many_removed(removed, current):
    return removed >= 3 and removed > current / 2


def make_plan(root=ROOT):
    """Return the changes to make and the problems that block them."""
    accounts = set(json.loads((root / "systems/company-accounts.json").read_text()))
    changes, problems, seen = [], [], set()

    for path in sorted((root / "people").glob("*.yaml")):
        entry = yaml.safe_load(path.read_text()) or {}
        missing = [k for k in ("system", "access", "approver", "members") if k not in entry]
        if missing:
            problems.append(f"`{path.name}` has no {', '.join(missing)}")
            continue

        name, access, emails = entry["system"], entry["access"], entry["members"] or []
        system = connect(root, name)
        if not system.exists():
            problems.append(f"`{path.name}` names an unknown system: {name}")
            continue
        if access in PROTECTED:
            problems.append(f"`{path.name}` changes {name} {access}, which is protected")
            continue
        if (name, access) in seen:
            problems.append(f"`{path.name}` repeats {name} {access} from another file")
            continue
        seen.add((name, access))

        for email in sorted({e for e in emails if emails.count(e) > 1}):
            problems.append(f"{email} is in `{path.name}` more than once")
        for email in sorted(set(emails) - accounts):
            problems.append(f"{email} in `{path.name}` has no company account")

        wanted = set(emails)
        if name == "github":
            for email in sorted(wanted - system.usernames.keys()):
                problems.append(f"{email} has not signed in to GitHub with their company account")

        current = system.members(access)
        add, remove = wanted - current, current - wanted
        if too_many_removed(len(remove), len(current)):
            problems.append(
                f"`{path.name}` removes {len(remove)} of {len(current)} people, "
                "which is over the safety limit"
            )
        if add or remove:
            changes.append(Change(path.name, name, access, entry["approver"], add, remove))

    for path in sorted((root / "systems").glob("*.json")):
        if path.stem in RECORDS:
            continue
        for access in json.loads(path.read_text()):
            if access not in PROTECTED and (path.stem, access) not in seen:
                problems.append(f"No valid file in `people/` describes {path.stem} {access}")

    return changes, problems


def report(changes, problems):
    lines = ["## Access plan", ""]
    if problems:
        lines += ["**Blocked.** Nothing can be applied until this is fixed:", ""]
        lines += [f"- {p}" for p in problems] + [""]
    if not changes:
        lines.append("No access changes.")
    for c in changes:
        lines += [f"### {c.system}: {c.access}", "", f"Approval needed from: **{c.approver}**", ""]
        lines += ["```diff"]
        lines += [f"+ {p} gets access" for p in sorted(c.add)]
        lines += [f"- {p} loses access" for p in sorted(c.remove)]
        lines += ["```", ""]
    added = sum(len(c.add) for c in changes)
    removed = sum(len(c.remove) for c in changes)
    lines += ["", f"Plan: {added} to add, {removed} to remove."]
    return "\n".join(lines)


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("plan", "apply"):
        sys.exit(__doc__)
    changes, problems = make_plan()
    print(report(changes, problems))
    if problems:
        sys.exit(1)
    if sys.argv[1] == "apply":
        for c in changes:
            connect(ROOT, c.system).change(c.access, c.add, c.remove)
        print("\nApplied.")


if __name__ == "__main__":
    main()
