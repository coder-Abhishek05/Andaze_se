"""Doctor script: checks every AWS piece Andaaz Se needs and says plainly what's wrong.

Run it from the backend folder:   python scripts/check_aws.py
Every line prints PASS or FAIL, and each FAIL tells you exactly what to fix.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import config  # noqa: E402

OK, BAD, WARN = "  [PASS]", "  [FAIL]", "  [WARN]"
fails: list[str] = []


def head(t):
    print(f"\n=== {t} ===")


print("Andaaz Se — AWS readiness check")
print(f"Region from .env       : {config.AWS_REGION}")
print(f"S3 bucket from .env    : {config.S3_BUCKET or '(empty)'}")
print(f"Bedrock model from .env: {config.BEDROCK_MODEL_ID}")
print(f"DynamoDB table         : {config.DDB_TABLE or '(empty — will use local JSON files)'}")

# ---------------------------------------------------------------- local tools
head("0. Local media tools (ffmpeg)")
from app import frames, local_asr  # noqa: E402

ff_exe = frames.get_ffmpeg_exe()
if ff_exe:
    print(OK, f"ffmpeg ready at {ff_exe}")
else:
    print(BAD, "ffmpeg binary not found (system PATH or imageio-ffmpeg).")
    print("        Fix: pip install imageio-ffmpeg  or  winget install Gyan.FFmpeg")
    fails.append("ffmpeg")

if local_asr.whisper_available():
    print(OK, "faster-whisper available for local multilingual ASR fallback.")

# ---------------------------------------------------------------- credentials
head("1. AWS credentials")
try:
    import boto3

    sess = boto3.Session(region_name=config.AWS_REGION)
    creds = sess.get_credentials()
    if not creds:
        print(BAD, "No AWS credentials found.")
        print("        Fix: run  aws configure  and paste your Access Key + Secret Key.")
        fails.append("credentials")
    else:
        who = sess.client("sts").get_caller_identity()
        print(OK, f"Signed in as {who['Arn']}")
        print(OK, f"Account {who['Account']}")
except Exception as e:
    print(BAD, f"Could not check credentials: {e}")
    print("        Fix: run  aws configure  and try again.")
    fails.append("credentials")

# ------------------------------------------------------------------------- S3
head("2. S3 bucket")
if not config.S3_BUCKET:
    print(BAD, "S3_BUCKET is empty in backend/.env")
    print("        Fix: create a bucket, then put its name in backend/.env as S3_BUCKET=your-bucket-name")
    fails.append("s3")
else:
    try:
        s3 = boto3.client("s3", region_name=config.AWS_REGION)
        s3.head_bucket(Bucket=config.S3_BUCKET)
        print(OK, f"Bucket '{config.S3_BUCKET}' exists and you can reach it.")
        s3.put_object(Bucket=config.S3_BUCKET, Key="andaaz-check.txt", Body=b"ok")
        s3.delete_object(Bucket=config.S3_BUCKET, Key="andaaz-check.txt")
        print(OK, "You can write to and delete from the bucket.")
        try:
            rules = s3.get_bucket_cors(Bucket=config.S3_BUCKET)["CORSRules"]
            methods = {m for r in rules for m in r.get("AllowedMethods", [])}
            if "PUT" in methods:
                print(OK, f"Bucket CORS allows PUT (methods: {', '.join(sorted(methods))}).")
            else:
                print(BAD, f"Bucket CORS does NOT allow PUT (only {', '.join(sorted(methods))}).")
                print("        Fix: see STEP 5 in AWS_SETUP.md — uploads from the website will fail without PUT.")
                fails.append("s3-cors")
        except Exception:
            print(BAD, "Bucket has no CORS rules at all.")
            print("        Fix: see STEP 5 in AWS_SETUP.md — uploads from the website will fail without this.")
            fails.append("s3-cors")
    except Exception as e:
        print(BAD, f"Cannot use the bucket: {e}")
        print("        Fix: check the bucket name is spelled right and is in the same region as above.")
        fails.append("s3")

# ----------------------------------------------------------------- Transcribe
head("3. Amazon Transcribe")
try:
    boto3.client("transcribe", region_name=config.AWS_REGION).list_transcription_jobs(MaxResults=1)
    print(OK, "Transcribe is reachable and your user is allowed to use it.")
except Exception as e:
    print(BAD, f"Transcribe check failed: {e}")
    print("        Fix: add the AmazonTranscribeFullAccess policy to your IAM user (STEP 3 in AWS_SETUP.md).")
    fails.append("transcribe")

# -------------------------------------------------------------------- Bedrock
head("4. Amazon Bedrock model access")
try:
    br = boto3.client("bedrock", region_name=config.AWS_REGION)
    profiles = []
    try:
        for p in br.list_inference_profiles(maxResults=100).get("inferenceProfileSummaries", []):
            pid = p.get("inferenceProfileId", "")
            if "anthropic" in pid:
                profiles.append(pid)
    except Exception:
        pass
    if profiles:
        print(OK, f"Found {len(profiles)} Claude inference profile(s) in {config.AWS_REGION}:")
        for p in sorted(profiles):
            mark = "  <-- your .env uses this" if p == config.BEDROCK_MODEL_ID else ""
            print(f"           {p}{mark}")
        if config.BEDROCK_MODEL_ID not in profiles:
            print(WARN, f"'{config.BEDROCK_MODEL_ID}' is not in that list.")
            print("        Fix: copy one of the IDs above into backend/.env as BEDROCK_MODEL_ID=...")
    else:
        print(WARN, "Could not list inference profiles (your user may lack bedrock:ListInferenceProfiles).")
        print("        That is fine — the real test is the call below.")

    rt = boto3.client("bedrock-runtime", region_name=config.AWS_REGION)
    rt.converse(
        modelId=config.BEDROCK_MODEL_ID,
        messages=[{"role": "user", "content": [{"text": "Reply with the single word: ready"}]}],
        inferenceConfig={"maxTokens": 10},
    )
    print(OK, f"Successfully called '{config.BEDROCK_MODEL_ID}'. Bedrock is working.")
except Exception as e:
    print(BAD, f"Bedrock call failed: {e}")
    print("        Fix: in the Bedrock console (same region), open Model access and enable Claude.")
    print("        Then make sure BEDROCK_MODEL_ID in backend/.env matches an ID listed above.")
    print("        See STEP 6 in AWS_SETUP.md.")
    fails.append("bedrock")

# ------------------------------------------------------------------- DynamoDB
head("5. DynamoDB (optional)")
if not config.DDB_TABLE:
    print(WARN, "No table set. That's fine — jobs are saved to local JSON files instead.")
else:
    try:
        t = boto3.resource("dynamodb", region_name=config.AWS_REGION).Table(config.DDB_TABLE)
        key = t.key_schema[0]["AttributeName"]
        if key == "job_id":
            print(OK, f"Table '{config.DDB_TABLE}' exists with partition key 'job_id'.")
        else:
            print(BAD, f"Table partition key is '{key}', it must be 'job_id'.")
            print("        Fix: delete the table and recreate it with partition key job_id (String).")
            fails.append("dynamodb")
    except Exception as e:
        print(BAD, f"Cannot reach the table: {e}")
        print("        Fix: create it (STEP 7 in AWS_SETUP.md) or clear DDB_TABLE in backend/.env.")
        fails.append("dynamodb")

# ----------------------------------------------------------------------- Polly
head("6. Amazon Polly (optional, for Cook Mode voice)")
try:
    boto3.client("polly", region_name=config.AWS_REGION).describe_voices(LanguageCode="hi-IN")
    print(OK, "Polly is reachable. Cook Mode will use the Indian neural voice.")
except Exception as e:
    print(WARN, f"Polly unavailable ({type(e).__name__}). Cook Mode will use the browser voice instead.")

# --------------------------------------------------------------------- verdict
head("RESULT")
if not fails:
    print("  Everything needed is working. Start the backend with:")
    print("      uvicorn app.main:app --reload --port 8000")
    print("  Then open http://localhost:8000/api/health — it should say \"mode\": \"live\".")
    sys.exit(0)
print(f"  {len(fails)} thing(s) still need fixing: {', '.join(fails)}")
print("  Scroll up, find each [FAIL], and do what the 'Fix:' line says.")
print("  The app still runs without AWS — set MOCK_MODE=true in backend/.env for the demo.")
sys.exit(1)
