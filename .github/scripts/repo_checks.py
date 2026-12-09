#!/usr/bin/env python3
"""Repository checks run by .github/workflows/repo-checks.yml.

1. Relative Markdown links must point at a file that exists.
2. No credentials in tracked text files.
3. No data-shaped files (participant-level or genotype formats) in the repo.

Run locally from the repo root:  python .github/scripts/repo_checks.py
Exit code 0 = clean, 1 = findings.
"""
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import unquote

LINK = re.compile(r"!?\[[^\]]*\]\(\s*<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\s*\)")
SKIP_SCHEMES = ("http://", "https://", "mailto:", "tel:", "#")

SECRETS = {
    "private key": re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    "GitHub token": re.compile(r"\b(ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{36}\b"),
    "GitHub fine-grained token": re.compile(r"\bgithub_pat_[A-Za-z0-9_]{60,}\b"),
    "AWS access key": re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    "Google API key": re.compile(r"\bAIza[0-9A-Za-z_\-]{35}\b"),
    "Slack token": re.compile(r"\bxox[baprs]-[A-Za-z0-9\-]{10,}\b"),
    "API secret key": re.compile(r"\bsk-[A-Za-z0-9_\-]{32,}\b"),
}

DATA_SUFFIXES = (
    ".sav", ".dta", ".rds", ".rdata", ".xlsx", ".xls",
    ".bed", ".bim", ".fam", ".pgen", ".pvar", ".psam",
    ".vcf", ".vcf.gz", ".bgen", ".eigenvec", ".kin0",
)


def tracked_files():
    out = subprocess.run(["git", "ls-files", "-z"], capture_output=True, check=True)
    return [Path(p) for p in out.stdout.decode("utf-8").split("\0") if p]


def check_links(path, text, problems):
    in_fence = False
    for n, line in enumerate(text.splitlines(), 1):
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        for target in LINK.findall(re.sub(r"`[^`]*`", "", line)):
            if target.startswith(SKIP_SCHEMES) or target.startswith("[Placeholder"):
                continue
            rel = unquote(target.split("#")[0].split("?")[0])
            if not rel:
                continue
            dest = Path(rel.lstrip("/")) if rel.startswith("/") else path.parent / rel
            if not dest.exists():
                problems.append(f"{path}:{n}: broken link -> {target}")


def main():
    problems = []
    for path in tracked_files():
        if not path.is_file():
            continue
        name = path.name.lower()
        if name.endswith(DATA_SUFFIXES):
            problems.append(f"{path}: data-shaped file; data does not belong in this repo")
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        for label, pattern in SECRETS.items():
            for n, line in enumerate(text.splitlines(), 1):
                if pattern.search(line):
                    problems.append(f"{path}:{n}: possible {label}")
        if name.endswith(".md"):
            check_links(path, text, problems)

    if problems:
        print(f"{len(problems)} problem(s) found:\n")
        print("\n".join(problems))
        return 1
    print("repo checks: clean")
    return 0


if __name__ == "__main__":
    sys.exit(main())
