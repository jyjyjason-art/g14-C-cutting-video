import re
import subprocess
import sys


COMMANDS = [
    ["cmd.exe", "/c", "wsl", "-d", "Ubuntu", "-u", "jun", "--", "openclaw", "dashboard", "--no-open"],
    ["cmd.exe", "/c", "wsl", "-d", "Ubuntu", "-u", "jun", "--", "openclaw", "status"],
]

PATTERNS = [
    r"Dashboard URL:\s*(\S+)",
    r"│\s*Dashboard\s*│\s*(http://\S+)",
]


def run_and_extract(cmd: list[str]) -> str | None:
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=20,
        )
    except subprocess.TimeoutExpired:
        return None

    combined = "\n".join(part for part in (proc.stdout, proc.stderr) if part)
    for pattern in PATTERNS:
        match = re.search(pattern, combined)
        if match:
            url = match.group(1)
            if "/#token=" in url:
                url = url.replace("/#token=", "/?token=", 1)
            return url
    if combined:
        sys.stderr.write(combined)
    return None


def main() -> int:
    for cmd in COMMANDS:
        url = run_and_extract(cmd)
        if url:
            sys.stdout.write(url)
            return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
