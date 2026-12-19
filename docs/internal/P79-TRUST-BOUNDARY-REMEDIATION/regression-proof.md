# P79 regression proof

Identical test file (`skills/final/scripts/engines/tests/test_p79_regressions.py`)
executed on the pre-fix P78 head `74fa784b5494e9e8ab94bbb3f0e520190539aa78`
and on the P79 remediation.

| Test | Baseline exit | After exit | Baseline failure |
|---|---:|---:|---|
| `findings_provenance_recorded` | 1 | 0 | AssertionError: None |
| `freshness_ceiling` | 1 | 0 | AssertionError: (2, {'verdict': 'NOT READY', 'exit_code': 2, 'profile': 'API', 'profile_in_catalog': True, 'profile_detection':... |
| `governance_owner_only_unavailable` | 1 | 0 | AssertionError: ('A1', []) |
| `negative_legacy_trusted_field` | 1 | 0 | AssertionError: {'gate_id': 'security', 'name': 'Security', 'status': 'PASS', 'applicability': 'mandatory', 'applicability_reas... |
| `negative_protected_root_spoof` | 1 | 0 | KeyError: 'proof_authenticated' |
| `runtime_isolation` | 1 | 0 | AssertionError: runtime isolation is not implemented |
| `toctou_report_substitution` | 1 | 0 | AssertionError: {'valid': True, 'trusted': False, 'trust_class': 'unprotected', 'reasons': [], 'run_id': '6ceef52a-e8f9-4a98-96... |
| `trust_contract_fields` | 1 | 0 | AssertionError: ('proof_integrity_valid', {'valid': True, 'trusted': False, 'trust_class': 'protected', 'reasons': ['verifier c... |

`negative_legacy_trusted_field` and `negative_protected_root_spoof` are the
independent negative tests. Their baseline failures are recorded as-is:
the baseline gate accepted a legacy trusted claim, and the baseline scan
result had no separate authenticity fields. After remediation both
attacks are blocked.
