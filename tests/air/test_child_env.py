"""XFOIL and AVL run without the API's keys (security review N2)."""
import ast
from pathlib import Path

from uyan.air.child_env import child_env

AIR = Path(__file__).resolve().parents[2] / "src/uyan/air"


def test_secrets_are_left_out(monkeypatch):
    for name in ("GEMINI_API_KEY_HEAVY", "MIRUM_ACCESS_TOKEN", "DB_PASSWORD", "client_secret"):
        monkeypatch.setenv(name, "hidden")
    monkeypatch.setenv("UYAN_XFOIL_BIN", "/opt/xfoil")
    env = child_env()
    assert "hidden" not in env.values()
    assert env["UYAN_XFOIL_BIN"] == "/opt/xfoil" and "PATH" in env


def test_every_solver_call_uses_it():
    calls = [node for name in ("airfoil.py", "avl.py")
             for node in ast.walk(ast.parse((AIR / name).read_text(encoding="utf-8")))
             if isinstance(node, ast.Call) and ast.unparse(node.func) in ("subprocess.run", "subprocess.Popen")]
    assert len(calls) == 2
    assert all(any(k.arg == "env" and ast.unparse(k.value) == "child_env()" for k in c.keywords) for c in calls)
