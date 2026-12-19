# P80 regression proof

Identical test file (`skills/final/scripts/engines/tests/test_p80_regressions.py`)
executed on the pre-fix P79 head `7b57d46118228d10dd7dc98528043c1cd5b9ebe0`
and on the P80 remediation.

| Test | Baseline exit | After exit | Baseline failure |
|---|---:|---:|---|
| `cross_target_reason_surfaced` | 1 | 0 | AssertionError: {'ok': False, 'verdict': None, 'exit_code': 3, 'error': 'scanner observations require a valid security proof'} |
| `launcher_loader_injection` | 1 | 0 | AssertionError: ('shell launcher (pre-fix)', 'LD_PRELOAD', 0, '{"verdict":"READY TO SHIP","exit_code":0,"security_state":"PASS","injected":"LD_PREL... |
| `untrusted_diagnostic_names_file_proof` | 1 | 0 | AssertionError: security proof is not trusted: the proof is Class 1 but this verifier runs outside the protected installation. Diagnostic evidence ... |

The launcher test reproduces LD_PRELOAD and LD_AUDIT injection against the
shell launcher and proves the same payloads do not execute against the
static launcher. The diagnostic tests fail on the old messages and pass on
the corrected ones.
