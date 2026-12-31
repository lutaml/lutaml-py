"""Agent-contract export helpers and canonical verification boundaries.

JSON Schema (draft 2020-12) and YAML Schema export are backed by the native
LML schema generator. MCP tool schemas, ODCS v3.2 contracts, and validation
receipts have no implementation in ``lutaml-rs`` 0.1.8; each helper refuses by
name with a stable clause id instead of emitting a partial contract.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from . import _lutaml_native as _native
from ._lml import LmlCompiledModel, load

__all__ = [
    "AGENT_CONTRACT_BOUNDARIES",
    "JSON_SCHEMA_DIALECT",
    "MCP_TOOL_SCHEMA_CLAUSE",
    "ODCS_CONTRACT_CLAUSE",
    "VALIDATION_RECEIPT_CLAUSE",
    "agent_contract_capabilities",
    "agent_contract_boundaries",
    "json_schema",
    "json_schema_identity",
    "mcp_tool_schema",
    "odcs_contract",
    "schema_digest",
    "schema_value",
    "verify_receipt",
    "yaml_schema",
]

JSON_SCHEMA_DIALECT = "https://json-schema.org/draft/2020-12/schema"

MCP_TOOL_SCHEMA_CLAUSE = "agent/mcp_tool_schema_unsupported"
ODCS_CONTRACT_CLAUSE = "agent/odcs_contract_unsupported"
VALIDATION_RECEIPT_CLAUSE = "agent/validation_receipt_unsupported"

AGENT_CONTRACT_BOUNDARIES: Dict[str, Dict[str, Any]] = {
    "json-schema-2020-12": {
        "status": "supported",
        "clause": None,
        "detail": (
            "JSON Schema draft 2020-12 generation for the declarative LML "
            "subset via lutaml_rs::lml::schema."
        ),
    },
    "yaml-schema": {
        "status": "supported",
        "clause": None,
        "detail": (
            "YAML Schema generation structurally identical to the JSON "
            "Schema output."
        ),
    },
    "mcp-tool-schema": {
        "status": "refused",
        "clause": MCP_TOOL_SCHEMA_CLAUSE,
        "detail": (
            "MCP inputSchema/outputSchema tool definitions are not implemented "
            "by lutaml-rs 0.1.8; Python refuses rather than emitting a "
            "partial tool definition."
        ),
    },
    "odcs-v3.2": {
        "status": "refused",
        "clause": ODCS_CONTRACT_CLAUSE,
        "detail": (
            "ODCS v3.2 contract fragments are not implemented by lutaml-rs "
            "0.1.8; Python refuses rather than emitting a partial contract."
        ),
    },
    "validation-receipt": {
        "status": "refused",
        "clause": VALIDATION_RECEIPT_CLAUSE,
        "detail": (
            "Validation receipt verification has no receipt format in "
            "lutaml-rs 0.1.8; Python refuses receipt verification by name "
            "while canonical bundle checksum verification is available via "
            "verify_bundle() and bundle_checksum()."
        ),
    },
}


def _compiled(source: Any) -> LmlCompiledModel:
    if isinstance(source, LmlCompiledModel):
        return source
    if not isinstance(source, (str, bytes)) and not hasattr(source, "__fspath__"):
        raise TypeError(
            "source must be a compiled model, LML source text, or a path"
        )
    return load(source)


def json_schema(
    source: Any,
    root: Optional[str] = None,
    id: Optional[str] = None,
    title: Optional[str] = None,
    description: Optional[str] = None,
    pretty: bool = False,
) -> str:
    """Generate a JSON Schema (draft 2020-12) for an LML model.

    ``source`` is an :class:`LmlCompiledModel`, LML source text, or a path
    accepted by :func:`lutaml.load`. ``title`` is accepted for Ruby signature
    parity and is not emitted, as in the Ruby generator.
    """
    return _compiled(source).to_json_schema(
        root=root,
        id=id,
        title=title,
        description=description,
        pretty=pretty,
    )


def yaml_schema(
    source: Any,
    root: Optional[str] = None,
    id: Optional[str] = None,
    title: Optional[str] = None,
    description: Optional[str] = None,
    pretty: bool = False,
) -> str:
    """Generate a YAML Schema structurally identical to the JSON Schema."""
    return _compiled(source).to_yaml_schema(
        root=root,
        id=id,
        title=title,
        description=description,
        pretty=pretty,
    )


def schema_value(
    source: Any,
    root: Optional[str] = None,
    id: Optional[str] = None,
    title: Optional[str] = None,
    description: Optional[str] = None,
) -> Dict[str, Any]:
    """Return the generated schema as a plain Python mapping."""
    return _compiled(source).schema_value(
        root=root, id=id, title=title, description=description
    )


def schema_digest(schema: str) -> str:
    """Lowercase hex ``sha256(JCS(parsed schema))`` for a schema JSON text."""
    return _native.jcs_canonical_sha256(schema)


def json_schema_identity(
    source: Any,
    root: Optional[str] = None,
    id: Optional[str] = None,
    title: Optional[str] = None,
    description: Optional[str] = None,
    pretty: bool = False,
) -> Dict[str, Any]:
    """Return the JSON Schema together with deterministic identity fields.

    The identity binds the generated schema digest, the model's canonical
    JSON transfer digest, and the generator version, so a consumer can pin an
    exact contract.
    """
    model = _compiled(source)
    schema = model.to_json_schema(
        root=root,
        id=id,
        title=title,
        description=description,
        pretty=pretty,
    )
    return {
        "profile": "json-schema-2020-12",
        "dialect": JSON_SCHEMA_DIALECT,
        "schema": schema,
        "schema_sha256": schema_digest(schema),
        "model_sha256": _native.lml_canonical_sha256(model.to_lml()),
        "generator_version": _native.__version__,
    }


def mcp_tool_schema(*_args: Any, **_kwargs: Any) -> Any:
    """Refuse MCP tool-schema export by name (not in lutaml-rs 0.1.8)."""
    _native.refuse(
        "mcp-tool-schema",
        MCP_TOOL_SCHEMA_CLAUSE,
        AGENT_CONTRACT_BOUNDARIES["mcp-tool-schema"]["detail"],
    )


def odcs_contract(*_args: Any, **_kwargs: Any) -> Any:
    """Refuse ODCS v3.2 contract export by name (not in lutaml-rs 0.1.8)."""
    _native.refuse(
        "odcs-v3.2",
        ODCS_CONTRACT_CLAUSE,
        AGENT_CONTRACT_BOUNDARIES["odcs-v3.2"]["detail"],
    )


def verify_receipt(*_args: Any, **_kwargs: Any) -> Any:
    """Refuse validation-receipt verification by name (no receipt format)."""
    _native.refuse(
        "validation-receipt",
        VALIDATION_RECEIPT_CLAUSE,
        AGENT_CONTRACT_BOUNDARIES["validation-receipt"]["detail"],
    )


def agent_contract_capabilities() -> List[Dict[str, Any]]:
    """Return the agent-contract capability records with explicit refusals."""
    return [
        {"id": key, **value}
        for key, value in AGENT_CONTRACT_BOUNDARIES.items()
    ]


def agent_contract_boundaries() -> Dict[str, str]:
    """Return the refused agent-contract boundary clause ids by surface."""
    return {
        key: entry["clause"]
        for key, entry in AGENT_CONTRACT_BOUNDARIES.items()
        if entry["status"] == "refused"
    }
