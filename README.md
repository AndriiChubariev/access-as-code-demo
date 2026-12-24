# Access as code demo

Who has access to what can be a list in Git.
To give someone access, you add their email to a list and open a pull request.
The pull request shows what will change, and its history records who asked and when.

Everything here is simulated.
The people are invented, the systems are JSON files, and there are no keys.
Nothing connects to a real GitHub team, Google Cloud project or Salesforce account.

## The example company

Ten people work here.
Each person is known by their work email, and that is the only thing the lists contain.
Five use GitHub, five use Salesforce, and a few of the GitHub users can also work with production in Google Cloud.

| Folder or file | What it is |
| --- | --- |
| `people/` | Who should have access: one list per access |
| `systems/` | Who has access now, in the simulated systems |
| `systems/github-sign-ins.json` | Which GitHub account belongs to which email, as GitHub remembers it after a sign-in with the company account |
| `access.py` | Compares the two, shows the difference and applies it |

## How a change works

1. Edit a list on a new branch, for example add `david@example.com` to `people/google-cloud-production.yaml`.
2. Open a pull request. A comment shows who gets or loses access, and who should approve it.
3. Merge it. The change is applied, and a new commit updates the matching file in `systems/`.

The plan is blocked when someone has no company account, when someone on a GitHub list has never signed in to GitHub with it, when a list has duplicates or is deleted, when it touches a protected access, or when it removes most of a list at once.

## What a real version would use

| In this demo | In a real setup |
| --- | --- |
| `access.py` compares the lists | OpenTofu or Terraform does, usually run by a tool such as Atlantis |
| `FakeSystem` edits a JSON file | A provider calls the API of the real system |
| `github-sign-ins.json` links an email to a GitHub account | GitHub keeps this link when the organization uses single sign-on |
| No keys | Keys come from a secret storage, such as HashiCorp Vault, Google Secret Manager or 1Password |
| The plan runs on its own | Someone trusted reads the change before the plan runs, because the plan has access to a key |
| The approver is only named in the comment | The approval is required before the change is applied |

## Run it locally

```bash
pip install -r requirements.txt
```

```bash
python access.py plan
```
