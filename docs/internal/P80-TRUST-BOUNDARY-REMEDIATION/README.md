# P80 trust-boundary remediation evidence

Engineering record, not a security certification.

- Branch: `p75/security-gate-integrity`
- Pre-fix head: `7b57d46118228d10dd7dc98528043c1cd5b9ebe0`
- Repository: `dratiux/Final`, PR #17 (not merged)

## P80-01 launcher

The previous launcher was a `/bin/sh` script. `LD_PRELOAD` and `LD_AUDIT`
injected into the shell before `env -i`, and an injected constructor could
print a forged `READY TO SHIP`/`PASS` and exit 0 (reproduced in the baseline
evidence).

The replacement is `scripts/final-trusted.c`, compiled statically by the
installer (`gcc -O2 -static -s`). A static ELF has no dynamic loader, so
`LD_PRELOAD`, `LD_AUDIT`, `LD_LIBRARY_PATH` and similar variables cannot load
attacker code before `main`. It executes `/usr/bin/python3 -I -S` with an
explicit environment (`PATH`, `HOME=/nonexistent`, `LC_ALL=C`) and resolves the
verdict from `/proc/self/exe`, never from a shell or a caller marker.

## Diagnostics

- P80-02: a caller-written proof is now named as the cause of
  `UNTRUSTED_EVIDENCE` instead of claiming the verifier is outside the
  protected installation.
- P80-03: cross-target refusal includes the underlying T4 mismatch reason.

## Installed runtime

The protected installation could not be upgraded in this session (`sudo`
requires a password). The exact administrator command is:

```bash
sudo python3 scripts/install-trusted.py install --upgrade
sudo python3 scripts/install-trusted.py verify
```

Until it runs, the installed launcher remains the pre-P80 shell script and the
installed runtime is not claimed to match this source.

## Remaining limitations

- No cryptographic owner identity; a TTY is not human identity.
- Install metadata is not self-hashed; root ownership is the control.
- Same-uid `/proc/<pid>/fd` access to the scanner report descriptor is a
  theoretical residual, not demonstrated.
- Scanner matching is heuristic; zero observations is not proof of security.
- The target path is caller-selected input.
