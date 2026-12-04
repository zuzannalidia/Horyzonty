"""Publish the prepared source using the user's own GitHub CLI authentication."""

import argparse
import re
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def run(*args, capture=False, check=True):
    return subprocess.run(args, cwd=ROOT, text=True, capture_output=capture, check=check)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--name", default="horyzonty-travel-planner")
    parser.add_argument("--visibility", choices=["private", "public"], default="private")
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,99}", args.name):
        parser.error("Use a repository name containing letters, digits, dot, underscore or dash")
    for executable in ("git", "gh"):
        if not shutil.which(executable):
            parser.error(f"Install {executable} first; see README.md")
    if run("gh", "auth", "status", check=False).returncode:
        parser.error("Run gh auth login in your terminal, then rerun this script")
    top = run("git", "rev-parse", "--show-toplevel", capture=True, check=False)
    if top.returncode == 0 and Path(top.stdout.strip()).resolve() != ROOT:
        parser.error(
            "This directory is inside another repository. Move it outside that repository first."
        )
    if top.returncode != 0:
        run("git", "init", "-b", "main")
    if run("git", "remote", "get-url", "origin", capture=True, check=False).returncode == 0:
        parser.error(
            "origin already exists. Review it and use git push; this script never overwrites remotes."
        )
    for key in ("user.name", "user.email"):
        if run("git", "config", "--get", key, capture=True, check=False).returncode:
            parser.error(f"Set your Git identity first: git config {key} YOUR_VALUE")
    branch = run("git", "branch", "--show-current", capture=True).stdout.strip()
    if branch != "main":
        parser.error(f"Current branch is {branch!r}. Switch to main before publishing.")
    run("git", "add", "--all")
    if run("git", "diff", "--cached", "--quiet", check=False).returncode:
        run("git", "commit", "-m", "Prepare Horyzonty travel planner")
    result = run(
        "gh",
        "repo",
        "create",
        args.name,
        "--" + args.visibility,
        "--source",
        ".",
        "--remote",
        "origin",
        "--description",
        "Local travel planning with Ollama, LangGraph, Neo4j and Chroma",
        check=False,
    )
    if result.returncode:
        parser.exit(
            result.returncode,
            "Repository creation failed. Check the message above; no force-push was attempted.\n",
        )
    if run("git", "push", "-u", "origin", "main", check=False).returncode:
        parser.exit(
            1,
            "Repository created but push failed. Run gh auth setup-git, then git push -u origin main.\n",
        )
    run("gh", "repo", "view", "--json", "url", "--jq", ".url")


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as error:
        raise SystemExit(error.returncode) from error
