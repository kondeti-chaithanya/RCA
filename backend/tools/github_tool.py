from __future__ import annotations

import base64
import json
import os
from typing import Any, Dict, Optional
from urllib.parse import quote, urlparse

import requests
from crewai.tools import tool


class GitHubCodeFetcher:
    """Fetch code context from public or private GitHub repositories."""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        cfg = config or {}
        if hasattr(cfg, "model_dump"):
            cfg = cfg.model_dump()
        self.base_url = (cfg.get("base_url") or os.getenv("GITHUB_API_URL") or "https://api.github.com").rstrip("/")
        self.token = cfg.get("token") or os.getenv("GITHUB_TOKEN")
        self.default_repo = cfg.get("default_repo")
        self.default_ref = cfg.get("default_ref") or "main"

    def _headers(self) -> Dict[str, str]:
        headers = {
            "Accept": "application/vnd.github+json",
            "User-Agent": "rca-system/1.0",
        }
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        return headers

    def _normalize_repo(self, repo: Optional[str]) -> Optional[str]:
        candidate = repo or self.default_repo
        if not candidate:
            return None

        candidate = candidate.strip()
        if candidate.startswith("http://") or candidate.startswith("https://"):
            parsed = urlparse(candidate)
            parts = [part for part in parsed.path.strip("/").split("/") if part]
            if len(parts) >= 2:
                return f"{parts[0]}/{parts[1].replace('.git', '')}"
        return candidate.replace(".git", "")

    def fetch_file_content(self, repo: Optional[str], file_path: Optional[str], ref: Optional[str] = None) -> Dict[str, Any]:
        normalized_repo = self._normalize_repo(repo)
        if not normalized_repo or not file_path:
            return {
                "status": "missing_context",
                "repo": normalized_repo,
                "path": file_path,
                "message": "GitHub fetch skipped because repo or file path is missing.",
            }

        encoded_path = quote(file_path.lstrip("/"), safe="/")
        response = requests.get(
            f"{self.base_url}/repos/{normalized_repo}/contents/{encoded_path}",
            headers=self._headers(),
            params={"ref": ref or self.default_ref},
            timeout=20,
        )

        if response.status_code == 404:
            return {
                "status": "not_found",
                "repo": normalized_repo,
                "path": file_path,
                "message": "GitHub file was not found. The local code fallback will still be used.",
            }

        response.raise_for_status()
        payload = response.json()
        content = payload.get("content", "")
        decoded = base64.b64decode(content).decode("utf-8", errors="ignore") if content else ""
        return {
            "status": "ok",
            "source": "github",
            "repo": normalized_repo,
            "path": file_path,
            "ref": ref or self.default_ref,
            "sha": payload.get("sha"),
            "content": decoded,
        }

    def fetch_commit_diff(self, repo: Optional[str], commit_sha: Optional[str]) -> Dict[str, Any]:
        normalized_repo = self._normalize_repo(repo)
        if not normalized_repo or not commit_sha:
            return {
                "status": "missing_context",
                "repo": normalized_repo,
                "commit_sha": commit_sha,
                "message": "Commit diff fetch skipped because repo or commit SHA is missing.",
            }

        response = requests.get(
            f"{self.base_url}/repos/{normalized_repo}/commits/{commit_sha}",
            headers=self._headers(),
            timeout=20,
        )
        if response.status_code == 404:
            return {
                "status": "not_found",
                "repo": normalized_repo,
                "commit_sha": commit_sha,
                "message": "Commit diff not found on GitHub.",
            }

        response.raise_for_status()
        payload = response.json()
        files = payload.get("files", [])
        return {
            "status": "ok",
            "source": "github",
            "repo": normalized_repo,
            "commit_sha": commit_sha,
            "files": [
                {
                    "filename": item.get("filename"),
                    "status": item.get("status"),
                    "additions": item.get("additions"),
                    "deletions": item.get("deletions"),
                    "changes": item.get("changes"),
                    "patch": item.get("patch"),
                }
                for item in files
            ],
        }

    def gather_context(self, context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        ctx = context or {}
        repo = ctx.get("repo") or ctx.get("repository") or self.default_repo
        file_path = ctx.get("file") or ctx.get("file_path")
        ref = ctx.get("ref") or ctx.get("branch") or ctx.get("commit_ref")
        commit_sha = ctx.get("commit_sha") or ctx.get("commit")

        result = {
            "repository": self._normalize_repo(repo),
            "file": self.fetch_file_content(repo, file_path, ref) if file_path else {
                "status": "skipped",
                "message": "No GitHub file path supplied in the alert context.",
            },
        }
        if commit_sha:
            result["commit"] = self.fetch_commit_diff(repo, commit_sha)
        return result


def create_github_tools(config: Optional[Dict[str, Any]] = None):
    fetcher = GitHubCodeFetcher(config)

    @tool("fetch_github_file_content")
    def fetch_github_file_content(repo: str, file_path: str, ref: str = "") -> str:
        """Fetch file content from a GitHub repository for RCA code analysis."""
        result = fetcher.fetch_file_content(repo=repo, file_path=file_path, ref=ref or None)
        if result.get("status") == "ok" and len(result.get("content", "")) > 12000:
            result["content"] = result["content"][:12000] + "\n... [truncated for analysis]"
        return json.dumps(result, indent=2, default=str)

    @tool("fetch_github_commit_diff")
    def fetch_github_commit_diff(repo: str, commit_sha: str) -> str:
        """Fetch GitHub commit diff metadata for recent code changes."""
        result = fetcher.fetch_commit_diff(repo=repo, commit_sha=commit_sha)
        return json.dumps(result, indent=2, default=str)

    return [fetch_github_file_content, fetch_github_commit_diff]
