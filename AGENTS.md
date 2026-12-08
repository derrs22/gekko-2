# Gekko 2 repository rules

This repository contains the standalone Gekko 2 paper workspace and its static
browser demo. Keep them independent of private projects and deployments.

- Keep the trading workspace on loopback. The hosted build can serve static assets
  and the fictional lesson. It must never accept credentials or pair with a bridge.
- The deterministic paper engine owns permissions, risk, order validation,
  idempotency, accounting and recovery. Agents propose and explain. An individual
  explicitly approves every simulation. Preserve per-agent credentials and the
  separate opt-in before personal context leaves the local workspace.
- Keep Firebase on Spark and use only static assets on Cloudflare. Use mocked
  provider calls or public no-cost data for verification.
- Use Python 3.11+ and Node.js 24. Run the applicable checks from CONTRIBUTING.md.
  Never commit local databases, logs, tokens, private settings or captured evidence.
