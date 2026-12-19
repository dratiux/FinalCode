# P79 trust-boundary remediation evidence

This directory records actual executions for the remediation of the P78 review
findings. It is an engineering record, not a security certification.

## Identity

- Repository: `dratiux/Final`
- Branch: `p75/security-gate-integrity`
- PR: #17 (open, not merged)
- Base: `11088f6bf9dcb1b09dee69e94b695e8cf39f5d33`
- P78 head / P79 pre-fix baseline:
  `74fa784b5494e9e8ab94bbb3f0e520190539aa78`
- Final head: the commit containing this evidence (see PR #17).

## Disposition

| Finding | Disposition | Evidence / residual |
|---|---|---|
| P79-01 protected runtime isolation | **Prepared, installed verification pending** | Root-owned `scripts/final-trusted` launcher (`env -i`, `/usr/bin/python3 -I -S`); `verdict.py` refuses an unisolated/non-sanitized runtime when running from the protected installation. `runtime_isolation` regression passes. The protected installation was not upgraded in this session, so the installed path is unverified. |
| P79-02 trust contract split | **Fixed in source** | `verify_bundle` reports `proof_integrity_valid`, `installation_trusted`, `proof_authenticated`; legacy `trusted` is the authenticity alias and is false for file verification. Gate evaluator requires both authenticated and installation-trusted evidence. `trust_contract_fields` regression passes. |
| P79-03 owner-only governance | **Fixed in source** | Owner-only approvals (A1–A5, A7) are refused for authorization; records can be retained as `authorization_state: audit-only` and never satisfy `delivery_gate`. `governance_owner_only_unavailable` regression passes. |
| P79-04 TOCTOU | **Investigated and fixed** | The scanner report is now delivered over an anonymous descriptor and checked against the on-disk copy; a deterministic injected interleaving that rewrites the report makes `run_scan` fail closed. `toctou_report_substitution` regression passes. Residual: a same-uid attacker could in principle access `/proc/<pid>/fd`; no such attack was demonstrated. |
| P79-05A metadata binding | **Deferred** | Install metadata remains protected by root ownership only; it is not self-hashed. No practical path was found under 0755/0644 root-owned permissions. |
| P79-05B freshness ceiling | **Fixed** | `--max-scan-age-seconds` is capped at 7 days; the regression asserts exit 3 above the ceiling. |
| P79-05C findings provenance | **Fixed** | The verdict records the effective `findings_digest` and the resolved `target`; the target remains caller-selected input and findings can only add blockers, never suppress scanner observations. |

## Protected execution architecture

- `scripts/final-trusted` is installed root-owned (0755) into the protected
  root. It refuses PATH invocation, then executes
  `/usr/bin/env -i PATH=/usr/bin:/bin HOME=/nonexistent LC_ALL=C /usr/bin/python3 -I -S <root>/verdict.py`.
- `-I` ignores Python environment variables and disables user site; `-S`
  disables site initialization, so `sitecustomize`/`usercustomize` cannot run.
  `env -i` removes `LD_PRELOAD`, `PYTHONPATH`, `PYTHONHOME` and other startup
  vectors.
- When `verdict.py` runs from a root-owned (different-uid) directory, it
  requires `sys.flags.isolated`, `sys.flags.no_site`,
  `sys.flags.ignore_environment`, a sanitized environment allowlist, and no
  known loader variables. Otherwise it prints a controlled exit-3 error.
- This is an enforceable runtime property, not a caller marker.
- Consumers: the protected verdict is the only consumer of the launcher; the
  repository copy is a development tool and is never trusted.
- What remains unprovable: the agent can still run a *different* program and
  report its output. The launcher protects the protected verdict's own
  execution; it cannot make an untrusted caller's report truthful.

## Trust contract

- `proof_integrity_valid`: the proof's schema, digest chain, run binding,
  manifest completeness and (with a target) T4 reconciliation pass.
- `installation_trusted`: the live protected installation passes ownership and
  digest checks and the verifier is inside it.
- `proof_authenticated`: the evidence origin was established by protected
  execution. `verify_bundle` always returns false; only the in-process scan
  path can mark it true.
- Legacy aliases: `valid` = integrity, `trusted` = authenticity (therefore
  false for file verification). `--require-trusted` on a file proof fails.

## Governance contract

Owner-only approvals are **unavailable** for authorization. `validate_approval`
refuses A1–A5/A7; `grant_approval` cannot register them; `delivery_gate` fails
closed. A record with `authorization_state: audit-only` can be retained and is
never usable by `require_approval` or Delivery. A6 (separation of duties)
remains enforceable. No cryptographic owner identity exists.

## Runtime verification

The protected installation still contains the P77 code and no `final-trusted`
launcher. A privileged upgrade is required:

```bash
sudo python3 scripts/install-trusted.py install --upgrade
sudo python3 scripts/install-trusted.py verify
```

Until that runs, installed-runtime verification of P79 is **not claimed**.

## Remaining limitations

- Installed P79 runtime not verified (requires administrator upgrade).
- No cryptographic owner identity; TTY presence is not human identity.
- `install-metadata.json` is not self-hashed; root ownership is the control.
- Scanner matching is heuristic; zero observations is not proof of security.
- The target path is caller-selected; the verdict validates the tuple it is
  given.
- Same-uid `/proc/<pid>/fd` access to the anonymous report descriptor is a
  theoretical residual, not demonstrated.
