# Future Pathways · Career Development System

A Kerala student guide for choosing a course and college after Class 12.

[**Open Future Pathways →**](https://future-pathways-kerala.netlify.app/) · [Course finder](https://future-pathways-kerala.netlify.app/recommend/) · [Colleges](https://future-pathways-kerala.netlify.app/explore/) · [CI checks](https://github.com/Deenasadhak/-Career-Development-System/actions/workflows/django.yml)

**Demo use only.** Use fictional details and a unique test password. Do not enter personal records. The free service sleeps after inactivity, so the first visit may take a minute. Email delivery, password recovery by email, and browser push are unavailable in the demo. Assessment scoring, interactive roadmaps, in-app reminders and the catalogue guide work without them.

## Try the student journey

1. Explore the guide and search the public catalogue by course or district.
2. Create an account and add your stream. Marks are optional.
3. Start **Career interests**, save a draft, or take the short quiz. The eight sections contain 120 questions in total.
4. Review your career matches, compare study routes and check programme sources. Percentages describe alignment with your answers and do not predict admission.
5. Compare up to three colleges, save individual programmes, and track roadmap tasks and application deadlines.

The application uses Django, WhiteNoise, Waitress and either SQLite or PostgreSQL. The local edition supports Qwen and Gemma via Ollama. The hosted demo calculates scores in Django. Open chat questions, Explain with AI and Generate AI explanation use GPT-5.4 nano via Netlify AI Gateway. Up to two recent exchanges and relevant career signals may be sent to OpenAI. Avoid private data. AI interprets the rankings and does not determine scores.

Netlify Free has a hard monthly credit limit shared by inference and hosting. No separate API subscription is needed. The app uses daily cache counters for 20 chat calls and 10 reports across the site. Concurrent requests and cache eviction can affect counters. Answers are cached per user for 10 minutes and reports for 24 hours. On failure, the portal still offers catalogue guidance and score summaries while hosting remains available.

## Hosted preview configuration

Use the [public Netlify address](https://future-pathways-kerala.netlify.app/) on phones and laptops. If your network cannot resolve it, try the [direct Neon address](https://br-weathered-hill-bikvdr5h-futurepathways.compute.c-5.ap-southeast-1.aws.neon.tech/). Both use the same application and database. Sign in again when switching addresses because cookies are scoped to each host. Neither address requires a local server.

The [live demo](https://future-pathways-kerala.netlify.app/) runs on **Neon Free** in Singapore. [Neon Functions](https://neon.com/docs/compute/functions/python) serves Django via ASGI, and PostgreSQL stores accounts, assessments, roadmaps and shortlists across restarts. [Free plan quotas](https://neon.com/pricing) apply to compute, storage, traffic and requests. The service may pause when limits are reached. The first request after inactivity also loads verified Python packages.

### Reproduce the demo

1. Use a dedicated Neon Free project with a database and Python Functions support. Create a Python 3.14 function and obtain its HTTPS origin. Set PATHWAYS_ORIGIN to that origin and PATHWAYS_SECRET to a private random value of at least 50 characters. Neon supplies DATABASE_URL and DATABASE_URL_UNPOOLED. Never put secrets in the repository.
2. Run `python build_neon.py`. This produces two deployment ZIPs. Both use the platform's libpq and load pure Python wheels from PyPI on cold starts, verifying their digests against `neon-wheels.json`. Keep the manifest in sync with runtime dependencies.
3. For initial setup or a schema update, back up any existing database and deploy `bootstrap_neon.zip` through the Neon Functions deployment API. Visit /health/ and check migrations and programme import in logs. Initialization uses an advisory lock and seeds only an empty installation.
4. Deploy `neon_runtime.zip` to the same function with the same secrets. Check /live/ for the app, /health/ for database connectivity, and test the student journey. GitHub pushes do not redeploy this function automatically.

5. To use a Netlify address, set `PATHWAYS_PROXY_ORIGIN` on Neon to the exact HTTPS origin without a trailing slash. Update the upstream URL in `netlify/netlify.toml` to your Neon function and deploy from the `netlify/` directory with public production access. Check login and form submission through both addresses. Update the test URLs in `.github/workflows/mobile.yml` for your deployment.

6. For hosted AI, generate a random 32-byte token encoded as hex and set PATHWAYS_AI_TOKEN as a write-only Neon function secret. Set the fingerprint comparison in netlify/functions/guide.mjs to the SHA-256 hex digest of that token text. Never commit the token. Update the fixed relay URL in CarrierApp/cloud.py for your site. Run npm ci in netlify/ before deploying. Use only the gateway credentials injected by Netlify Free. Test a question and a signed-in report after deployment.

The Docker entry point is an alternative for a Render-compatible HTTPS proxy. The live demo uses Netlify as a reverse proxy to Neon.

See [release checks](READINESS.md) for production prerequisites. Configure and test model capacity, email, push, supervised reminders, backup restoration and privacy procedures before accepting real student data.

## Run locally with PowerShell

Use Python 3.12 in this directory. Start with an empty database. The fixture identifiers are fixed and must not be loaded over existing records.

    py -3.12 -m venv .venv
    .\.venv\Scripts\python.exe -m pip install -r requirements.txt
    ollama pull qwen2.5:1.5b
    ollama pull gemma4:12b
    .\run_local.ps1 -Check
    .\run_local.ps1

Open http://127.0.0.1:8981/ and register a student. In another terminal run `.\run_local.ps1 -Reminders` to run the local scheduler. This preview binds only to loopback. It keeps its database and generated keys in ignored local-state, writes email to a private local outbox and disables external push. Do not publish this directory. The launcher seeds only an empty installation. For an existing database back up first, migrate, create the cache table and run import_programmes. Do not reload fixtures over existing students.

## Release checklist

- Rotate any exposed credentials from the original repository. Audit the original SQLite file and history for personal information before sharing further. No previous accounts are imported.
- This is a clean application snapshot. It excludes legacy management scripts, virtual environments, unused static bundles and the synthetic classifier. Missing legacy guidance pages now redirect to the active profile, recommendations, college search and career pages. The local career guide uses Ollama. General course search and career matches work offline.
- Starter data comes from Dataset/Kerala_College_Dataset.xlsx and seed_new_questions.py. Verify fees, cutoffs, salaries and course availability against current institutional sources. The quick profile counts preferences across four themes. It is not a validated aptitude or admission test.
- Set DEBUG=false, a persistent random SECRET_KEY, ALLOWED_HOSTS with comma-separated hostnames and DATABASE_PATH on protected persistent storage. The default SQLite deployment is for low traffic. Validate backups and restore before launch.
- Run migrations, collectstatic --noinput and check --deploy. Run waitress-serve --listen=127.0.0.1:8000 Carrier_Counsil.wsgi:application behind a TLS proxy. Set TRUST_PROXY=true only if that proxy strips incoming X-Forwarded-Proto and sets its own value. Block direct public access to the app port.
- Default HSTS is one hour for this host. Django reports W005 and W021 until domain-wide options are enabled. Use HSTS_SUBDOMAINS=true only when every subdomain supports HTTPS. HSTS_PRELOAD=true additionally opts into a one-year header with the preload directive. Review long-term domain policy first. CI checks this strict profile.
- Before public enrollment, review the launch checks in READINESS.md and run manage.py readiness. Review the guidance methodology and test on staging. Check the latest GitHub Actions result before release.

## Assessment and guidance

For an existing installation back up the database and run python manage.py migrate. Do not reload starter fixtures over live data. The 120 section questions live in CarrierApp/assessment_bank.json and were adapted from the repository’s original seed_questions command. The separate quick quiz uses the 20 database questions and their original option order. Keep that mapping and section order stable for saved answers.

Open Assessment centre from Dashboard. Each completed section updates the report. Save and resume later stores a draft without replacing a completed section. Five skill areas score keyed questions. Self-report sections use agreement ratings for interests, work preferences and values. Work style includes reverse-keyed statements. The report ranks the starter catalogue using course-specific interest, skill, work-style and value weights with small adjustments for keywords, stream and marks. See CarrierApp/guidance.py for course IDs and weights. Update those mappings when expanding the catalogue. Do not use this exploratory score as an admission criterion.

## Local AI

Run Ollama on the same machine as Django. Model files are not bundled. CHAT_MODEL defaults to qwen2.5:1.5b for chat and REPORT_MODEL defaults to gemma4:12b for the career report. The local endpoint is http://127.0.0.1:11434/api/chat. Model responses are advisory and may be incorrect.

The Quick guide combines direct answers, term-weighted similarity to common questions, programme queries and the signed-in student's own progress. Explain with AI asks the chat model to elaborate. Unmatched questions go directly to the model. The web request waits at most 2.5 seconds for inference before returning a pending state. The page checks for progress every three seconds. Local inference is limited to one concurrent job per application process. If the slot is full, the student gets available guidance without joining a queue. Use one Waitress process with multiple threads for this single-host configuration.

The prompt can include stream, career signals, relevant programme examples and milestone progress. The two most recent exchanges are used for follow-up questions. Refreshing clears the visible chat. Generated responses are cached per signed-in user or guest session and prompt for 10 minutes, or one hour for reports. Use database cache only with protected storage. Expired records become unreadable through the cache but can remain on disk until culled. Keep preview outboxes and backups private.

## Additional pages

Saved paths compares study routes and stores private notes. College search supports up to three simultaneous comparisons. Kerala admissions uses historical references. Reminders include optional email and browser push. Forum messages are shared with authenticated users, and staff with the appropriate permissions can verify or remove posts in admin. Reported posts are hidden until staff review. Plan staffing for moderation and verify inference capacity before hosting publicly.

## Interactive career roadmaps

Apply migration 0010 with python manage.py migrate before running this build. From Career report, choose a start date and select Start roadmap. My roadmaps keeps each personalised plan and its progress even if a subsequent assessment changes the recommendations. Every stage contains two tasks. Select a task again to undo completion.

Dates use India time and count the start as day one. Milestones fall on days 14, 30, 60 and 90. Dashboard and My reminders show incomplete milestones from seven days ahead until completion. An optional .ics file exports remaining current and future milestones with a seven-day alarm. It is a snapshot. Your calendar app controls imported alarm behaviour. There is no automatic email or push delivery.

## Roadmap notifications

Install requirements and run `python manage.py migrate`. Students opt in under My reminders → Email & push preferences. One summary per channel or browser per day includes unfinished milestones at the chosen lead time, on the deadline and starting one day overdue at the selected interval. Times use Asia/Kolkata. Push alerts keep task details off the lock screen. Email uses the sign-in account address. SMTP recipients without a verified address receive only a generic sign-in reminder.

Run `python manage.py send_reminders --watch` as a separate supervised process, or schedule `python manage.py send_reminders` every five minutes. The first run after the chosen hour sends that day's summary. Missed days aren't replayed. Failed deliveries retry after 30 minutes, up to four attempts that day. Delivery records expire after 30 days.

Set these environment variables for production and restart both processes.

- SITE_URL is the public HTTPS origin without a trailing slash.
- EMAIL_HOST, EMAIL_PORT (587), EMAIL_HOST_USER, EMAIL_HOST_PASSWORD, DEFAULT_FROM_EMAIL and EMAIL_USE_TLS (true) configure SMTP with STARTTLS. Without a host, debug mode writes local files to EMAIL_FILE_PATH (default local-outbox), and production disables email. Keep preview files private.
- Run `python vapid_key.py /private/path/push.pem` once, outside the web root. Set VAPID_PRIVATE_KEY to that absolute filename, VAPID_PUBLIC_KEY to the printed public key and VAPID_CONTACT to a monitored mailto URI. Protect the private key and share it between deployments. Rotating keys requires browsers to resubscribe.
- Serve the worker at /student/reminders/worker.js on the same HTTPS origin. Loopback works for local testing. Push needs a compatible browser, notification permission and outbound access to its push gateway. Students can disable a browser or remove every registered device.
