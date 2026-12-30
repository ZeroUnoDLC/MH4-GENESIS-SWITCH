"""Which commit of this repository a bundle of the Windows program was made from (notices/COMMIT.txt): the GPL's exact source."""
import subprocess

PAGE = "https://github.com/ZeroUnoDLC/MH4-GENESIS-SWITCH"


def _git(repo, *args):
    return subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True, text=True).stdout.strip()


def commit_text(repo):
    sha = _git(repo, "rev-parse", "HEAD")
    text = f"This download was made from {PAGE}\ncommit {sha}\n"
    if _git(repo, "status", "--porcelain", "--untracked-files=no"):
        text += "NOT A RELEASE: the tree had changes that are not in that commit.\n"
    return text
