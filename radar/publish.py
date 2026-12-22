"""Commits a run's output to main, and nothing else."""
import subprocess
import time

ALLOWED = ("data/", "docs/archive/")
ALLOWED_FILES = ("docs/index.html", "docs/.nojekyll")


def check_paths(paths):
    return [p for p in paths if ".." in p.split("/")
            or not (p.startswith(ALLOWED) or p in ALLOWED_FILES)]


def git(root, *args, check=True):
    done = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True)
    if check and done.returncode:
        raise RuntimeError(f"git {args[0]} failed: {done.stderr.strip()[-400:]}")
    return done


def changed(root):
    out = git(root, "status", "--porcelain", "-z", "--untracked-files=all", "--no-renames").stdout
    return [entry[3:] for entry in out.split("\0") if entry]


def publish(root, message, pause=2):
    """True when something was pushed. Never force-pushes."""
    paths = changed(root)
    refused = check_paths(paths)
    if refused:
        raise RuntimeError(f"refusing to publish files outside the radar output: {', '.join(refused)}")
    git(root, "fetch", "origin", "main")
    ahead = git(root, "diff", "--name-only", "origin/main...HEAD").stdout.split()
    if check_paths(ahead):
        raise RuntimeError(f"local commits touch other files: {', '.join(check_paths(ahead))}")
    if paths:
        git(root, "add", "--", *paths)
        git(root, "commit", "-m", message)
    elif not ahead:
        return False
    for attempt in range(4):
        if git(root, "push", "origin", "HEAD:refs/heads/main", check=False).returncode == 0:
            return True
        time.sleep(pause * 2 ** attempt)
        git(root, "fetch", "origin", "main")
        if git(root, "rebase", "origin/main", check=False).returncode:
            git(root, "rebase", "--abort", check=False)
            raise RuntimeError("main changed the same files; nothing was pushed")
    raise RuntimeError("push failed after 4 attempts")
