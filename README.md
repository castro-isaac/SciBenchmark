# SciBenchmark

[Public leaderboard](https://scibenchmark.pages.dev/) · [Roadmap](ROADMAP.md) · [Development log](DEVELOPMENT.md)

Compare numerical methods at a target accuracy. Select a problem, inspect a baseline, paste a Python solver, and see its median runtime and worst relative error on a work–precision plot.

Open **index.html** directly for a read-only tour of 34 measured baselines across 10 challenges. The snapshot was recorded on arm64 macOS with Python 3.13.5 and NumPy 2.4.4. Running the service generates a separate leaderboard on your machine.

## Interpreting results

Open [Scoring](https://scibenchmark.pages.dev/#scoring/poisson) to compare actual methods. A speedup of 2× means the solver takes half the reference time. Compare errors at your target tolerance before interpreting speedup. Public comparisons use the measured starter for each challenge. Modal practice uses a separate spectral inversion process in the same VM and saves the ratio only in local history.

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

Cloudflare Pages publishes the static leaderboard at https://scibenchmark.pages.dev/ on pushes to main. GitHub Pages remains enabled to forward old bookmarks. See [Architecture](ARCHITECTURE.md) for deployment settings. Keep secrets, databases and user code out of the repository. To roll back a release, revert the offending commit and check the Pages deployment.

Public visitors can inspect code and rankings. Only the local server accepts jobs. Local History shows the latest 30 jobs for the selected runner. The timed suite determines the ranking. Five additional randomized cases check accuracy before acceptance. No results sync to GitHub. See the roadmap for public execution requirements.

## Benchmarks

| Area | Problem | Output |
| --- | --- | --- |
| PDEs | Periodic heat flow | 512 samples |
| Linear algebra | Dense SPD solve | 96 unknowns |
| ODEs | Harmonic oscillator | Final position and velocity |
| Optimization | Box-constrained diagonal quadratic | 2,048 coordinates |
| Quadrature | Exponential integral family | 256 values |
| PDEs | [Periodic Poisson](https://scibenchmark.pages.dev/#poisson) | 32 × 32 field, flattened |
| Linear algebra | [Least squares](https://scibenchmark.pages.dev/#least) | 32 coefficients |
| ODEs | [Nonlinear pendulum](https://scibenchmark.pages.dev/#pendulum) | Angle and angular velocity |
| Optimization | [Simplex projection](https://scibenchmark.pages.dev/#simplex) | 2,048 probabilities |
| Quadrature | [Oscillatory cosine integrals](https://scibenchmark.pages.dev/#oscillatory) | 256 values |

Run `python -m unittest -v` for the trusted baseline and in-memory HTTP tests. See [Architecture](ARCHITECTURE.md) and [Development log](DEVELOPMENT.md).

## Optional Poisson practice pilot

This experimental mode runs the web UI on loopback and sends your solver and numerical inputs to Modal when you click **Run on Modal**. It requires your own configured Modal account and may incur charges. It is disabled by default. Use only your own non-sensitive test code. Keep credentials out of the solver and repository.

In a separate Python 3.13 environment with NumPy 2.4.4 installed, run `python -m pip install -r requirements-modal.txt`. Follow [Modal account setup](https://modal.com/docs/guide) for authentication. Start `python server.py --runner modal` and visit [Poisson practice](http://127.0.0.1:8742/#poisson). Choose **Practice solver**, give the bundled spectral solver a name and submit once. Expect a private result with error near machine precision and unchanged reference rankings. Check the Modal dashboard for terminated VMs and actual usage. Stop the local service with Ctrl+C.

The 19 offline tests use no cloud credentials or paid jobs. A live provider smoke test remains outstanding. This mode has no user authentication or public API. Do not expose this development server to the internet.
