"""Thin boto3 helpers: S3 presigning, Transcribe, public URLs."""
import json
import time
import uuid

import boto3
from botocore.config import Config

from . import config

_cfg = Config(region_name=config.AWS_REGION, signature_version="s3v4", s3={"addressing_style": "virtual"})


def s3():
    return boto3.client("s3", region_name=config.AWS_REGION, config=_cfg)


def transcribe():
    return boto3.client("transcribe", region_name=config.AWS_REGION)


def presign_put(key: str, content_type: str, expires: int = 900) -> str:
    return s3().generate_presigned_url(
        "put_object",
        Params={"Bucket": config.S3_BUCKET, "Key": key, "ContentType": content_type},
        ExpiresIn=expires,
    )


def public_url(key: str, expires: int = 43200) -> str:
    """CloudFront URL if configured, otherwise a presigned S3 GET."""
    if config.CLOUDFRONT_DOMAIN:
        return f"https://{config.CLOUDFRONT_DOMAIN}/{key}"
    return s3().generate_presigned_url(
        "get_object", Params={"Bucket": config.S3_BUCKET, "Key": key}, ExpiresIn=expires
    )


def run_transcribe(job_id: str, s3_key: str, language: str = "hi-IN", poll: float = 4.0, timeout: int = 900):
    """Run an Amazon Transcribe job.

    Returns (words, job_name) where words is [{"word", "start", "end"}].
    Hinglish is handled by letting Transcribe identify hi-IN / en-IN code-switching
    when language == 'auto'.
    """
    name = f"andaaz-{job_id}-{uuid.uuid4().hex[:6]}"
    out_key = f"transcripts/{job_id}.json"
    kwargs = dict(
        TranscriptionJobName=name,
        Media={"MediaFileUri": f"s3://{config.S3_BUCKET}/{s3_key}"},
        OutputBucketName=config.S3_BUCKET,
        OutputKey=out_key,
    )
    if language == "auto":
        kwargs.update(IdentifyLanguage=True)
    else:
        kwargs.update(LanguageCode=language)
    tc = transcribe()
    tc.start_transcription_job(**kwargs)

    t0 = time.time()
    while True:
        job = tc.get_transcription_job(TranscriptionJobName=name)["TranscriptionJob"]
        st = job["TranscriptionJobStatus"]
        if st == "COMPLETED":
            break
        if st == "FAILED":
            raise RuntimeError(f"Transcribe failed: {job.get('FailureReason')}")
        if time.time() - t0 > timeout:
            raise TimeoutError("Transcribe timed out")
        time.sleep(poll)

    body = s3().get_object(Bucket=config.S3_BUCKET, Key=out_key)["Body"].read()
    data = json.loads(body)
    words = []
    for it in data["results"]["items"]:
        content = it["alternatives"][0]["content"]
        if it["type"] == "pronunciation":
            words.append({"word": content, "start": float(it["start_time"]), "end": float(it["end_time"])})
        elif words:  # punctuation attaches to previous word so sentence splitting works
            words[-1]["word"] += content
    return words, name
