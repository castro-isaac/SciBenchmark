# SciBenchmark

[Public leaderboard](https://scibenchmark.io/) · [Roadmap](ROADMAP.md) · [Development log](DEVELOPMENT.md)

Compare numerical methods at a target accuracy. Select a problem, inspect a baseline, paste a Python solver, and see its median runtime and worst relative error on a work–precision plot.

Open **index.html** directly for a read-only tour of 34 measured baselines across 10 challenges. The snapshot was recorded on arm64 macOS with Python 3.13.5 and NumPy 2.4.4. Running the service generates a separate leaderboard on your machine.

## Interpreting results

Open [Scoring](https://scibenchmark.io/#scoring/poisson) to compare actual methods. A speedup of 2× means the solver takes half the reference time. Compare errors at your target tolerance before interpreting speedup. Public comparisons use the measured starter for each challenge. Modal practice uses a separate spectral inversion process in the same VM and saves the ratio only in local history.

## Run locally

Use Python 3.13 and Docker with a running daemon. From the repository root on macOS or Linux run

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install numpy==2.4.4
mkdir -p .venv/image
cp Dockerfile runner.py .venv/image/
docker build -t scibench:v1 .venv/image
python server.py
```

Open [SciBenchmark](http://127.0.0.1:8742) after the initial baseline runs. Choose **Submit solver**, enter a name and method, then run the supplied example or your own code. Clicking a ranked method loads its source into the editor.

For a Docker-free experiment with **only your own trusted code**, use `python server.py --runner trusted` after installing NumPy. This executes Python directly with your account permissions. Never paste unfamiliar code in this mode.

**Local execution only.** Both modes are for trusted participants. Keep the service on loopback. Do not expose it through a proxy or public tunnel. Results and source are stored in scores.sqlite3. Keep a backup and move the file aside to start fresh after a hardware or benchmark change.

## Hosting and submissions

Cloudflare Pages publishes the static leaderboard at https://scibenchmark.io/ on pushes to main. GitHub Pages remains enabled to forward old bookmarks. See [Architecture](ARCHITECTURE.md) for deployment settings. Keep secrets, databases and user code out of the repository. To roll back a release, revert the offending commit and check the Pages deployment.

Public visitors can inspect baseline code and rankings. The separate community pilot requires the Worker and coordinator described below. Local History shows the latest 30 jobs for the selected runner. The timed suite determines the ranking. Five additional randomized cases check accuracy before acceptance. No results sync to GitHub. See the roadmap for public execution requirements.

## Benchmarks

| Area | Problem | Output |
| --- | --- | --- |
| PDEs | Periodic heat flow | 512 samples |
| Linear algebra | Dense SPD solve | 96 unknowns |
| ODEs | Harmonic oscillator | Final position and velocity |
| Optimization | Box-constrained diagonal quadratic | 2,048 coordinates |
| Quadrature | Exponential integral family | 256 values |
| PDEs | [Periodic Poisson](https://scibenchmark.io/#poisson) | 32 × 32 field, flattened |
| Linear algebra | [Least squares](https://scibenchmark.io/#least) | 32 coefficients |
| ODEs | [Nonlinear pendulum](https://scibenchmark.io/#pendulum) | Angle and angular velocity |
| Optimization | [Simplex projection](https://scibenchmark.io/#simplex) | 2,048 probabilities |
| Quadrature | [Oscillatory cosine integrals](https://scibenchmark.io/#oscillatory) | 256 values |

Run `python -m unittest -v` for the trusted baseline and in-memory HTTP tests. See [Architecture](ARCHITECTURE.md) and [Development log](DEVELOPMENT.md).

## Optional Poisson practice pilot

This experimental mode runs the web UI on loopback and sends your solver and numerical inputs to Modal when you click **Run on Modal**. It requires your own configured Modal account and may incur charges. It is disabled by default. Use only your own non-sensitive test code. Keep credentials out of the solver and repository.

In a separate Python 3.13 environment with NumPy 2.4.4 installed, run `python -m pip install -r requirements-modal.txt`. Follow [Modal account setup](https://modal.com/docs/guide) for authentication. Start `python server.py --runner modal` and visit [Poisson practice](http://127.0.0.1:8742/#poisson). Choose **Practice solver**, give the bundled spectral solver a name and submit once. Expect a private result with error near machine precision and unchanged reference rankings. Check the Modal dashboard for terminated VMs and actual usage. Stop the local service with Ctrl+C.

The Python tests use no cloud credentials or paid jobs. A live provider smoke test remains outstanding. This mode has no user authentication or public API. Do not expose this development server to the internet.

## GitHub community pilot

[Compete on Poisson](https://scibenchmark.io/#poisson) uses GitHub sign-in. With the API and coordinator online, paste a Python/NumPy solve(f), name it, and consent to publication. Accepted entries list the GitHub username, method and measurements. Submitted source is never returned by the public API. Avoid secrets and sensitive code. Cloudflare stores pending source and Modal processes it. The board is experimental and times are unverified.

### Operator setup

1. Use Python 3.13, NumPy 2.4.4 and the pinned Modal SDK. Authenticate to Modal. Install Node 24 and Wrangler 4.176.2 if the prepared tools are absent. Run `python3 -m unittest`, `node --test api.test.mjs` and `python3 launch.py --dry-run`.
2. Use the SciBenchmark GitHub OAuth app with callback https://scibenchmark.io/api/callback. The client ID is public. Other operators must set SCIBENCH_GITHUB_ID and adapt the domain before deployment. Only the owner should generate the client secret.
3. Run `python3 launch.py` from the repository. Approve Cloudflare login for the account owning scibenchmark.io. The script creates or reuses D1 database scibenchmark-community, applies schema.sql and asks for the GitHub client secret with hidden input. It deploys scibenchmark-api on /api/* and starts the outbound coordinator. Do not paste credentials into chat, Git or shell commands. The coordinator key is stored outside the repository in ~/.scibenchmark/coordinator.key.
4. Keep the coordinator running and the Mac awake. After its first heartbeat, sign in and try the spectral starter once. Verify the accepted row, two attempts remaining, source removal and sandbox termination. Check the Modal billing dashboard and set a separate workspace spend limit before wider promotion. Attempt ceilings cannot guarantee a dollar limit.
5. Stop with Ctrl+C. Restart with `python3 launch.py`. Use `--deploy` only for deliberate API updates, which require the OAuth secret again and rotate the runner key. For an emergency stop, set SUBMISSIONS to off in the Cloudflare Worker and stop the coordinator. Already running VMs have a 30-second timeout. A deploy resets SUBMISSIONS to on.

Cloudflare Pages deploys the website independently. Changing the API files on GitHub does not change the Worker until redeployment.

### Cloudflare deployment access

If Cloudflare rejects the deployment-history request with 403, run `python3 launch.py --reauth` in the project directory. This starts a fresh Wrangler login with Workers Scripts access and continues deployment only after the history check passes. Use the account that owns scibenchmark.io. The check assumes scibenchmark-api already exists. Enter the GitHub client secret only at the hidden Terminal prompt. A successful deploy rotates the local coordinator key.

Wait for `Coordinator connected to SciBenchmark.` after starting the coordinator. This confirms an authenticated poll. Check /api/me for `online: true` while submissions are enabled. If the process repeatedly reports a connection error, check the reported TLS, DNS or HTTP failure before redeploying. The coordinator supplements Python’s default trust roots with certifi. Restart with Ctrl+C and `python3 launch.py` to load coordinator updates using the saved key.
