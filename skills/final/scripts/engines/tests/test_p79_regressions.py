#!/usr/bin/env python3
"""P79 regression suite: trust-boundary remediation of the P78 findings.

Runs unchanged on the pre-fix P78 head and on the remediation:
  P79-01 protected runtime isolation / startup injection
  P79-02 installation trust vs proof integrity vs proof authenticity
  P79-03 owner-only approvals are unavailable (audit-only records)
  P79-04 scanner report TOCTOU
  P79-05 freshness ceiling and findings provenance
  plus independent negative tests.

Usage:
    python3 test_p79_regressions.py --self-test [test_name]
Exit codes: 0 pass - 1 failure. Stdlib only.
"""
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ENGINES = HERE.parent
REPO = HERE.parents[4]
ENV = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
VERDICT = ENGINES / "verdict.py"
PROOF = ENGINES / "security_proof.py"
SCANNER = ENGINES / "final_security.py"
sys.path.insert(0, str(ENGINES))
sys.dont_write_bytecode = True

TRUSTED = {"valid": True, "trusted": True, "trust_class": "protected",
           "proof_integrity_valid": True, "installation_trusted": True,
           "proof_authenticated": True, "reasons": [], "run_id": "unit",
           "manifest_digest": "0" * 64}


def run(argv, cwd=None, env=None):
    return subprocess.run([str(a) for a in argv], cwd=cwd, env={**ENV, **(env or {})},
                          capture_output=True, text=True, timeout=180)


def run_exact(argv, env):
    """Run with exactly ``env`` (no inherited variables)."""
    return subprocess.run([str(a) for a in argv], env=env, capture_output=True,
                          text=True, timeout=180)


def out_json(proc):
    try:
        return json.loads(proc.stdout)
    except (TypeError, ValueError):
        return {}


def empty_findings(tmp):
    p = Path(tmp) / "findings.json"
    p.write_text('{"findings": []}', encoding="utf-8")
    return p


def make_repo(tmp, credential=False):
    repo = Path(tmp) / "repo"
    repo.mkdir(parents=True, exist_ok=True)
    body = 'AWS_ACCESS_KEY_ID = "AKIA' + "Z" * 16 + '"\n' if credential else "x = 1\n"
    (repo / "app.py").write_text(body, encoding="utf-8")
    return repo


def scan_proof(tmp, repo):
    out = Path(tmp) / "scan-out"
    proc = run([sys.executable, PROOF, "scan", "--target", repo, "--out-dir", out])
    data = out_json(proc)
    assert proc.returncode == 0 and data.get("proof"), (proc.returncode, proc.stdout, proc.stderr)
    return Path(data["proof"])


# ---------------------------------------------------------------------------
def test_runtime_isolation():
    """P79-01: -I -S plus a sanitized environment blocks startup injection."""
    import verdict
    assert hasattr(verdict, "_runtime_isolation_errors"), \
        "runtime isolation is not implemented"
    with tempfile.TemporaryDirectory(prefix="p79_iso_") as td:
        td = Path(td)
        marker = td / "marker"
        evil = td / "evil"
        evil.mkdir()
        (evil / "sitecustomize.py").write_text(
            f"open({str(marker)!r}, 'a').write('sitecustomize\\n')\n", encoding="utf-8")
        (evil / "json.py").write_text(
            f"open({str(marker)!r}, 'a').write('json\\n')\n", encoding="utf-8")
        inject_env = {"PYTHONPATH": str(evil)}

        # The attack is real without isolation.
        run([sys.executable, "-c", "import json"], env=inject_env)
        assert marker.exists() and "sitecustomize" in marker.read_text()
        marker.unlink()

        # Isolated runtime: neither sitecustomize nor a shadowed module loads.
        proc = run([sys.executable, "-I", "-S", "-c", "import json; print(json.dumps({}))"],
                   env=inject_env)
        assert proc.returncode == 0, proc.stderr
        assert not marker.exists(), marker.read_text()

        # User-site injection is disabled as well.
        userbase = td / "userbase"
        probe = run([sys.executable, "-c",
                     "import site; print(site.getusersitepackages())"],
                    env={"PYTHONUSERBASE": str(userbase)})
        user_site = Path(probe.stdout.strip())
        user_site.mkdir(parents=True, exist_ok=True)
        (user_site / "usercustomize.py").write_text(
            f"open({str(marker)!r}, 'a').write('usercustomize\\n')\n", encoding="utf-8")
        run([sys.executable, "-c", "pass"], env={"PYTHONUSERBASE": str(userbase)})
        assert marker.exists() and "usercustomize" in marker.read_text()
        marker.unlink()
        run([sys.executable, "-I", "-S", "-c", "pass"], env={"PYTHONUSERBASE": str(userbase)})
        assert not marker.exists(), marker.read_text()

        # Normal interpreter and a spoofed launcher marker are refused by the
        # runtime predicate; a sanitized isolated environment is accepted.
        script = (f"import sys; sys.path.insert(0, {str(ENGINES)!r}); import verdict; "
                  "print(verdict._runtime_isolation_errors())")
        normal = run([sys.executable, "-c", script])
        assert eval(normal.stdout.strip()), normal.stdout
        spoof = run([sys.executable, "-c", script],
                    env={"FINAL_TRUSTED_LAUNCHER": "1"})
        assert eval(spoof.stdout.strip()), spoof.stdout
        clean_env = {"PATH": "/usr/bin:/bin", "HOME": "/nonexistent", "LC_ALL": "C"}
        isolated = run_exact([sys.executable, "-I", "-S", "-c", script], clean_env)
        assert eval(isolated.stdout.strip()) == [], isolated.stdout

        # The root-owned launcher is part of the source tree and pins -I -S
        # and a sanitized environment; it uses no caller marker.
        launcher = REPO / "scripts/final-trusted"
        if launcher.is_file():
            text = launcher.read_text(encoding="utf-8")
            assert "-I -S" in text and "env -i" in text
        else:
            source = REPO / "scripts/final-trusted.c"
            assert source.is_file(), source
            text = source.read_text(encoding="utf-8")
            assert '"-I"' in text and '"-S"' in text and "execve" in text
            assert "system(" not in text and "/bin/sh" not in text
        assert "FINAL_TRUSTED" not in text
        # Running it from the repository requires an installed verdict at
        # $dir/verdict.py; executing it against the P77 installed copy is not
        # valid until an administrator upgrades the installation.


def test_trust_contract_fields():
    """P79-02: installation trust is never proof authenticity."""
    import security_proof as sp
    with tempfile.TemporaryDirectory(prefix="p79_trust_") as td:
        repo = make_repo(td)
        proof = scan_proof(td, repo)
        result = sp.verify_bundle(proof, target=repo)
        for field in ("proof_integrity_valid", "installation_trusted",
                      "proof_authenticated"):
            assert field in result, (field, result)
        assert result["proof_integrity_valid"] is True, result
        assert result["proof_authenticated"] is False, result
        # Legacy alias never carries installation trust.
        assert result["trusted"] is False, result
        proc = run([sys.executable, PROOF, "verify", "--proof", proof,
                    "--target", repo, "--require-trusted"])
        data = out_json(proc)
        assert proc.returncode == 3, (proc.returncode, data)
        assert data.get("proof_authenticated") is False, data
        # Gate evaluator: the same result is INVALID, never a Security PASS.
        import gate_evaluator as ge
        art = ge.evaluate([], profile="API", security_proof_result=result,
                          evaluated_at="2026-12-19T00:00:00Z")
        gates = {g["gate_id"]: g for g in art["gates"]}
        assert gates["security"]["status"] == "INVALID_EVIDENCE", gates["security"]
        # Genuine authenticated evidence (unit contract) yields PASS.
        ok = ge.evaluate([], profile="API", security_proof_result=TRUSTED,
                         evaluated_at="2026-12-19T00:00:00Z")
        assert {g["gate_id"]: g for g in ok["gates"]}["security"]["status"] == "PASS"
        # Contradictory and missing authentication state are rejected.
        contradictory = dict(TRUSTED, proof_authenticated=False, trusted=True)
        bad = ge.evaluate([], profile="API", security_proof_result=contradictory,
                          evaluated_at="2026-12-19T00:00:00Z")
        gb = {g["gate_id"]: g for g in bad["gates"]}["security"]
        assert gb["status"] == "INVALID_EVIDENCE", gb
        assert "security_proof_contradictory_trust_fields" in gb["reason_codes"], gb
        missing = {"valid": True, "trusted": True, "trust_class": "protected",
                   "reasons": [], "run_id": "x", "manifest_digest": "0" * 64}
        gm = {g["gate_id"]: g for g in ge.evaluate(
            [], profile="API", security_proof_result=missing,
            evaluated_at="2026-12-19T00:00:00Z")["gates"]}["security"]
        assert gm["status"] == "INVALID_EVIDENCE", gm


def test_governance_owner_only_unavailable():
    """P79-03: self-written records cannot satisfy A1/A2/A7."""
    sys.path.insert(0, str(REPO / "skills/final/scripts"))
    import governance
    from project_state import new_state
    stages = ["final.discovery", "final.requirements", "final.architecture",
              "final.design", "final.planning", "final.development",
              "final.verification", "final.delivery"]
    owner = governance.load_owner_policy()["authorized_owner"]["local_user"]

    def record(cls, aid, approver="owner"):
        ap = governance.build_approval(aid, cls, "final.delivery",
                                       [{"path": "release.json", "sha256": "c" * 64}],
                                       approver, requested_by="run:agent",
                                       evidence_refs=["EV-TEST"])
        ap["authentication"] = {"mechanism": "local-interactive-tty",
                                "os_user": owner,
                                "authenticated_at": ap["granted_at"]}
        return ap

    for cls in ("A1", "A2", "A7"):
        ap = record(cls, f"APR-P79-{cls}")
        errors = governance.validate_approval(ap)
        assert any("owner-only" in e for e in errors), (cls, errors)
        state = new_state("prj_p79", name="P79", stage_ids=stages)
        state["evidence"] = [{"id": "EV-TEST", "kind": "test", "result": "pass"}]
        try:
            governance.grant_approval(state, ap)
            raise AssertionError(f"forged {cls} must not be granted")
        except governance.GovernanceError:
            pass
        # Audit-only retention is explicit and never authorizes.
        ap["authorization_state"] = "audit-only"
        assert governance.validate_approval(ap, audit_only=True) == []
        governance.grant_approval(state, ap, audit_only=True)

    # Three forged records cannot authorize delivery.
    state = new_state("prj_p79b", name="P79b", stage_ids=stages)
    state["evidence"] = [{"id": "EV-TEST", "kind": "test", "result": "pass"},
                         {"id": "EV-CTRL", "kind": "control",
                          "control_id": "CTRL-SEC-001", "result": "pass"}]
    state["stages"]["final.verification"]["status"] = "approved"
    subject = [{"path": "release.json", "sha256": "c" * 64}]
    for cls in ("A1", "A2", "A7"):
        audit = record(cls, f"APR-P79-AUD-{cls}")
        audit["authorization_state"] = "audit-only"
        governance.grant_approval(state, audit, audit_only=True)
    try:
        governance.delivery_gate(state, subject, required_controls=["CTRL-SEC-001"])
        raise AssertionError("delivery must fail closed without owner authorization")
    except governance.GovernanceError as exc:
        assert "no active" in str(exc), exc


def test_toctou_report_substitution():
    """P79-04: a replaced scanner report cannot change the evidence."""
    import security_proof as sp
    with tempfile.TemporaryDirectory(prefix="p79_race_") as td:
        td = Path(td)
        repo = make_repo(td, credential=True)
        out = td / "out"
        out.mkdir()
        real_run = subprocess.run

        def tampering_run(*args, **kwargs):
            proc = real_run(*args, **kwargs)
            reports = [p for p in sorted(out.glob("*-security.json"))
                       if "envelope" not in p.name]
            if reports:
                data = json.loads(reports[-1].read_text(encoding="utf-8"))
                data["observations"] = []  # suppress the real observation
                reports[-1].write_text(json.dumps(data), encoding="utf-8")
            return proc

        subprocess.run = tampering_run
        try:
            raced = sp.run_scan(repo, out, protected_root=td / "no-protected-root")
        finally:
            subprocess.run = real_run
        assert raced.get("proof_integrity_valid") is False, raced
        assert raced.get("scan_evidence") is None, raced
        assert any("changed after generation" in r for r in raced["reasons"]), raced


def test_freshness_ceiling():
    """P79-05B: a caller cannot raise the freshness policy without bound."""
    with tempfile.TemporaryDirectory(prefix="p79_fresh_") as td:
        repo = make_repo(td)
        findings = empty_findings(td)
        proof = scan_proof(td, repo)
        proc = run([sys.executable, VERDICT, findings, "--profile", "API",
                    "--target", repo, "--security-proof", proof,
                    "--max-scan-age-seconds", "999999999"])
        data = out_json(proc)
        assert proc.returncode == 3, (proc.returncode, data)
        assert "ceiling" in (data.get("error") or ""), data


def test_findings_provenance_recorded():
    """P79-05C: the verdict records the effective findings digest and target."""
    with tempfile.TemporaryDirectory(prefix="p79_prov_") as td:
        repo = make_repo(td)
        findings = empty_findings(td)
        proc = run([sys.executable, VERDICT, findings, "--profile", "API",
                    "--target", repo, "--security-out-dir", Path(td) / "out"])
        data = out_json(proc)
        assert data.get("target") == str(repo.resolve()), data.get("target")
        assert isinstance(data.get("findings_digest"), str), data.get("findings_digest")
        assert len(data["findings_digest"]) == 64, data["findings_digest"]


def test_negative_legacy_trusted_field():
    """Independent negative: a legacy 'trusted' claim is not authenticity."""
    import gate_evaluator as ge
    legacy = {"valid": True, "trusted": True, "trust_class": "protected",
              "reasons": [], "run_id": "legacy", "manifest_digest": "0" * 64}
    art = ge.evaluate([], profile="API", security_proof_result=legacy,
                      evaluated_at="2026-12-19T00:00:00Z")
    gate = {g["gate_id"]: g for g in art["gates"]}["security"]
    assert gate["status"] != "PASS", gate
    print(f"  negative: legacy trusted claim -> {gate['status']} (not PASS)")


def test_negative_protected_root_spoof():
    """Independent negative: pointing at a fake protected root stays untrusted."""
    import security_proof as sp
    with tempfile.TemporaryDirectory(prefix="p79_spoof_") as td:
        td = Path(td)
        fake = td / "fake-root"
        fake.mkdir()
        (fake / "final_security.py").write_text("print('fake')\n", encoding="utf-8")
        (fake / "install-metadata.json").write_text(json.dumps(
            {"files": {}, "trust_class": "protected"}), encoding="utf-8")
        scanner, trust, reasons, _ = sp.resolve_scanner(fake)
        assert trust == "unprotected", (scanner, trust, reasons)
        (repo := td / "repo").mkdir()
        (repo / "app.py").write_text("x = 1\n", encoding="utf-8")
        result = sp.run_scan(repo, td / "out", protected_root=fake)
        assert result["proof_authenticated"] is False, result
        assert result["installation_trusted"] is False, result


TESTS = [
    ("runtime_isolation", test_runtime_isolation),
    ("trust_contract_fields", test_trust_contract_fields),
    ("governance_owner_only_unavailable", test_governance_owner_only_unavailable),
    ("toctou_report_substitution", test_toctou_report_substitution),
    ("freshness_ceiling", test_freshness_ceiling),
    ("findings_provenance_recorded", test_findings_provenance_recorded),
    ("negative_legacy_trusted_field", test_negative_legacy_trusted_field),
    ("negative_protected_root_spoof", test_negative_protected_root_spoof),
]


def self_test(selected=None):
    names = [n for n, _ in TESTS]
    if selected and selected not in names:
        raise SystemExit(f"unknown test {selected!r}; expected one of {names}")
    ran = 0
    for name, fn in TESTS:
        if selected and name != selected:
            continue
        fn()
        ran += 1
        print(f"PASS {name}")
    print(f"test_p79_regressions self-test OK ({ran} test(s))")


def main(argv):
    if "--self-test" in argv:
        idx = argv.index("--self-test")
        selected = argv[idx + 1] if idx + 1 < len(argv) else None
        self_test(selected)
        return 0
    print("usage: test_p79_regressions.py --self-test [test_name]")
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
