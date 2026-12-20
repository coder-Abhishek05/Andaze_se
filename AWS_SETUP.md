# AWS Setup — follow this exactly, top to bottom

Hi! This guide turns Andaaz Se from "demo mode" into "real AWS mode."

**You do not need to understand AWS to do this.** Just do each step in order. After every
step there is a **Check:** line — do that check before moving on. If the check fails, the
fix is written right there.

**Time needed:** about 30–40 minutes the first time.

**Important:** the app already works WITHOUT any of this (demo mode). So if you get stuck
at any step, stop, and tell Chetana which STEP number failed and what the error said.
Nothing is broken — the demo still runs.

---

## What we are actually building (read this once, 1 minute)

Right now the app is like a toy kitchen — it shows a pretend recipe that we wrote by hand.

We want a real kitchen. For that we need 5 things from Amazon:

| # | Amazon service | What it does for us | Think of it as |
|---|----------------|---------------------|----------------|
| 1 | **S3** | Stores the uploaded video file | A locker to keep the video in |
| 2 | **Transcribe** | Listens to the video, writes down every Hindi word + the exact second it was said | A person with headphones typing out what Dadi says |
| 3 | **Bedrock** | Runs the Claude AI model that reads the words + looks at the pictures | The brain |
| 4 | **DynamoDB** | Remembers which videos we already processed | A notebook |
| 5 | **Polly** | Reads the recipe out loud | A voice |

Our code already knows how to talk to all 5. **We just have to create them and give our
code the password.** That's all this guide is.

---

## STEP 1 — Get an AWS account

1. Open <https://aws.amazon.com> in your browser.
2. Click the orange **Create an AWS Account** button (top right).
3. Fill in your email, pick a password, pick an account name. Click Continue.
4. It will ask for a **credit/debit card**. You must enter one. **You will not be charged**
   for what we are doing — our usage sits inside the free tier, and we delete everything
   afterwards (STEP 11). AWS just needs a card on file.
5. It will ask for a phone number and send you an OTP. Enter it.
6. When it asks which **Support Plan**, choose **Basic support — Free**. Do not pick a paid one.
7. Wait. AWS takes 2–10 minutes to activate the account. You'll get an email.

> **Already have an AWS account?** Skip this whole step. Go to STEP 2.

**Check:** You can sign in at <https://console.aws.amazon.com> and you see a page that says
"Console Home". ✅

---

## STEP 2 — Set your region to Mumbai

This matters. AWS has data centres all over the world. We want the Indian one, because our
users and our video are in India, and because the Claude model we need is available there.

1. Sign in to <https://console.aws.amazon.com>.
2. Look at the **top-right corner** of the page. You'll see a place name — maybe
   "N. Virginia" or "Ohio". Click it.
3. A long list of regions drops down. Find and click **Asia Pacific (Mumbai) ap-south-1**.
4. The page reloads.

**Check:** The top-right corner now says **Mumbai**. ✅

> ⚠️ **From now on, every single time you open the AWS console, look at the top-right and
> make sure it says Mumbai.** If it says something else, your stuff will look like it has
> "disappeared". It hasn't — you're just looking in the wrong city.

---

## STEP 3 — Create a user and get your two secret keys

Your main login (the email + password) is like the master key to your house. We don't give
that to a program. Instead we make a limited key just for our app.

1. In the search bar at the very top of the AWS console, type **IAM** and click the result
   called **IAM**.
2. On the left sidebar, click **Users**.
3. Click the **Create user** button.
4. **User name:** type `andaaz-se-app` — then click **Next**.
5. On the permissions page, select the box **Attach policies directly**.
6. Now a long searchable list of policies appears. You need to tick **five** boxes. For each
   name below: type it in the search box, tick the checkbox next to it, then clear the
   search box and search the next one.
   - `AmazonS3FullAccess`
   - `AmazonTranscribeFullAccess`
   - `AmazonBedrockFullAccess`
   - `AmazonDynamoDBFullAccess`
   - `AmazonPollyFullAccess`

   > Tick the box with EXACTLY that name. There are similar-looking ones like
   > `AmazonS3ReadOnlyAccess` — that is the wrong one, it only allows reading.

7. Click **Next**, then click **Create user**.
8. You're back at the user list. **Click on `andaaz-se-app`** to open it.
9. Click the **Security credentials** tab.
10. Scroll down to the **Access keys** section. Click **Create access key**.
11. It asks "use case". Choose **Command Line Interface (CLI)**.
12. It shows a scary yellow warning. Tick the confirmation box at the bottom. Click **Next**.
13. Skip the description box. Click **Create access key**.
14. 🔴 **THIS IS THE ONLY TIME AWS WILL EVER SHOW YOU THE SECRET KEY.** You now see two values:
    - **Access key** — looks like `AKIA................`
    - **Secret access key** — hidden behind a "Show" link. Click **Show**.

    Click the **Download .csv file** button. Save it somewhere you will not lose it.
    If you prefer, also paste both into a notepad file for now.

**Check:** You have two strings saved. One starts with `AKIA`. The other is a long random
mix of letters, numbers and symbols. ✅

> 🔒 **Never** paste these two keys into WhatsApp, a screenshot, a GitHub commit, or a
> Discord chat. Anyone who has them can spend your money. If you ever leak them, go back to
> this exact page, click the key, and hit **Deactivate** then **Delete**, then make a new one.

---

## STEP 4 — Install the AWS CLI and log in from your computer

The CLI is a small program that lets your computer talk to AWS.

**Install it:**

- **Windows:** download and run <https://awscli.amazonaws.com/AWSCLIV2.msi>. Click
  Next → Next → Install. **Then close your terminal and open a new one** (important — it
  won't work in an old terminal window).
- **Mac:** open Terminal and run:
  ```bash
  curl "https://awscli.amazonaws.com/AWSCLIV2.pkg" -o "AWSCLIV2.pkg"
  sudo installer -pkg AWSCLIV2.pkg -target /
  ```
  (It will ask for your Mac password. Type it — the characters won't appear on screen, that's
  normal. Press Enter.)

**Check that it installed:** in a NEW terminal window, run:
```bash
aws --version
```
You should see something like `aws-cli/2.x.x`. If you see "command not found", the install
didn't finish or you're in an old terminal — close the terminal, open a new one, try again.

**Now log in.** Run:
```bash
aws configure
```

It asks you four questions, one at a time. Answer them exactly like this:

| It asks | You type |
|---|---|
| `AWS Access Key ID` | paste your `AKIA...` key from STEP 3 |
| `AWS Secret Access Key` | paste your long secret key from STEP 3 |
| `Default region name` | `ap-south-1` |
| `Default output format` | `json` |

> When you paste the secret key, **nothing will appear on screen.** That is normal and
> intentional. Just paste and press Enter.

**Check:** run this:
```bash
aws sts get-caller-identity
```
You should see a small block of text containing `"Arn"` and `.../andaaz-se-app`.
If you instead see `Unable to locate credentials`, run `aws configure` again — a key was
probably pasted with a missing character. ✅

---

## STEP 5 — Create the S3 bucket (the video locker)

1. In the AWS console search bar, type **S3**, click **S3**.
2. Click **Create bucket**.
3. **Bucket name:** this must be unique across the entire planet, so add random numbers.
   Use: `andaaz-se-videos-` followed by a random number, e.g. `andaaz-se-videos-739142`.
   **Write this name down — you need it in STEP 8.**
4. **Region:** make sure it says **Asia Pacific (Mumbai) ap-south-1**.
5. Leave every other setting exactly as it is. In particular **leave "Block all public
   access" TICKED** — our app uses temporary signed links, so the bucket stays private.
6. Scroll to the bottom. Click **Create bucket**.

**Now allow the website to upload into it.** Browsers refuse to upload to a bucket unless
the bucket explicitly says "I accept uploads from that website." That permission is called CORS.

7. In the bucket list, **click your new bucket's name**.
8. Click the **Permissions** tab.
9. Scroll all the way down to **Cross-origin resource sharing (CORS)**. Click **Edit**.
10. Delete anything in the box and paste this in **exactly**:

```json
[
  {
    "AllowedHeaders": ["*"],
    "AllowedMethods": ["PUT", "GET", "HEAD"],
    "AllowedOrigins": ["http://localhost:3000"],
    "ExposeHeaders": ["ETag"],
    "MaxAgeSeconds": 3000
  }
]
```

11. Click **Save changes**.

> 📌 **Later**, when you deploy the website to Amplify, come back here and add your live
> website address to `AllowedOrigins`, like this:
> `"AllowedOrigins": ["http://localhost:3000", "https://main.d1abc2def3.amplifyapp.com"]`
> Without this, uploads work on your laptop but silently fail on the live site.

**Check:** Your bucket appears in the S3 list, and the CORS box shows your JSON. ✅

---

## STEP 6 — Turn on the Claude AI model in Bedrock

Bedrock is the AI service. By default **every model is switched OFF**. We have to switch
Claude on. This is the step people most often forget, and it causes the error
`AccessDeniedException` later.

1. In the AWS console search bar, type **Bedrock**, click **Amazon Bedrock**.
2. 🔴 **Check the top-right corner says Mumbai.** If not, change it (STEP 2) and come back.
3. On the left sidebar, scroll down and click **Model access**.
   (It may be under a heading like "Bedrock configurations".)
4. Click the **Enable specific models** button (or **Modify model access**).
5. Find **Anthropic** in the list. Tick **Claude Sonnet 5**.
6. Click **Next**, then **Submit**.
7. Wait. It takes anywhere from 10 seconds to a couple of minutes. Refresh the page until
   Claude Sonnet 5 shows a green **Access granted**.

> If AWS asks you for "use case details" (a short form about your company and how you'll use
> the model), fill it in honestly — say it's a student hackathon project that converts
> cooking videos into recipes. Approval is usually instant.

**About the weird model name:** our app uses `in.anthropic.claude-sonnet-5`. The `in.` at
the front means **India**. It tells AWS "run this AI inside India only" — requests stay
between Mumbai and Hyderabad. That's a genuinely good thing to mention to the judges: our
users' family cooking videos never leave the country.

**Check:** On the Model access page, **Claude Sonnet 5** says **Access granted**. ✅

---

## STEP 7 — Create the DynamoDB table (the notebook)

This one is optional — the app falls back to saving files on disk — but it's 6 clicks, so
just do it.

1. Search bar → type **DynamoDB** → click **DynamoDB**.
2. Left sidebar → **Tables** → **Create table**.
3. **Table name:** type exactly `andaaz-se-jobs`
4. **Partition key:** type exactly `job_id` and leave the type dropdown on **String**.

   > ⚠️ It must be `job_id` — lowercase, with the underscore. Not `jobId`, not `JobID`.
   > If you get this wrong the app cannot save anything.

5. Leave everything else default. Scroll down, click **Create table**.
6. Wait ~30 seconds until Status says **Active**.

**Check:** The table `andaaz-se-jobs` shows status **Active**. ✅

---

## STEP 8 — Tell our code about all of it

Now we write everything down in a settings file so the app knows where to look.

1. Open the project folder in your code editor (VS Code).
2. Go into the `backend` folder. You'll see a file called **`.env.example`**.
3. **Make a copy of it and name the copy `.env`** (just `.env` — the dot at the start is
   part of the name, and there is no `.example` on the end).

   In a terminal, from inside the `backend` folder, that's:
   ```bash
   cp .env.example .env
   ```
   (On Windows PowerShell: `copy .env.example .env`)

4. Open `.env` and edit it so it looks like this — **put YOUR bucket name from STEP 5**:

```env
MOCK_MODE=false
AWS_REGION=ap-south-1
S3_BUCKET=andaaz-se-videos-739142
DDB_TABLE=andaaz-se-jobs
CLOUDFRONT_DOMAIN=
BEDROCK_MODEL_ID=in.anthropic.claude-sonnet-5
PUBLIC_API_URL=http://localhost:8000
CORS_ORIGINS=http://localhost:3000
```

Notes on that file:
- `MOCK_MODE=false` — this is the switch that turns demo mode OFF.
- `S3_BUCKET` — replace with your real bucket name. No quotes, no `s3://`, just the name.
- `CLOUDFRONT_DOMAIN=` — leave it empty. It's a speed optimisation we don't need yet.
- **Your access keys do NOT go in this file.** `aws configure` in STEP 4 already saved them
  on your computer. Never paste keys here — this file can end up on GitHub.

**Check:** A file called `.env` exists inside `backend/`, and the bucket name in it matches
the one you created. ✅

---

## STEP 9 — Run the checker (this is the magic step)

We wrote a script that tests every single thing above and tells you in plain English what's
broken. **Always run this before giving up on anything.**

From inside the `backend` folder:

```bash
python scripts/check_aws.py
```

You'll get a report like this:

```
=== 1. AWS credentials ===
  [PASS] Signed in as arn:aws:iam::1234:user/andaaz-se-app
=== 2. S3 bucket ===
  [PASS] Bucket 'andaaz-se-videos-739142' exists and you can reach it.
  [PASS] Bucket CORS allows PUT (methods: GET, HEAD, PUT).
...
=== RESULT ===
  Everything needed is working.
```

**If you see any `[FAIL]`:** read the `Fix:` line directly underneath it. It names the STEP
number in this guide that you need to redo. Fix it, run the script again. Repeat until there
are no `[FAIL]` lines.

**Check:** The script ends with "Everything needed is working." ✅

---

## STEP 10 — Start the app for real

**Terminal 1** (the backend / the brain) — from inside `backend`:
```bash
uvicorn app.main:app --reload --port 8000
```

**Terminal 2** (the website) — from inside `frontend`:
```bash
npm run dev
```

(First time only, in the frontend folder, also run `cp .env.local.example .env.local` and
`npm install`.)

Now open <http://localhost:8000/api/health> in your browser. You should see:

```json
{"ok":true,"mode":"live", ...}
```

🔴 **The word `"live"` is what you're looking for.** If it says `"demo"`, the app did not
find your AWS setup — go back and run the checker in STEP 9.

Then open <http://localhost:3000>, drag in a short cooking video, and watch it work.

**One last check, the one that proves everything:** when the recipe page loads, open the
**AWS Pipeline Trace** panel near the top. The badge must say **LIVE AWS** in green, not
"DEMO FALLBACK" in yellow. That panel shows the real Transcribe job name, the real frame
timestamps and the real model ID — that is your proof for the judges.

**Start with a SHORT video (under 2 minutes) for your first test.** Transcribe charges by
the minute and a 15-minute video takes several minutes to process. Once a short one works,
try a long one.

---

## STEP 11 — 🧹 Delete everything when the hackathon is over

Do this so you are never charged. It takes 3 minutes.

1. **S3:** go to the bucket → **Empty** it (type the confirmation text) → then **Delete** it.
2. **DynamoDB:** Tables → tick `andaaz-se-jobs` → **Delete**.
3. **IAM:** Users → `andaaz-se-app` → **Delete**.
4. **Billing:** search for **Billing** in the console and glance at the current month's
   charges. It should be ₹0 or a few rupees.

Also, set a safety net right now (do this today, not later): search **Billing** → **Budgets**
→ **Create budget** → choose **Zero spend budget** → put your email. AWS will email you the
moment you're about to be charged anything at all.

---

## Troubleshooting — find your error here

| What you see | What it actually means | Fix |
|---|---|---|
| `Unable to locate credentials` | Your computer isn't logged in to AWS | Redo STEP 4 (`aws configure`) |
| `AccessDeniedException` mentioning **bedrock** | Claude model isn't switched on | Redo STEP 6 |
| `ValidationException` mentioning **model** or **inference profile** | Wrong model name in `.env` | Run STEP 9's checker — it prints the exact valid IDs for your account. Copy one into `BEDROCK_MODEL_ID` |
| `NoSuchBucket` / `404` on the bucket | Bucket name typo, or you're in the wrong region | Check spelling in `.env`; check console says Mumbai |
| Upload bar reaches 100% then fails | Bucket CORS is missing or wrong | Redo the CORS part of STEP 5 |
| Upload fails on the deployed site but works on localhost | Your live URL isn't in `AllowedOrigins` | Add your Amplify URL to the CORS JSON (note in STEP 5) |
| `/api/health` says `"demo"` | App can't see AWS, so it fell back | Run STEP 9's checker |
| "No vague cues detected" | Transcribe heard no Hindi/Hinglish cue words | Try a video where she actually says things like "thoda sa", "jab tak". Check the language dropdown on the upload page matches the video |
| Processing never finishes | Long video, or Transcribe job stuck | Wait — a 10-min video takes ~3–5 min. Check Terminal 1 for a red error |
| `ExpiredToken` | Signed URL timed out (they last 15 min) | Just upload again |

**If you're still stuck:** copy the **whole red error block** from Terminal 1 and send it to
Chetana along with the STEP number. Don't send a screenshot of just the last line — the
useful part is usually 10 lines above it.

---

## Money: what this actually costs

For hackathon-scale usage (a few dozen short videos), expect **well under ₹100 total**, and
very likely ₹0 if your account is new enough for the free tier.

| Service | Roughly |
|---|---|
| Transcribe | ~₹2 per minute of video |
| Bedrock (Claude) | ~₹1–3 per video |
| S3 | a few paise |
| DynamoDB | free at this scale |
| Polly | free for the first 5 million characters |

The thing that actually burns money is **forgetting to delete the S3 bucket** and leaving
large videos in it for months. STEP 11 handles that.
