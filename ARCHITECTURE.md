# Architecture

## Request flow

1. **index.html** is a dependency-free client. Local file mode reads a fixed snapshot. HTTP mode requests GET /api/catalog for problem definitions, starters, accepted runs, source, runner mode and a per-process request token.
2. **server.py** binds to 127.0.0.1 on port 8742. POST /api/runs accepts a JSON object with key, author, method and code and the X-Run-Token header. The handler checks the host, origin, token, body size and field lengths. HTTP 201 includes ms and error. Rejected runs return HTTP 400. Unauthorized requests return 403.
3. **problems.py** generates five seeded cases per problem. The service retains the reference arrays and passes only solver source and inputs via JSON on stdin to **runner.py**. Each submission gets one process. Docker is the default. Trusted mode runs a local Python child.
4. The parent checks each result against its reference. SQLite stores accepted source, display name, method, problem, runner mode, median milliseconds, maximum error and UTC creation time. The client refreshes the catalog, filters and sorts rows and computes the nondominated set. A single synchronous server serializes runs to reduce interference. Requests wait during execution.

## Measurement contract

The solver exports solve with the listed positional arguments. Each case gets one warm-up and five measured calls with fresh inputs. Timing starts after input construction and stops before output conversion. Startup, imports, top-level initialization, validation and serialization are excluded. Return an eager real vector. We take the median over all 25 durations and the maximum relative Euclidean error across all 25 outputs. All reference norms are nonzero. Wrong shapes, nonfinite entries and errors above 0.05 fail. A point dominates another when it is no worse on both metrics and strictly better on at least one. Zero errors are floored only for log plotting.

Reference solutions use Fourier mode decay, a manufactured SPD system, complex rotation, componentwise projection and expm1 respectively. These are floating-point references. Differences near machine precision should be treated as ties for scientific interpretation. Very short timings include Python call overhead.

## Trust boundary

This is a local development system. Display names are unverified, seeds are public and submitted code shares the timing process. A solver can cache results or manipulate measurements. The Docker profile removes networking, writable root storage and capabilities and sets CPU, PID, memory and time limits. No host directories are mounted. The parent buffers stdout and stderr. Neither runner is appropriate for hostile submissions.

Before public use, separate the API from disposable isolated workers on dedicated hosts, bound output and logs, introduce authenticated submissions, rate limits and a job queue, and measure from a trusted harness with private rotating cases. Version results by suite, image digest and hardware. Reevaluate finalists independently. Keep the existing practice scores separate.

## Extending the suite

Add a stable key, metadata, signature and baseline bodies to PROBLEMS. Add a generator branch returning positional arguments and an independent reference in cases. Add the sidebar icon in index.html. Extend test_sci.py and update the challenge count. Rebuild the offline snapshot from a fresh database with only bundled methods, omitting the token. Archive the previous database when changing cases or scoring.
