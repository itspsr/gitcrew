#!/usr/bin/env python3
"""Run a project's release workflow with five dedicated agents."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from urllib.parse import urlsplit
from urllib.request import urlopen


class WorkflowError(Exception):
    pass


def git(root, *args):
    result = subprocess.run(
        ["git", *args], cwd=root, capture_output=True, text=True, timeout=120,
    )
    if result.returncode:
        raise WorkflowError(result.stderr.strip() or "Git command failed")
    return result.stdout.strip()


def validate_command(config, name):
    argv = config.get(name)
    if not isinstance(argv, list) or not argv or not all(
        isinstance(arg, str) and arg for arg in argv
    ):
        raise WorkflowError(f"Configure '{name}' as an array of command arguments")
    return argv


def command(root, config, name, revision):
    argv = validate_command(config, name)
    env = {**os.environ, "GITCREW_COMMIT": revision}
    subprocess.run(argv, cwd=root, env=env, check=True, timeout=900)


class RunAgent:
    def execute(self, root, config, revision):
        command(root, config, "run", revision)


class TestAgent:
    def execute(self, root, config, revision):
        command(root, config, "test", revision)


class PushAgent:
    def __init__(self, remote, branch):
        self.remote = remote
        self.ref = f"refs/heads/{branch}"

    def execute(self, root, config, revision):
        git(root, "push", "--porcelain", "--", self.remote, f"{revision}:{self.ref}")

    def verify_revision(self, root, revision):
        result = git(root, "ls-remote", "--refs", "--", self.remote, self.ref)
        if result.split() != [revision, self.ref]:
            raise WorkflowError("The remote branch does not point to the tested commit")


class DeployAgent:
    def __init__(self, push):
        self.push = push

    def execute(self, root, config, revision):
        self.push.verify_revision(root, revision)
        command(root, config, "deploy", revision)


class VerifyAgent:
    def __init__(self, push):
        self.push = push

    def execute(self, root, config, revision):
        self.push.verify_revision(root, revision)
        url = config["health_url"]
        for attempt in range(6):
            try:
                with urlopen(url, timeout=5) as response:
                    healthy = 200 <= response.status < 300
                    payload = json.loads(response.read(65537))
                    if healthy and isinstance(payload, dict) and payload.get("commit") == revision:
                        return
            except (OSError, ValueError) as error:
                last_error = str(error)
            else:
                last_error = "Health response did not report the tested commit"
            if attempt < 5:
                time.sleep(2)
        raise WorkflowError(last_error)


def assert_snapshot(root, revision):
    if git(root, "rev-parse", "HEAD") != revision or git(
        root, "status", "--porcelain", "--untracked-files=all",
    ):
        raise WorkflowError("The checkout changed or contains uncommitted files")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["check", "release", "verify"])
    parser.add_argument("--repo", type=Path, default=Path.cwd())
    parser.add_argument("--config", type=Path, default=Path("gitcrew.json"))
    parser.add_argument("--remote", default="origin")
    parser.add_argument("--branch", help="Destination branch. Defaults to the checked-out branch.")
    args = parser.parse_args()
    try:
        root = Path(git(args.repo.resolve(), "rev-parse", "--show-toplevel"))
        config = json.loads((root / args.config).read_text(encoding="utf-8"))
        if not isinstance(config, dict):
            raise WorkflowError("The configuration must be a JSON object")
        revision = git(root, "rev-parse", "--verify", "HEAD^{commit}")
        assert_snapshot(root, revision)

        stages = [RunAgent(), TestAgent()]
        if args.mode != "check":
            branch = args.branch or git(root, "symbolic-ref", "--short", "HEAD")
            git(root, "check-ref-format", f"refs/heads/{branch}")
            git(root, "remote", "get-url", "--", args.remote)
            url = config.get("health_url")
            if not isinstance(url, str) or not urlsplit(url).hostname or (
                urlsplit(url).scheme not in {"http", "https"}
            ):
                raise WorkflowError("Configure 'health_url' as an HTTP or HTTPS URL")
            push = PushAgent(args.remote, branch)
            stages = [VerifyAgent(push)] if args.mode == "verify" else [
                *stages, push, DeployAgent(push), VerifyAgent(push),
            ]
            if args.mode == "release":
                for name in ("run", "test", "deploy"):
                    validate_command(config, name)

        for agent in stages:
            assert_snapshot(root, revision)
            name = type(agent).__name__
            print(f"[{name}] Starting", flush=True)
            try:
                agent.execute(root, config, revision)
                assert_snapshot(root, revision)
            except (WorkflowError, OSError, subprocess.SubprocessError) as error:
                raise WorkflowError(f"{name}: {error}") from error
            print(f"[{name}] Passed", flush=True)
        print(f"{args.mode} passed for {revision}")
        return 0
    except (WorkflowError, OSError, ValueError, subprocess.SubprocessError) as error:
        print(f"GitCrew: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
