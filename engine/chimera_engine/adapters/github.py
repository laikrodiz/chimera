"""GitHub adapter for the pull-request gate.

Identity is the pull request author's login. Approvals are pull request reviews whose latest
state is APPROVED *for the current head commit*: an approval of an earlier revision does not
count. The adapter is trusted only inside GitHub Actions on a pull_request(_review) event;
the workflow must run the engine from the base branch checkout (see .github/workflows).
"""
from __future__ import annotations

import json
import os
import urllib.request


class GitHubPlatform:
    name = "github"

    def __init__(self, root, base=None, fetch=None, env=None):
        self.root = root
        self.env = env if env is not None else os.environ
        self._fetch = fetch or self._http
        path = self.env.get("GITHUB_EVENT_PATH")
        self.event = {}
        if path and os.path.isfile(path):
            with open(path, encoding="utf-8") as handle:
                self.event = json.load(handle)
        self.pr = self.event.get("pull_request") or {}
        self._base = base
        self.trusted = (self.env.get("GITHUB_ACTIONS") == "true"
                        and self.env.get("GITHUB_EVENT_NAME") in {"pull_request", "pull_request_review"}
                        and bool(self.pr))

    def author(self):
        return (self.pr.get("user") or {}).get("login", "unknown")

    def base(self):
        return self._base or self.pr.get("base", {}).get("sha") or "origin/main"

    def approvals(self):
        if not self.pr:
            return []
        repo, number = self.env.get("GITHUB_REPOSITORY"), self.pr.get("number")
        head = (self.pr.get("head") or {}).get("sha")
        api = self.env.get("GITHUB_API_URL", "https://api.github.com")
        latest, page = {}, 1
        while True:
            batch = self._fetch(f"{api}/repos/{repo}/pulls/{number}/reviews?per_page=100&page={page}")
            for review in batch:
                login = (review.get("user") or {}).get("login")
                if login and review.get("state") in {"APPROVED", "CHANGES_REQUESTED", "DISMISSED"}:
                    latest[login] = review
            if len(batch) < 100:
                break
            page += 1
        return sorted(login for login, r in latest.items()
                      if r.get("state") == "APPROVED" and r.get("commit_id") == head)

    def _http(self, url):
        request = urllib.request.Request(url, headers={
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {self.env.get('GITHUB_TOKEN', '')}",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "chimera-gate"})
        with urllib.request.urlopen(request, timeout=30) as response:
            return json.load(response)
