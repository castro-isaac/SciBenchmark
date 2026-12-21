# SciBenchmark roadmap

## Phase 1 — Public leaderboard

Host the measured baseline explorer over HTTPS on Cloudflare Pages. Preserve GitHub Pages bookmarks with a redirect. Deploy automatically from main. Keep the static page independent of the Python API. Verify each challenge, source inspection, sorting and accuracy filters. Consider a custom domain after checking availability and cost.

## Phase 2 — Public submissions

Build alongside Phase 1. Keep public execution disabled until the following checks pass.

- Authenticate with GitHub and associate each job with an immutable account ID. Add personal history and explicit source-sharing choices.
- Separate the website and API from the execution service. Start with a durable local queue, then use PostgreSQL for shared state and transactional job claims. Enforce per-user and global quotas.
- Provision a dedicated benchmark host separate from other projects. Evaluate gVisor or disposable microVMs. Disable network access and host mounts, remove credentials, cap CPU, memory, processes, output and time, and destroy the environment after every job.
- Generate private, versioned test cases. Keep reference answers outside the runner. Use an independent timing harness on consistent hardware, recheck leading submissions and distinguish verified results from practice runs.
- Test abuse controls, recovery, backups and a submission kill switch. Pilot with invited researchers before public registration.

Initial planning estimate is $19–62 per month including a web/API host, execution host, self-hosted database and domain. Recheck pricing before provisioning. No purchase is required for the static release.

## Phase 3 — Research community

Add researcher profiles, affiliations, publication links and opt-in public solver code. Expand to Julia, Fortran and C++, scaling competitions and community-proposed problems.

## Milestone policy

Track implementation and validation in [DEVELOPMENT.md](DEVELOPMENT.md). Announce open competition only after the public submission gates above pass.

## Proposed first submission pilot

1. Invite a few GitHub users to a single Python/NumPy problem. Start with periodic Poisson. Show a starter, editable code, queue status, runtime, worst error and validation failures. Keep code and practice scores private by default.
2. Evaluate Supabase for authentication and PostgreSQL, a separate API for job submission, and [Modal Sandboxes](https://modal.com/docs/guide/sandboxes) for isolated execution. Require outbound networking disabled, no secrets and enforced resource limits. Start with one active job per user, ten attempts per day, a global spending cap and an emergency off switch.
3. Validate timeouts, oversized output, account separation, repeated jobs and recovery before expanding the pilot. Publish only opt-in results remeasured under the independent protocol in [Architecture](ARCHITECTURE.md). Keep source sharing a separate choice.

## Runner selection checkpoint

The first adapter targets [Modal](https://modal.com/docs/guide/sandboxes) because the coordinator already uses Python and can define a pinned NumPy environment and disposable VM directly. It is experimental. Compare [E2B](https://e2b.dev/pricing) for another metered sandbox and [Cloudflare Sandboxes](https://developers.cloudflare.com/sandbox/) for a Workers-based implementation. Keep the provider boundary at the solver payload and bounded result. Evaluate dedicated isolated hardware for verified rankings once there is enough traffic to justify maintenance.

Next validate a real Poisson submission and cleanup under a small approved budget. Then implement authenticated owner-only status, per-account quotas and a global cost cutoff before an invite-only trial. Keep public deployment static until those controls are verified.
