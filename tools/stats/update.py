"""Read private Logpush files. Only anonymous summaries go into the output directory."""

import argparse
import gzip
import json
import os
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from aggregate import Day, HOST
from report import add_backfill, report

UTC = timezone.utc
LOG_SUFFIXES = (".gz", ".ndjson", ".json", ".log", ".jsonl")


def is_log(path):
    # Logpush writes a compressed plain-text probe when verifying a new job.
    return path.endswith(LOG_SUFFIXES) and path.rsplit("/", 1)[-1] != "test.txt.gz"


def utc_date(timestamp):
    if isinstance(timestamp, str) and not timestamp.isdigit():
        return datetime.fromisoformat(timestamp).astimezone(UTC).date()
    seconds = int(timestamp)
    if seconds >= 10**18:  # UnixNano
        seconds //= 10**9
    return datetime.fromtimestamp(seconds, UTC).date()


def r2_files(since):
    import boto3
    from botocore.config import Config

    account = os.environ["CLOUDFLARE_ACCOUNT_ID"]
    if not re.fullmatch("[a-f0-9]{32}", account):
        raise ValueError("Invalid Cloudflare account ID")
    bucket = os.environ["R2_BUCKET"]
    client = boto3.client(
        "s3", region_name="auto", endpoint_url=f"https://{account}.r2.cloudflarestorage.com",
        aws_access_key_id=os.environ["R2_ACCESS_KEY_ID"],
        aws_secret_access_key=os.environ["R2_SECRET_ACCESS_KEY"],
        config=Config(retries={"mode": "standard", "max_attempts": 5}),
    )

    def download(key):
        with client.get_object(Bucket=bucket, Key=key)["Body"] as stream:
            return stream.read()

    # Automatic and custom R2 jobs have different prefixes. Use upload time
    # only to skip old files, and the logged request time to assign a day.
    pages = client.get_paginator("list_objects_v2").paginate(
        Bucket=bucket, Prefix=os.getenv("R2_PREFIX", "")
    )
    keys = sorted((obj["LastModified"], obj["Key"]) for page in pages
                  for obj in page.get("Contents", []) if is_log(obj["Key"])
                  and obj["LastModified"].date() >= since)
    with ThreadPoolExecutor(max_workers=8) as pool:
        for start in range(0, len(keys), 64):
            yield from pool.map(download, [key for _, key in keys[start:start + 64]])


def local_files(path):
    for log in sorted(path.rglob("*")):
        if log.is_file() and is_log(log.name):
            yield log.read_bytes()


def collect(files, catalog, since, today):
    days = {}
    for data in files:
        if data.startswith(b"\x1f\x8b"):
            data = gzip.decompress(data)
        for line in data.splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            if row["ClientRequestHost"] != HOST or row.get("ClientRequestSource", "eyeball") not in ("eyeball", 1):
                continue
            day = utc_date(row["EdgeStartTimestamp"])
            if since <= day < today:
                if day not in days:
                    days[day] = Day(catalog)
                days[day].add(row)
    return {day.isoformat(): stats.summary() for day, stats in days.items()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, required=True, help="Jekyll's stats/catalog.json")
    parser.add_argument("--output", type=Path, required=True, help="Directory on the stats-data branch")
    parser.add_argument("--logs", type=Path, help="Use local Logpush files instead of R2")
    parser.add_argument("--since", type=date.fromisoformat, help="Backfill from YYYY-MM-DD")
    args = parser.parse_args()
    catalog = json.loads(args.catalog.read_text())
    if "/" not in catalog or not any("published" in entry for entry in catalog.values()):
        raise ValueError("Invalid catalog")
    archive = args.output / "history.jsonl"
    history = {}
    if archive.exists():
        for line in archive.read_text().splitlines():
            key, summary = json.loads(line)
            history[key] = summary
    now = datetime.now(UTC)
    today = now.date()
    # Recompute the previous summary as well to catch delayed batches.
    since = args.since or (date.fromisoformat(max(history)) if history else today - timedelta(days=7))
    files = local_files(args.logs) if args.logs else r2_files(since)
    # A brand new job can show an explicitly partial first day. Do not archive
    # this preview, so the next run counts that day from scratch.
    until = today if history else today + timedelta(days=1)
    updates = collect(files, catalog, since, until)
    partial = updates.pop(today.isoformat(), None)
    preview = not history and not updates and partial is not None
    if not preview and not args.logs and (today - timedelta(days=1)).isoformat() not in updates:
        raise SystemExit("No site requests for yesterday UTC. Check Logpush delivery, fields and R2 settings.")
    if not updates and not preview:
        raise SystemExit("No site requests found for this period. Check the log files and --since.")
    for key, summary in updates.items():
        # A retention rule can expire only part of an older day during backfill.
        if key in history and sum(summary["cache"].values()) < sum(history[key]["cache"].values()):
            raise SystemExit(f"Found fewer requests for {key} than before. Check retention and --since.")
        history[key] = summary
    if preview:
        snapshot = report({today.isoformat(): partial}, catalog)
        snapshot["partial"] = now.strftime("%H:%M")
    else:
        snapshot = report(history, catalog)
    # Keep the frozen Analytics export out of the Logpush archive and its restart date.
    prior = args.output / "cloudflare.json"
    if prior.exists():
        add_backfill(snapshot, json.loads(prior.read_text()), catalog)
    args.output.mkdir(parents=True, exist_ok=True)
    archive.write_text("".join(json.dumps(item, sort_keys=True, separators=(",", ":")) + "\n"
                               for item in sorted(history.items())))
    (args.output / "report.json").write_text(json.dumps(snapshot, separators=(",", ":")) + "\n")
    print(f"Archived {len(history)} UTC days. Latest report date is {snapshot['trends']['dates'][-1]}.")


if __name__ == "__main__":
    main()
