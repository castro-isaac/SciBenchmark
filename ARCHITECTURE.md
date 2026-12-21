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

Add a stable key, metadata, signature and baseline bodies to PROBLEMS. Add a generator branch returning positional arguments and an independent reference in cases. The sidebar groups problems by area. Extend the icon list for new areas. Update test_sci.py and the README. Run `python3 snapshot.py` from the repository root on the reference machine, then `python3 -m unittest -v`. The generator runs trusted bundled methods in a fresh temporary database and strips the token. It overwrites only the inline snapshot. Review the diff before deploying. Archive the previous database when changing cases or scoring.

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

A signed-in browser sends the problem version, method and Python source to a separate submission API. The API derives identity from the session, checks quotas, stores a private job and returns its ID. Only its owner can read job status and source. A coordinator claims jobs atomically, passes inputs to an isolated sandbox, validates bounded numerical responses against references held outside the sandbox, and destroys the sandbox on completion or timeout. Treat all solver output as untrusted. Never put service credentials in the browser or sandbox.

The existing local runner measures time in the same interpreter as the solver. Python code can alter those measurements or cache warm-up answers. Keep hosted practice results separate from official scores. For verified rankings, time batches of previously unseen inputs from an independent supervisor with a fixed CPU class and thread count. Exclude environment startup, document transfer overhead and rerun every baseline under the same protocol before opening a new leaderboard.
