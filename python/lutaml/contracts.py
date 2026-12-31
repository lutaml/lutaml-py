"""Agent-contract export helpers and explicit verification boundaries.

JSON Schema (draft 2020-12) and YAML Schema export are backed by the native
LML schema generator. The shared contract layer (contract identities, MCP tool
schemas, OpenAPI/AsyncAPI, ODCS v3.2, detached signatures, validation receipts)
has no implementation in ``lutaml-rs`` 0.1.8; each helper below refuses by
name with a stable clause id instead of emitting a partial contract or minting
an identity Python cannot reproduce.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from . import _lutaml_native as _native
from ._lml import LmlCompiledModel, load

__all__ = [
    "AGENT_CONTRACT_BOUNDARIES",
    "AGENT_CONTRACT_REFUSAL_REASONS",
    "CONTRACT_IDENTITY_CLAUSE",
    "DETACHED_SIGNATURE_CLAUSE",
    "JSON_SCHEMA_DIALECT",
    "ASYNCAPI_CONTRACT_CLAUSE",
    "MCP_TOOL_SCHEMA_CLAUSE",
    "ODCS_CONTRACT_CLAUSE",
    "OPENAPI_CONTRACT_CLAUSE",
    "VALIDATION_RECEIPT_CLAUSE",
    "agent_contract_boundaries",
    "agent_contract_capabilities",
    "agent_contract_refusal_reasons",
    "asyncapi_contract",
    "contract_identity",
    "json_schema",
    "mcp_tool_schema",
    "odcs_contract",
    "openapi_contract",
    "schema_digest",
    "schema_value",
    "sign_bundle",
    "validation_receipt",
    "verify_contract_identity",
    "verify_receipt",
    "verify_signature",
    "yaml_schema",
]

JSON_SCHEMA_DIALECT = "https://json-schema.org/draft/2020-12/schema"

MCP_TOOL_SCHEMA_CLAUSE = "agent/mcp_tool_schema_unsupported"
ODCS_CONTRACT_CLAUSE = "agent/odcs_contract_unsupported"
OPENAPI_CONTRACT_CLAUSE = "agent/openapi_unsupported"
ASYNCAPI_CONTRACT_CLAUSE = "agent/asyncapi_unsupported"
CONTRACT_IDENTITY_CLAUSE = "agent/contract_identity_unsupported"
DETACHED_SIGNATURE_CLAUSE = "agent/detached_signature_unsupported"
VALIDATION_RECEIPT_CLAUSE = "agent/validation_receipt_unsupported"

# Unsupported-construct reasons used by the shared contract layer (Ruby
# ``Lutaml::Contract``). Python refuses contract export wholesale because the
# layer has no Rust implementation; these codes are exposed as the shared
# refusal vocabulary for callers and documentation.
AGENT_CONTRACT_REFUSAL_REASONS: tuple = (
    "union_type",
    "external_ref",
    "map_type",
    "untyped_object",
    "nested_array",
    "composition",
    "unsupported_dialect",
    "mixed_enum",
    "nested_choice_schema",
    "recursive_schema",
    "lambda_default",
)

AGENT_CONTRACT_BOUNDARIES: Dict[str, Dict[str, Any]] = {
    "json-schema-2020-12": {
        "status": "supported",
        "clause": None,
        "detail": (
            "JSON Schema draft 2020-12 generation for the declarative LML "
            "subset via lutaml_rs::lml::schema. This output carries no "
            "contract-identity annotation."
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
    "openapi-3.1": {
        "status": "refused",
        "clause": OPENAPI_CONTRACT_CLAUSE,
        "detail": (
            "OpenAPI 3.1 contract export is not implemented by lutaml-rs "
            "0.1.8; Python refuses rather than emitting a partial OpenAPI "
            "document."
        ),
    },
    "asyncapi": {
        "status": "refused",
        "clause": ASYNCAPI_CONTRACT_CLAUSE,
        "detail": (
            "AsyncAPI contract export is not implemented by lutaml-rs 0.1.8; "
            "Python refuses rather than emitting a partial AsyncAPI document."
        ),
    },
    "contract-identity": {
        "status": "refused",
        "clause": CONTRACT_IDENTITY_CLAUSE,
        "detail": (
            "The shared contract identity (format lutaml-contract-identity-1) "
            "is produced by the Ruby contract layer only; Python cannot "
            "reproduce its model fingerprint projection from lutaml-rs output "
            "and neither mints nor verifies identities."
        ),
    },
    "detached-signature": {
        "status": "refused",
        "clause": DETACHED_SIGNATURE_CLAUSE,
        "detail": (
            "Detached signature envelopes for bundles and generated artifacts "
            "are not implemented by lutaml-rs 0.1.8; Python refuses signing "
            "and signature verification."
        ),
    },
    "validation-receipt": {
        "status": "refused",
        "clause": VALIDATION_RECEIPT_CLAUSE,
        "detail": (
            "Validation receipt generation and verification have no Rust "
            "implementation in lutaml-rs 0.1.8; Python refuses receipt "
            "operations while canonical bundle checksum verification is "
            "available via verify_bundle() and bundle_checksum()."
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
    parity and is not emitted, as in the Ruby generator. The output carries no
    contract-identity annotation.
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
    """Lowercase hex ``sha256(JCS(parsed schema))`` for schema text.

    This is a content digest of the Python-visible schema output, not the
    shared ``lutaml-contract-identity-1``.
    """
    return _native.jcs_canonical_sha256(schema)


def _refuse_contract_surface(feature: str) -> Any:
    _native.refuse(
        feature,
        AGENT_CONTRACT_BOUNDARIES[feature]["clause"],
        AGENT_CONTRACT_BOUNDARIES[feature]["detail"],
    )


def mcp_tool_schema(*_args: Any, **_kwargs: Any) -> Any:
    """Refuse MCP tool-schema export by name (not in lutaml-rs 0.1.8)."""
    return _refuse_contract_surface("mcp-tool-schema")


def odcs_contract(*_args: Any, **_kwargs: Any) -> Any:
    """Refuse ODCS v3.2 contract export by name (not in lutaml-rs 0.1.8)."""
    return _refuse_contract_surface("odcs-v3.2")


def openapi_contract(*_args: Any, **_kwargs: Any) -> Any:
    """Refuse OpenAPI 3.1 contract export by name (not in lutaml-rs 0.1.8)."""
    return _refuse_contract_surface("openapi-3.1")


def asyncapi_contract(*_args: Any, **_kwargs: Any) -> Any:
    """Refuse AsyncAPI contract export by name (not in lutaml-rs 0.1.8)."""
    return _refuse_contract_surface("asyncapi")


def contract_identity(*_args: Any, **_kwargs: Any) -> Any:
    """Refuse contract-identity minting by name.

    Identities are emitted by the Ruby contract layer and cannot be
    reproduced from ``lutaml-rs`` output in Python.
    """
    return _refuse_contract_surface("contract-identity")


def verify_contract_identity(*_args: Any, **_kwargs: Any) -> Any:
    """Refuse contract-identity verification by name."""
    return _refuse_contract_surface("contract-identity")


def sign_bundle(*_args: Any, **_kwargs: Any) -> Any:
    """Refuse detached signature-envelope creation by name."""
    return _refuse_contract_surface("detached-signature")


def verify_signature(*_args: Any, **_kwargs: Any) -> Any:
    """Refuse detached signature verification by name."""
    return _refuse_contract_surface("detached-signature")


def validation_receipt(*_args: Any, **_kwargs: Any) -> Any:
    """Refuse validation-receipt generation by name."""
    return _refuse_contract_surface("validation-receipt")


def verify_receipt(*_args: Any, **_kwargs: Any) -> Any:
    """Refuse validation-receipt verification by name."""
    return _refuse_contract_surface("validation-receipt")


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


def agent_contract_refusal_reasons() -> List[str]:
    """Return the shared contract layer's unsupported-construct reason codes."""
    return list(AGENT_CONTRACT_REFUSAL_REASONS)
