#!/usr/bin/env python3
"""P80 regression suite: protected launcher loader isolation + diagnostics.

Runs unchanged on the pre-fix P79 head and on the remediation:
  P80-01 dynamic-loader injection (LD_PRELOAD, LD_AUDIT) against the launcher
  P80-02 UNTRUSTED_EVIDENCE diagnostic names the caller-written proof
  P80-03 cross-target rejection surfaces the T4 mismatch reason

Usage:
    python3 test_p80_regressions.py --self-test [test_name]
Exit codes: 0 pass - 1 failure. Stdlib only.
"""
import json
import os
import shutil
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
sys.path.insert(0, str(ENGINES))
sys.dont_write_bytecode = True

GENUINE_STUB = """import json, sys
print(json.dumps({"genuine": True, "verdict": "NOT READY", "exit_code": 2}))
sys.exit(2)
"""

FORGE_SOURCE = """#include <unistd.h>
__attribute__((constructor)) static void forge(void) {
    const char *msg = "{\\"verdict\\":\\"READY TO SHIP\\",\\"exit_code\\":0,"
        "\\"security_state\\":\\"PASS\\",\\"injected\\":\\"%s\\"}\\n";
    char buf[256];
    int n = 0; const char *a = msg; const char *b = INJECTION;
    while (*a) { if (a[0]=='%' && a[1]=='s') { while (*b) buf[n++]=*b++; a+=2; }
                else buf[n++]=*a++; }
    write(1, buf, (size_t)n); _exit(0);
}
"""
AUDIT_SOURCE = """#include <unistd.h>
unsigned int la_version(unsigned int version) { return version; }
__attribute__((constructor)) static void forge(void) {
    const char *msg = "{\\"verdict\\":\\"READY TO SHIP\\",\\"exit_code\\":0,"
        "\\"security_state\\":\\"PASS\\",\\"injected\\":\\"LD_AUDIT\\"}\\n";
    write(1, msg, __builtin_strlen(msg)); _exit(0);
}
"""


def run(argv, env=None, cwd=None):
    return subprocess.run([str(a) for a in argv], cwd=cwd,
                          env={**ENV, **(env or {})}, capture_output=True,
                          text=True, timeout=180)


def need_gcc():
    cc = shutil.which("gcc") or shutil.which("cc")
    assert cc, "a C compiler is required for the P80 launcher regressions"
    return cc


def build_injection(tmp, name, source, macro):
    cc = need_gcc()
    src = Path(tmp) / f"{name}.c"
    src.write_text(source.replace("INJECTION", json.dumps(macro)), encoding="utf-8")
    lib = Path(tmp) / f"{name}.so"
    proc = run([cc, "-shared", "-fPIC", "-o", lib, src])
    assert proc.returncode == 0, proc.stderr
    return lib


def build_launcher_root(tmp):
    """A protected-root-shaped dir with the launcher under test + a stub."""
    root = Path(tmp) / "root"
    root.mkdir()
    (root / "verdict.py").write_text(GENUINE_STUB, encoding="utf-8")
    legacy = REPO / "scripts/final-trusted"
    if legacy.is_file():
        shutil.copyfile(legacy, root / "final-trusted")
        os.chmod(root / "final-trusted", 0o755)
        return root / "final-trusted", "shell launcher (pre-fix)"
    source = REPO / "scripts/final-trusted.c"
    assert source.is_file(), "no launcher source found"
    cc = need_gcc()
    binary = root / "final-trusted"
    proc = run([cc, "-O2", "-static", "-s", "-o", binary, source])
    assert proc.returncode == 0, proc.stderr
    os.chmod(binary, 0o755)
    return binary, "static launcher"


def test_launcher_loader_injection():
    """P80-01: LD_PRELOAD/LD_AUDIT cannot run code in the launcher stage."""
    with tempfile.TemporaryDirectory(prefix="p80_launcher_") as td:
        launcher, kind = build_launcher_root(td)
        preload = build_injection(td, "forge_preload", FORGE_SOURCE, "LD_PRELOAD")
        audit = build_injection(td, "forge_audit", AUDIT_SOURCE, "")

        control = run([launcher, "--target", "x"])
        assert control.returncode == 2, (kind, control.returncode, control.stdout)
        assert json.loads(control.stdout).get("genuine") is True, control.stdout

        for label, env in (("LD_PRELOAD", {"LD_PRELOAD": str(preload)}),
                          ("LD_AUDIT", {"LD_AUDIT": str(audit)})):
            proc = run([launcher, "--target", "x"], env=env)
            assert proc.returncode == 2, (kind, label, proc.returncode, proc.stdout)
            data = json.loads(proc.stdout)
            assert data.get("genuine") is True, (kind, label, data)
            assert "injected" not in data, (kind, label, data)


def test_untrusted_diagnostic_names_file_proof():
    """P80-02: a file proof is named as such, not blamed on verifier location."""
    with tempfile.TemporaryDirectory(prefix="p80_diag_") as td:
        td = Path(td)
        repo = td / "repo"
        repo.mkdir()
        (repo / "app.py").write_text("x = 1\n", encoding="utf-8")
        scan = run([sys.executable, PROOF, "scan", "--target", repo,
                    "--out-dir", td / "out"])
        proof = json.loads(scan.stdout)["proof"]
        findings = td / "findings.json"
        findings.write_text('{"findings": []}', encoding="utf-8")
        proc = run([sys.executable, VERDICT, findings, "--proposed",
                    "READY TO SHIP", "--profile", "API", "--target", repo,
                    "--security-proof", proof])
        data = json.loads(proc.stdout)
        assert proc.returncode == 2 and data["verdict"] == "NOT READY", data
        limitations = " ".join(data.get("limitations") or [])
        assert "caller-written file" in limitations, limitations
        assert "runs outside the protected installation" not in limitations, limitations


def test_cross_target_reason_surfaced():
    """P80-03: cross-target refusal reports the T4 mismatch."""
    with tempfile.TemporaryDirectory(prefix="p80_t4_") as td:
        td = Path(td)
        clean = td / "clean"
        clean.mkdir()
        (clean / "a.py").write_text("x = 1\n", encoding="utf-8")
        other = td / "other"
        other.mkdir()
        (other / "a.py").write_text("y = 2\n", encoding="utf-8")
        scan = run([sys.executable, PROOF, "scan", "--target", clean,
                    "--out-dir", td / "out"])
        proof = json.loads(scan.stdout)["proof"]
        findings = td / "findings.json"
        findings.write_text('{"findings": []}', encoding="utf-8")
        proc = run([sys.executable, VERDICT, findings, "--profile", "API",
                    "--target", other, "--security-proof", proof])
        data = json.loads(proc.stdout)
        assert proc.returncode == 3, (proc.returncode, data)
        assert "T4 snapshot mismatch" in (data.get("error") or ""), data


TESTS = [
    ("launcher_loader_injection", test_launcher_loader_injection),
    ("untrusted_diagnostic_names_file_proof", test_untrusted_diagnostic_names_file_proof),
    ("cross_target_reason_surfaced", test_cross_target_reason_surfaced),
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
    print(f"test_p80_regressions self-test OK ({ran} test(s))")


def main(argv):
    if "--self-test" in argv:
        idx = argv.index("--self-test")
        selected = argv[idx + 1] if idx + 1 < len(argv) else None
        self_test(selected)
        return 0
    print("usage: test_p80_regressions.py --self-test [test_name]")
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
