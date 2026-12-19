# Changelog

All notable changes to Final are documented in this file.

Format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). The project uses [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.1.1] - 2026-12-19

Corrective security release for the verification, protected-execution and
owner-approval boundaries. No new product capability is added.

### Corrected

- **Verdict evidence:** scanner observations from an executed scan are merged into the finding set and cannot be suppressed by model-written findings; the `FC-SEC-9NN` namespace is reserved.
- **Protected execution:** the protected launcher is a statically linked native executable with no dynamic loader, running `/usr/bin/python3 -I -S` with a sanitized environment; direct non-isolated execution from the protected installation is refused.
- **Trust contract:** proof integrity, installation trust and proof authenticity are reported separately. A caller-written proof is never authenticated evidence; the legacy `trusted` alias means authenticity, not installation trust.
- **Owner authorization:** owner-only approvals (A1–A5, A7) cannot be authorized by a written authentication block. Records may be retained as audit-only; Delivery fails closed. No cryptographic owner identity is claimed.
- **Profiles and gates:** repository-evidence profile detection, refusal of Optional-Security profiles on inconclusive detection, and advisory gate evaluation embedded in the verdict. Security remains the only blocking gate.
- **Scanner and tooling:** `SECRET_KEY` assignments are detected; the report is delivered over an anonymous descriptor to close a report-substitution window; the multi-host installer builds resolving relative symlinks from the repository root.
- **Benchmarks:** bypass-dependent success expectations were replaced with real execution results; quarantined benchmarks no longer report verdicts or health scores without code under test.

### Compatibility

- `security_state` no longer emits `BYPASSED`.
- `--security-exception-approval` and `--scan-disposition` are refused.
- `security_proof` results expose `proof_integrity_valid`, `installation_trusted` and `proof_authenticated`.
- The protected installation exposes the root-owned `final-trusted` launcher; invoke it by path.

### Known limitations

- No cryptographic owner identity exists; a TTY is an operational gate, not human identity.
- Scanner matching is heuristic; zero observations is not proof of security.
- Protected installation requires an administrator-owned environment, and install metadata is protected by root ownership rather than a self-hash.

## [0.1.0] - Unreleased

First official release of **Final**, the AI-powered project workflow orchestrator.

### Included

- **Eight-stage lifecycle**: Discovery, Requirements, Architecture, Design, Planning, Development, Verification and Delivery, each with an independent skill, command and contract (`final.discovery` … `final.delivery`).
- **`/final` orchestrator**: intent establishment, starting-stage selection, justified skips and reopenings, one-stage-at-a-time execution, explicit approval boundaries and resumable workflows.
- **Project State** (`final.project-state/1`): versioned, digest-chained, single-writer state with atomic writes, corruption quarantine and recovery, impact analysis, stale-output invalidation and migration.
- **Governance** (`final.approval/1`): action classes A0–A7, artifact- and context-bound owner approvals, separation of duties for verification decisions, replay resistance and a fail-closed Delivery gate.
- **Deterministic engines**: engineering audit gates with a security gate, verdict and health scoring, findings validation, Security Proof with snapshot scanning, envelope replay verification, change-set review, shadow gate evaluation, release preparation and a canonical content-addressed release identity.
- **Nine skills** for the parent workflow and every stage, installable through the Skills CLI.
- **Host adapters** for OpenCode, Claude Code, Cursor, Codex CLI and Gemini CLI, with an installer that preserves user content and supports rollback and uninstall.
- **Documentation set** covering the product, lifecycle, stages, Project State, governance, verification, installation and hosts.

### Known limitations

- Deployment execution is not implemented and is always refused.
- Security scanning is heuristic; zero observations is not proof of security.
- Host support beyond OpenCode agent discovery is structural/unit validated only.
- Protected installation of the trusted verification stack requires an administrator-owned environment.
- The public Snyk audit and the skills.sh catalog reconciliation depend on external platform action.

[0.1.1]: https://github.com/dratiux/Final/releases/tag/v0.1.1
[0.1.0]: https://github.com/dratiux/Final/releases/tag/v0.1.0
