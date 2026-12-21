# Architecture

## Request flow

1. **index.html** is a dependency-free client. Public HTTPS and local file views read a fixed snapshot with no API calls. Only the exact loopback service origin requests GET /api/catalog for problem definitions, starters, accepted runs, source, runner mode and a per-process request token.
2. **server.py** binds to 127.0.0.1 on port 8742. POST /api/jobs accepts a JSON object with key, author, method and code and the X-Run-Token header. The handler checks the host, origin, token, body size and field lengths. HTTP 202 returns a random job ID and queued state. Invalid requests return 400 and a full queue returns 429. Unauthorized requests return 403.
3. **problems.py** generates five seeded cases per problem. The service retains the reference arrays and passes only solver source and inputs via JSON on stdin to **runner.py**. A submission gets a timed process and, after passing, a second process with five newly seeded inputs. The second result gates acceptance without changing the timed score. Each process has ten seconds. Docker is the default. Trusted mode runs a local Python child.
4. The parent checks each result against its reference. SQLite stores accepted source, display name, method, problem, runner mode, median milliseconds, maximum error and UTC creation time. The client refreshes the catalog, filters and sorts rows and computes the nondominated set. A single background thread serializes execution while the HTTP handler remains available.

## Practice queue

**jobs.py** stores up to eight queued or running jobs per mode. SQLite immediate transactions serialize admission and FIFO claims. The worker transitions queued → running → accepted or failed. Accepted runs and status changes commit together. Terminal jobs drop their temporary source copy. Accepted source stays in runs. On startup, interrupted jobs fail without rerunning submitted code. Use one service per database.

GET /api/jobs/{id} returns status and metrics. GET /api/jobs returns the latest 30 jobs in this local mode. Both require the request token. This is shared local history without account isolation. The fresh suite uses a new random seed for every submission. Inputs are visible inside the solver, so passing this check does not certify a competition score.

## Measurement contract

The solver exports solve with the listed positional arguments. Each case gets one warm-up and five measured calls with fresh inputs. Timing starts after input construction and stops before output conversion. Startup, imports, top-level initialization, validation and serialization are excluded. Return an eager real vector. We take the median over all 25 durations and the maximum relative Euclidean error across all 25 outputs. All reference norms are nonzero. Wrong shapes, nonfinite entries and errors above 0.05 fail. A point dominates another when it is no worse on both metrics and strictly better on at least one. Zero errors are floored only for log plotting.

Reference solutions use Fourier mode decay, a manufactured SPD system, complex rotation, componentwise projection and expm1 respectively. These are floating-point references. Differences near machine precision should be treated as ties for scientific interpretation. Very short timings include Python call overhead.

## Trust boundary

This is a local development system. Display names are unverified, the timed seed is public and submitted code shares the timing process. A solver can cache results or manipulate measurements. The Docker profile removes networking, writable root storage and capabilities and sets CPU, PID, memory and time limits. No host directories are mounted. The parent buffers stdout and stderr. Neither runner is appropriate for hostile submissions.

Before public use, separate the API from disposable isolated workers on dedicated hosts, bound output and logs, introduce authenticated submissions, rate limits and a job queue, and measure from a trusted harness with private rotating cases. Version results by suite, image digest and hardware. Reevaluate finalists independently. Keep the existing practice scores separate.

## Extending the suite

Add a stable key, metadata, signature and baseline bodies to PROBLEMS. Add a generator branch returning positional arguments and an independent reference in cases. The sidebar groups problems by area. Update the Worker allowlist in api.mjs. Extend the icon list for new areas. Update test_sci.py and the README. Run `python3 snapshot.py` from the repository root on the reference machine, then `python3 -m unittest -v`. The generator runs trusted bundled methods in a fresh temporary database and strips the token. It overwrites only the inline snapshot. Review the diff before deploying. Archive the previous database when changing cases or scoring.

## Public deployment

Cloudflare Pages project `scibenchmark` tracks `castro-isaac/SciBenchmark` on `main` via the Cloudflare GitHub app. Use the repository root, no framework preset, and output directory `site`. The dashboard build command is

```sh
mkdir -p site && cp index.html site/ && printf '%s\n' '/*' '  X-Content-Type-Options: nosniff' '  Referrer-Policy: strict-origin-when-cross-origin' '  X-Frame-Options: DENY' > site/_headers
```

Reserve site/ for generated public assets. Python and local scores stay outside this directory. If adding assets, update the build command. The previous GitHub Pages URL uses a JavaScript redirect that preserves the query and challenge fragment. Local files, preview URLs and the loopback service bypass the redirect.

After a push, check the production commit in Cloudflare Pages and open https://scibenchmark.pages.dev/#ode. Confirm the oscillator table and starter code. Test the corresponding GitHub Pages bookmark. To recover from a bad deployment, roll back in Cloudflare and revert the offending change on main. If the Cloudflare hostname is unavailable, remove the GitHub redirect before directing users back to the original address.

## Suite 01 reference checks

The periodic Poisson reference uses sampled trigonometric modes with a prescribed Laplacian. The least-squares residual is a unit vector orthogonal to the design matrix. The pendulum reference integrates Taylor coefficients of angle, velocity, sine and cosine to order 16 in 64 steps. Tests check conservation of mechanical energy. The simplex reference removes inactive coordinates until all remaining entries are positive. The cosine integral uses the analytic limit at zero and exact zeros at prescribed multiples of π.

## Proposed hosted practice flow

A signed-in browser sends the problem version, method and Python source to a separate submission API. The API derives identity from the session, checks quotas, stores a private job and returns its ID. Only the owner can read their complete attempt history. No public or account endpoint returns submitted source. A coordinator claims jobs atomically, passes inputs to an isolated sandbox, validates bounded numerical responses against references held outside the sandbox, and destroys the sandbox on completion or timeout. Treat all solver output as untrusted. Never put service credentials in the browser or sandbox.

The existing local runner measures time in the same interpreter as the solver. Python code can alter those measurements or cache warm-up answers. Keep hosted practice results separate from official scores. For verified rankings, time batches of previously unseen inputs from an independent supervisor with a fixed CPU class and thread count. Exclude environment startup, document transfer overhead and rerun every baseline under the same protocol before opening a new leaderboard.

## Practice transport

The optional modal mode uses the existing loopback API. It loads the full reference snapshot and never starts a VM during initialization. A single SQLite transaction enforces one active job and ten attempts in a rolling 24-hour window per local database. This is a development limit, not an account quota or hard spending cap.

The coordinator generates five timed inputs, sends the solver and inputs as JSON via stdin and scores the returned arrays locally. Only a passing solver receives a second VM with five fresh inputs. The transport requests a network-blocked Modal VM with one physical core, 1 GiB of memory, a 30-second lifetime and a 10-second command limit. The image includes Python 3.13, NumPy 2.4.4 and runner.py. No credentials, volumes or reference arrays are passed to the VM. The client discards stderr and rejects stdout beyond 2 MiB while consuming chunks. It requests termination in a finally block and never retries locally.

Job source is held in SQLite while queued or running and cleared on completion or recovery. This is not secure erasure. Local history retains metadata and scores. Modal processes submitted code under its own retention policies. The local server has one trust domain and no user separation. Results stay out of the runs table. Neither solver-reported time nor the provider's billing duration is suitable for verified rankings.

Before inviting external users, test provider timeouts, process limits, log volume, cleanup and cost. Add authenticated ownership, a server-wide spending cutoff, independent timing and a durable queue with leases. Compare providers using identical inputs, dependency versions and a single-threaded baseline. Record cold startup, total billed seconds and within-VM versus between-VM timing variability separately.

## Reference timing and accuracy

The Scoring view uses the fragment #scoring/<problem> and reads the same catalog as the table. Select the bundled SciBenchmark method whose source matches the starter before applying any tolerance filter. Divide its median milliseconds by the candidate median. Use full precision for division and round only for display. The numerical reference arrays come from the problem generator, independently of this timing selection.

Modal practice sends two jobs sequentially to separate Python processes in one timed VM. The first runs the selected starter on the same five inputs. The coordinator retains its result outside the VM before sending solver code. It requires finite, correctly shaped reference results with worst relative error at most 1e-10. The candidate still has the ordinary 5% threshold and a second VM for holdout validation. Each command has ten seconds within a 30-second VM lifetime. No extra VM is needed for calibration.

SQLite adds a nullable reference_ms to existing jobs and derives speedup on read. Previous jobs with unknown reference times stay uncalibrated. The reference runs first, so warm caches, host contention and timer manipulation can affect the ratio. These are practice measurements. Official comparisons will require an independent timer, repeated trials and hardware controls.

## Community Poisson beta

The production origin is https://scibenchmark.io. Pages serves the explorer. A separately deployed Worker (api.mjs) serves only /api/* and uses D1. The pages.dev mirror stays read-only. GitHub OAuth uses state, PKCE S256 and a fixed callback. No private repository scopes are requested. The Worker reads the public account identity, discards GitHub credentials and stores a hash of a random 24-hour session ID. Host-only cookies are Secure, HttpOnly and SameSite=Lax. Browser writes require the production Origin and JSON. User history uses the session's numeric GitHub ID.

Each admission is one conditional database insert. Rolling limits are three attempts per account in 24 hours, 20 globally in 24 hours and 200 globally in 30 days. All admitted attempts count, including failed and expired ones. Only one outstanding job per account and four globally are allowed. A coordinator heartbeat within 90 seconds is required. There is no automatic retry of claimed work. Claims are serialized using a transactional D1 batch and each completion needs the current lease and coordinator credential. On each claim, waiting jobs older than ten minutes and running jobs older than five minutes expire. Completion or expiry clears the live source column. This is not secure deletion from provider backups. Offline queues are cleaned on the next poll. The coordinator polls outbound only and never runs submitted Python on the host.

The production coordinator runs in Modal. It calls the same two-VM Modal evaluation path as local practice. The 200-attempt limit allows at most 400 VM requests per rolling month through normal processing. Image builds, retries at the infrastructure layer, local experiments and other workspace workloads are separate. Do not equate attempt limits with a provider billing cap. Monitor Modal usage and configure provider spending controls separately. Rankings remain experimental. GitHub usernames can change, so historical rows show the handle at submission.

### Scheduled cloud coordinator

The private Modal app scibenchmark-coordinator schedules poll every 30 seconds. Each invocation handles at most one claim. It can scale to zero between polls, with one container maximum, a 150-second function timeout and no configured retries. Delays and cold starts can increase queue latency. Cloudflare closes admission if it misses 90 seconds of heartbeats. An interrupted claim expires after five minutes on the next poll. D1 serializes claims even during local fallback.

The deployer builds a standalone runner image and supplies its ID to the coordinator. Only poll receives the Worker key through a Modal Secret. The separate smoke function has no queue credential. Neither function passes secrets to solver VMs. The private smoke test runs only on demand. Cloud coordination and tests incur separate usage from public submission quotas.

## Multi-problem submissions and profiles

The problem key flows from the hash route to the submission, D1 lease and evaluator. The Worker allowlist mirrors problems.py. upgrade.sql adds submissions.problem with a Poisson default for legacy rows. The coordinator advertises suite 2 on claims. Older clients may claim only Poisson. All problems share the same admission counters and one running lease. Calibration runs the first registered method, including 4096-step RK4 for the pendulum. The separate fresh suite is a validation gate.

GET /api/board?problem=KEY returns up to 100 accepted results ordered by speedup for one challenge. GET /api/profile?id=ID&page=N uses the public GitHub numeric ID and exposes only accepted rows and aggregate counts. GET /api/jobs?page=N uses the server session and returns up to 20 private metadata rows per page. The public and private views use zero-based pages. Both omit source and lease tokens. A request sequence counter discards stale leaderboard responses during navigation.

The privacy and terms routes are static hash pages. Submission consent links both documents. No new email, bio, analytics or marketing data is collected for these profiles.
