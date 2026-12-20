import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[1] / ".env")

BASE_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(exist_ok=True)

AWS_REGION = os.getenv("AWS_REGION", "ap-south-1")
S3_BUCKET = os.getenv("S3_BUCKET", "")
DDB_TABLE = os.getenv("DDB_TABLE", "")
CLOUDFRONT_DOMAIN = os.getenv("CLOUDFRONT_DOMAIN", "").strip().rstrip("/")
# India geographic cross-Region inference profile: routes only between ap-south-1
# (Mumbai) and ap-south-2 (Hyderabad), so video frames stay in India.
BEDROCK_MODEL_ID = os.getenv("BEDROCK_MODEL_ID", "in.anthropic.claude-sonnet-5")
# Local-dev fallback: where mock-mode uploads land and get served from.
PUBLIC_API_URL = os.getenv("PUBLIC_API_URL", "http://localhost:8000").rstrip("/")
CORS_ORIGINS = [o.strip() for o in os.getenv("CORS_ORIGINS", "http://localhost:3000").split(",") if o.strip()]


def _has_aws() -> bool:
    if os.getenv("MOCK_MODE", "").lower() in ("1", "true", "yes"):
        return False
    if not S3_BUCKET:
        return False
    try:
        import boto3

        return boto3.Session(region_name=AWS_REGION).get_credentials() is not None
    except Exception:
        return False


MOCK_MODE = not _has_aws()
