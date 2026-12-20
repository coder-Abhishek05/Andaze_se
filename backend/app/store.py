"""Job store: DynamoDB when configured, otherwise local JSON files (no AWS needed)."""
import json
import threading
from typing import Optional

from . import config
from .models import Job

_lock = threading.Lock()


def _ddb_table():
    import boto3

    return boto3.resource("dynamodb", region_name=config.AWS_REGION).Table(config.DDB_TABLE)


def _use_ddb() -> bool:
    return (not config.MOCK_MODE) and bool(config.DDB_TABLE)


def _job_path(job_id: str):
    safe = "".join(ch for ch in job_id if ch.isalnum() or ch in ("-", "_")) or "job"
    return config.DATA_DIR / f"{safe}.json"


def save_job(job: Job) -> None:
    payload = job.model_dump_json()
    if _use_ddb():
        try:
            _ddb_table().put_item(Item={"job_id": job.job_id, "payload": payload})
            return
        except Exception as e:  # fall through to local so the demo never dies
            print(f"[store] DynamoDB write failed, using local file: {e}")
    with _lock:
        _job_path(job.job_id).write_text(payload, encoding="utf-8")


def get_job(job_id: str) -> Optional[Job]:
    if _use_ddb():
        try:
            item = _ddb_table().get_item(Key={"job_id": job_id}).get("Item")
            if item:
                return Job.model_validate_json(item["payload"])
        except Exception as e:
            print(f"[store] DynamoDB read failed, trying local file: {e}")
    p = _job_path(job_id)
    if p.exists():
        return Job.model_validate(json.loads(p.read_text(encoding="utf-8")))
    return None


def list_jobs(limit: int = 10) -> list[Job]:
    """Return recent saved jobs (local JSON fallback or DynamoDB scan)."""
    jobs: list[Job] = []
    if _use_ddb():
        try:
            res = _ddb_table().scan(Limit=max(1, min(limit, 50)))
            for item in res.get("Items", []):
                payload = item.get("payload")
                if payload:
                    jobs.append(Job.model_validate_json(payload))
            return jobs[:limit]
        except Exception as e:
            print(f"[store] DynamoDB scan failed, reading local files: {e}")
    files = sorted(config.DATA_DIR.glob("*.json"), key=lambda f: f.stat().st_mtime, reverse=True)
    for f in files[:limit]:
        try:
            jobs.append(Job.model_validate(json.loads(f.read_text(encoding="utf-8"))))
        except Exception:
            continue
    return jobs
