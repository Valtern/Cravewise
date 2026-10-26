"""Read-only Camber preflight. It cannot submit jobs or authorize a cutover."""

import json
import os
import shutil
import subprocess
from datetime import UTC, datetime

BLOCKERS = [
    "Hosted submission, cancellation and provider-enforced runtime limits are unverified.",
    "Remaining Student allowance, renewal and paid-overage protection are unverified.",
    "L4 inference compatibility and automatic shutdown have not been tested.",
    "Camber-specific participant consent and a versioned continuation are not active.",
]


def cli_command():
    executable = shutil.which("camber")
    if executable:
        return [executable]
    if os.name == "nt" and (wsl := shutil.which("wsl.exe")):
        # Fixed script and positional argv, never commands supplied by a browser.
        return [
            wsl,
            "-d",
            "Ubuntu",
            "--exec",
            "bash",
            "-lc",
            'exec "$HOME/.camber/bin/camber" "$@"',
            "camber-preflight",
        ]
    return None


def inspect_account():
    report = {
        "provider": "CamberCloud",
        "checked_at": datetime.now(UTC).isoformat(),
        "cutover": "blocked",
        "job_submission_enabled": False,
        "authentication": "unknown",
        "provider_job_total": None,
        "remaining_gpu_hours": None,
        "overage_protection": "unverified",
        "blockers": list(BLOCKERS),
    }
    prefix = cli_command()
    if prefix is None:
        report["diagnostic"] = "Camber CLI is not installed. No cloud operation was attempted."
        return report

    def read(*args):
        result = subprocess.run(
            [*prefix, *args],
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=10,
            check=False,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
        )
        if result.returncode:
            raise ValueError("Read-only CLI operation failed")
        return json.loads(result.stdout)

    try:
        profile = read("me", "--output", "json")
        if not isinstance(profile, dict) or not profile.get("user_id"):
            raise ValueError("Invalid account response")
        report["authentication"] = "authenticated"
        jobs = read("job", "list", "--output", "json", "--size", "1")
        if not isinstance(jobs, dict) or type(jobs.get("total")) is not int or jobs["total"] < 0:
            raise ValueError("Invalid job response")
        report["provider_job_total"] = jobs["total"]
        report["diagnostic"] = (
            "Connection checked using account/job metadata only. "
            "Job total is not running GPU time or a remaining-allowance measurement."
        )
    except (OSError, subprocess.SubprocessError, ValueError, TypeError):
        # Neither stdout, stderr, account identity nor provider job commands are
        # forwarded: any of them could contain credentials or private data.
        report["diagnostic"] = (
            "Camber account or job metadata could not be verified. "
            "Complete official CLI sign-in or check the provider connection."
        )
    return report


if __name__ == "__main__":
    print(json.dumps(inspect_account(), indent=2))
