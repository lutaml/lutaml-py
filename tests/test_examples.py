import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def run_example(name: str) -> str:
    env = os.environ.copy()
    env["PYTHONPATH"] = os.pathsep.join(
        [str(ROOT / "python"), env.get("PYTHONPATH", "")]
    ).rstrip(os.pathsep)
    result = subprocess.run(
        [sys.executable, str(ROOT / "examples" / name)],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert result.returncode == 0, result.stderr
    return result.stdout


def test_xml_json_yaml_workflow_example():
    output = run_example("xml_json_yaml_workflow.py")
    assert "JSON Schema $ref: #/$defs/Catalog" in output
    assert "Schema digest:" in output


def test_live_editing_example():
    output = run_example("live_editing.py")
    assert "live/unsupported_shape" in output
    assert "Saint-Étienne" in output


def test_agent_contract_example():
    output = run_example("agent_contract.py")
    assert "agent/mcp_tool_schema_unsupported" in output
    assert "agent/odcs_contract_unsupported" in output
    assert "agent/openapi_unsupported" in output
    assert "agent/asyncapi_unsupported" in output
    assert "agent/contract_identity_unsupported" in output
    assert "agent/detached_signature_unsupported" in output
    assert "agent/validation_receipt_unsupported" in output
    assert "model.evolution refused: model.evolution" in output


def test_pydantic_interop_example():
    output = run_example("pydantic_interop.py")
    assert "pydantic is not installed" in output or "LML JSON:" in output
