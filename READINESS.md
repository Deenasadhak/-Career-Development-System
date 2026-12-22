# Local release review

**Scope** — local verification and public demonstration. The demo is for fictional records only. A local rehearsal cannot establish that a public deployment, notification provider or guidance methodology is ready for real students.

## Local checks

- Fresh SQLite installation with migrations, shared database cache, seeded questions and programme import. Django deployment checks passed under a simulated HTTPS configuration with debug disabled, including subdomain HSTS and preload. Those two switches are isolated to the rehearsal. Review the actual domain before using them.
- Collected static assets and verified a restored SQLite snapshot against the readiness checks. The loopback preview uses Waitress, the reviewed catalogue filter and the local email outbox. External push is disabled in local preview mode.
- Forty-two automated tests cover student workflows, anonymous requests, private data export, programme filtering, chat model failures, delayed responses, caching, rate limits, forum moderation and reminders. Run tests with SHARED_CACHE=false to keep the test cache isolated.
- The Django test client exercised 40 requests to the fast guide with four concurrent workers and distinct simulated guest identities on a restored database. Median 159.5 ms, 95th percentile 281 ms, slowest 333 ms. These measurements cover four common questions about BCA, admissions, Commerce and scholarships. They exclude network latency and fresh text generation.
- Chat is advisory. The guide retrieves known information and assessment signals. Optional generation happens separately. Busy or offline models cannot block the quick guide. The initial model wait is bounded at 2.5 seconds, excluding database and network overhead. The browser can continue to ask questions and polls for partial and final text.

## Catalogue scope

The import links 75 programme families at 35 institutions. Programme availability was checked against the 2026 [Kerala CEE prospectus](https://cee.kerala.gov.in/keam2026/pdf/Prospectus.pdf) and [MG University CAP](https://cap.mgu.ac.in/) pages. See each programme for its source and review date. The reviewed filter omits unsupported links and records older than 365 days. The command is idempotent and does not renew dates on rerun. Review new notices before each admission cycle. Keep REVIEWED_ONLY=true.

The directory is incomplete. Programme sources do not establish current fees, cutoffs, stream requirements, entry dates or available seats. Unsourced fees and cutoffs are hidden. Mark ranges, career pathways and course descriptions remain illustrative. A counsellor should check the assessment weights, language, accessibility and examples across streams before student-facing release.

## Operational checks

1. Create an isolated deployment. Use a persistent secret, explicit hosts, HTTPS, a trusted proxy and protected database and backups. Keep Ollama bound to loopback. Run migrate, createcachetable, import_programmes and collectstatic. See README.md for the clean-install sequence.
2. Monitor /health/ for database readiness. Run manage.py readiness --local for an isolated rehearsal. The full manage.py readiness command additionally checks public origin, SMTP configuration, push credentials and recent scheduler heartbeat. Probe the local model separately. Route errors and overdue backup alerts to the operator.
3. Keep one Waitress process per local model host. Review capacity before scaling out. Protect the app and model endpoints at the proxy and use per-client throttling there. Configure HTTPS forwarding only on a trusted proxy.
4. Schedule manage.py backup_sqlite with a new protected destination per run. Test restore by pointing DATABASE_PATH at a copy and running readiness. Establish backup retention and deletion rules. Run clearsessions regularly. Keep email previews, recovery links and caches private. Restrict access to local-state. Rotate backups according to the approved retention policy.
5. Use a real sender, monitored VAPID contact and supervised scheduler only in the target environment. Test delivery, account recovery, opt-out and overdue alerts with consent. An unverified SMTP address receives only a generic reminder. Never expose the local outbox.
6. Assign moderation and privacy contacts. Review reported threads in admin. Agree on a retention period and a process for removing accounts, backups and student data. Check the school’s safeguarding requirements before enrolment.

## Student pilot

Ask students from different streams to find two courses before marks arrive, compare colleges, interpret an assessment, verify a programme source, ask a follow-up question and change a reminder. Include keyboard, screen-reader and small-phone testing. Record where they hesitate and correct misleading advice. Have a fluent reviewer check Malayalam answers. No such human study has been claimed here.


## Live model checks

Ollama verified the local Qwen 2.5 1.5B install. With the same one-sentence coding-project question, the Django client observed a complete Qwen response after 9.53 seconds, compared with 54.05 seconds for Gemma 4 12B. A second fresh Qwen prompt took 1.53 seconds. Cached replies took 31–32 ms. These are individual observations with polling on this CPU, not guaranteed timings. The second response suggested two broad careers without explaining how they combined the student's interests. Seek a follow-up and verify advice. Gemma remains the report model. No production service was contacted for generated answers.



## Student journey rehearsal

Use a fresh account on an isolated database. Try Commerce, 82% and an interest in software. Check that the dashboard suggests courses without asking for unrelated personal details. Save after three interest questions and resume at question four. Complete the eight sections and check the report for stream warnings. Try the optional quiz separately. Match scores are exploratory and must be reviewed alongside subject and entrance requirements.

Choose Commerce and Ernakulam in Course finder. Follow BCA to the directory, compare two listings, save one, reload the shortlist and remove it. Check the application checklist, add and clear a deadline, and start a roadmap. Mark a task complete and confirm it stays checked on the Roadmaps page. Check navigation at 320, 390, 768 and 1366 pixels.

Run migrations before starting this version. Migration 0013 adds private saved programme identifiers to GuidanceProfile. Only currently listed programmes appear on the shortlist.
