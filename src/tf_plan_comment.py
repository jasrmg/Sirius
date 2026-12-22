"""build and upsert one terraform plan comment on a pull request"""

import json
import os
import sys
import urllib.error
import urllib.request

DEFAULT_MARKER = "sirius-terraform-plan"
MAX_COMMENT = 60000


def marker_text(marker):
    """return the html marker stored in the comment body"""
    name = (marker or DEFAULT_MARKER).strip() or DEFAULT_MARKER
    return f"<!-- {name} -->"


def clip(text, limit):
    """keep the comment under github's size cap"""
    if len(text) <= limit:
        return text
    note = "\n\nplan output was truncated. the full plan is in the workflow log.\n"
    keep = max(0, limit - len(note))
    return text[:keep] + note


def build_body(marker, sections):
    """return one comment that holds every folder plan"""
    parts = [marker_text(marker), "", "## Terraform plan", ""]
    if not sections:
        parts.append("no plan output was produced.")
        return clip("\n".join(parts) + "\n", MAX_COMMENT)
    for section in sections:
        directory = section.get("directory") or "unknown"
        status = section.get("status") or "unknown"
        summary = (section.get("summary") or "").strip()
        body = (section.get("body") or "").rstrip()
        parts.append(f"### `{directory}`")
        parts.append("")
        parts.append(f"status: {status}")
        if summary:
            parts.append("")
            parts.append(summary)
        parts.append("")
        parts.append("<details>")
        parts.append(f"<summary>plan for {directory}</summary>")
        parts.append("")
        parts.append("```")
        parts.append(body or "(empty)")
        parts.append("```")
        parts.append("")
        parts.append("</details>")
        parts.append("")
    return clip("\n".join(parts), MAX_COMMENT)


def plan_summary(text):
    """return the plan line terraform prints, if it is present"""
    for line in reversed((text or "").splitlines()):
        stripped = line.strip()
        if stripped.startswith("Plan:") or stripped.startswith("No changes."):
            return stripped
    return ""


def load_sections(folder):
    """read plan artifacts written as directory, status, and body files"""
    sections = []
    if not folder or not os.path.isdir(folder):
        return sections
    names = sorted(name for name in os.listdir(folder) if name.endswith(".json"))
    for name in names:
        path = os.path.join(folder, name)
        with open(path, encoding="utf-8") as handle:
            item = json.load(handle)
        body = item.get("body") or ""
        sections.append(
            {
                "directory": item.get("directory") or name,
                "status": item.get("status") or "unknown",
                "summary": item.get("summary") or plan_summary(body),
                "body": body,
            }
        )
    return sections


def api_request(url, token, method="GET", payload=None):
    """call the github api and return decoded json"""
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(url, data=data, method=method)
    request.add_header("Accept", "application/vnd.github+json")
    request.add_header("Authorization", f"Bearer {token}")
    request.add_header("X-GitHub-Api-Version", "2022-11-28")
    if data is not None:
        request.add_header("Content-Type", "application/json")
    with urllib.request.urlopen(request) as response:
        raw = response.read().decode("utf-8")
    return json.loads(raw) if raw else None


def list_comments(repo, number, token):
    """return every comment on the pull request"""
    comments = []
    page = 1
    while True:
        url = f"https://api.github.com/repos/{repo}/issues/{number}/comments?per_page=100&page={page}"
        batch = api_request(url, token) or []
        comments.extend(batch)
        if len(batch) < 100:
            return comments
        page += 1


def find_comment(comments, marker):
    """return the first comment that already holds this marker"""
    needle = marker_text(marker)
    for comment in comments:
        if needle in (comment.get("body") or ""):
            return comment
    return None


def upsert_comment(repo, number, token, marker, body):
    """create the plan comment, or replace the existing one"""
    existing = find_comment(list_comments(repo, number, token), marker)
    if existing:
        url = f"https://api.github.com/repos/{repo}/issues/comments/{existing['id']}"
        api_request(url, token, method="PATCH", payload={"body": body})
        print(f"updated plan comment {existing['id']}")
        return
    url = f"https://api.github.com/repos/{repo}/issues/{number}/comments"
    created = api_request(url, token, method="POST", payload={"body": body})
    print(f"created plan comment {created['id']}")


def main(environ=None):
    environ = os.environ if environ is None else environ
    folder = environ.get("PLAN_DIR", "")
    marker = environ.get("COMMENT_MARKER", DEFAULT_MARKER)
    body = build_body(marker, load_sections(folder))
    output = environ.get("COMMENT_BODY_FILE", "")
    if output:
        with open(output, "w", encoding="utf-8") as handle:
            handle.write(body)
    if environ.get("DRY_RUN") == "1":
        sys.stdout.write(body)
        return 0
    repo = environ.get("GITHUB_REPOSITORY", "")
    number = environ.get("PR_NUMBER", "")
    token = environ.get("GITHUB_TOKEN", "")
    if not repo or not number or not token:
        sys.stderr.write("GITHUB_REPOSITORY, PR_NUMBER, and GITHUB_TOKEN are required\n")
        return 1
    try:
        upsert_comment(repo, number, token, marker, body)
    except urllib.error.HTTPError as error:
        sys.stderr.write(f"github api returned {error.code}\n")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
