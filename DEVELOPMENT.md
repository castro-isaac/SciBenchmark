# Development log

## 2026-12-21 · Initial local prototype

- Added five numerical problem families with 19 executable Python and NumPy baselines.
- Built a responsive problem browser, source editor, tolerance filters, speed and accuracy rankings, and an interactive work–precision diagram.
- Added the loopback HTTP API, SQLite persistence, reference scoring and separate trusted and Docker runner modes.
- Measured the offline baseline snapshot on macOS arm64. The trusted test suite exercises all baseline implementations, HTTP requests in memory, invalid outputs, token checks, static file restrictions and scoring arithmetic.
- Docker and live socket tests remain pending in an environment with a Docker daemon and permission to bind a port.

## Next milestones

1. Verify the Docker path on Linux and add automated browser coverage.
2. Add hardware and environment metadata, immutable suite versions and additional nonlinear benchmarks.
3. Build isolated competition workers and independent score verification before accepting public code.

Append a dated entry for each change covering behavior, architecture decisions, validation and outstanding limitations.

## 2026-12-21 · Public explorer and local submission queue

- Recorded the three-phase launch plan in ROADMAP.md. Public and offline views now use measured baselines without contacting an API. Only the exact loopback origin exposes local submission controls.
- Replaced synchronous POST /api/runs with POST /api/jobs and polling. Added a bounded SQLite queue, local history, atomic acceptance and restart handling. The worker is a local thread, so dedicated execution infrastructure is still required.
- Added a second accuracy gate with five fresh randomized inputs per submission. Only the original suite contributes to displayed metrics.
- Validated eight automated tests with in-memory HTTP and the trusted Python runner. Public authentication, Docker validation, independent timing and production isolation remain open.

## 2026-12-21 · Cloudflare Pages migration

- Connected the Cloudflare GitHub app to SciBenchmark only and deployed the static explorer from main to https://scibenchmark.pages.dev/.
- Verified HTTPS, the work–precision chart, ODE rankings, and the read-only Python starter in Safari.
- Added a canonical URL and a redirect for existing GitHub Pages bookmarks. Public solver execution remains disabled.

## 2026-12-21 · Second set of challenges

- Added periodic Poisson, least squares, nonlinear pendulum, simplex projection and oscillatory quadrature. Grouped the sidebar by topic and retained all original fragment links.
- Generated 34 measured baselines from a clean temporary database using snapshot.py. The public page includes only bundled methods.
- Ran 11 trusted-mode tests, including physical and mathematical reference checks, a second seed for all 15 new solvers and published source checks.
- Documented a proposed hosted practice flow. Public execution stays disabled while isolation, abuse controls and independent timing are pending.

## 2026-12-21 · Opt-in Poisson practice transport

- Fixed a browser submission bug that referenced an undefined problem ID. A single-problem catalog now selects its available challenge by default.
- Added a Modal VM adapter and a loopback-only practice view. The default Docker and trusted modes remain separate. Modal mode skips baseline execution on startup, limits jobs, clears completed source and keeps practice scores out of the public snapshot.
- Verified 16 tests offline, including a complete simulated two-suite Poisson job, quota expiry, malformed and oversized responses, VM cleanup and failure without local fallback. Loaded Modal SDK 1.7.1 and constructed the image definition locally. Live VM execution, provider costs and isolation remain unverified.

## 2026-12-21 · Scoring guide and relative speed

- Added a shareable scoring page for each challenge, an interactive comparison and a speedup column tied to a fixed starter baseline. Checked reference matches for all ten problems.
- Added same-VM calibration before Poisson submissions, validation of reference results, a backward-compatible jobs migration and relative speed in private history.
- Passed 19 offline tests including same-VM process order, failed calibration and ratio arithmetic. Live Modal account setup and execution remain pending. No change to public execution permissions.

## 2026-12-21 · Poisson community pilot

- Verified scibenchmark.io over HTTPS and registered GitHub OAuth with an exact callback. Added a same-origin Worker, D1 schema, outbound coordinator and experimental rankings separate from the snapshot.
- Added publication consent, private history and rolling account and site limits. The API rejects client-provided identity and only accepts results through a coordinator lease.
- Moved the local development service to threaded HTTP with idle timeouts after an idle browser connection delayed the practice page. Added a concurrent connection regression test.
- Verified the offline Python suite, Node integration tests, local D1 schema and heartbeat, Wrangler dry run and a simulated browser submission. The earlier real Modal FFT practice run passed fresh cases. Production OAuth exchange, Worker deployment and an end-to-end public submission remain to be verified.

## 2026-12-21 · Worker deployment authorization

The service and secret-list requests returned 200, but the deployments endpoint returned 403. The original OAuth login omitted workers_scripts:write. The launcher now requests that scope, supports explicit reauthorization and checks deployment history before D1 setup or the GitHub secret prompt. The diagnostic targets the existing scibenchmark-api Worker. Local dry run and 26 tests passed. Live access requires renewed operator consent.

## 2026-12-21 · Coordinator connectivity

- Verified the production status and board endpoints after Worker deployment. The coordinator remained offline and the local Python TLS context had no trusted roots.
- Added certifi roots while preserving hostname checks and redirect refusal. Report connection success after an authenticated poll and distinguish network errors without logging secrets. Live polling still needs verification after restarting the local process.

## 2026-12-21 · Cloudflare 1010 and live queue verification

- Cloudflare rejected urllib's default User-Agent before the Worker received the request. The coordinator now identifies itself as SciBenchmark-Coordinator/1.0 and distinguishes Cloudflare 1010 from Worker authorization failures.
- Verified an authenticated production poll against an empty queue with the existing key. The public status endpoint reported online. No Modal job ran. Restart existing coordinators with Ctrl+C and `python3 launch.py` to keep polling.
- All 30 Python tests and both Worker tests passed.

## 2026-12-21 · Scheduled Modal coordinator

- Deployed scibenchmark-coordinator with a 30-second schedule, one polling container maximum and no permanently allocated container. The Mac is optional for local fallback. Cloudflare quotas and the 90-second heartbeat gate remain unchanged.
- Confirmed repeated automatic polls in Modal logs and online status from the production API. The private spectral smoke test passed both solver VMs with relative error 3.46e-15 and did not write a public score. No signed-in submission was made during deployment.
- Passed 31 Python and two Worker tests, including cloud VM isolation. Documented restarts, credential rotation, diagnostics and shutdown.

## 2026-12-21 · Multi-problem community release

- Expanded to 15 challenges and 44 timed baselines in five collapsible categories. Added advection, symmetric eigenvalues, logistic growth, sparse shrinkage and rational quadrature.
- Deployed the updated Modal evaluator, applied the additive D1 migration and deployed the Worker preserving existing credentials. Confirmed the new advection starter remotely with a worst relative error of 5.37e-15.
- Added public results by GitHub ID, owner-only paginated history, problem-specific boards, OAuth return routing, privacy and terms pages. Attempt limits remain shared across the catalog.
- Tested all starter contracts with simulated transport and all forms with simulated signed-in API responses. Live OAuth and a real user publication remain separate acceptance checks.
