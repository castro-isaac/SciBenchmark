# SciBenchmark

[Public leaderboard](https://scibenchmark.pages.dev/) · [Roadmap](ROADMAP.md) · [Development log](DEVELOPMENT.md)

Compare numerical methods at a target accuracy. Select a problem, inspect a baseline, paste a Python solver, and see its median runtime and worst relative error on a work–precision plot.

Open **index.html** directly for a read-only tour of 34 measured baselines across 10 challenges. The snapshot was recorded on arm64 macOS with Python 3.13.5 and NumPy 2.4.4. Running the service generates a separate leaderboard on your machine.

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
