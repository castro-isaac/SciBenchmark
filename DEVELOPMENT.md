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
