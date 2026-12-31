"""Python bindings for the LutaML Rust engine.

The native extension is compiled from the ``lutaml-rs`` crate (see
``ext/python``). ``validate_bundle`` and ``Record`` mirror the Ruby binding's
contract surface; ``validate_portable``, ``write_portable`` and
``PortableBundle`` load and validate portable-v2 LML/declaration documents
through the shared Rust loader; ``model_names``, ``generate_models`` and
``generate_json_codecs`` expose the Rust code generator.

The pure-LML runtime surfaces as ``load`` and ``compile``: both return a
compiled model registry of generated Python classes with ``from_json``,
``from_yaml``, ``from_toml``, ``from_xml`` and matching ``to_*`` methods that
delegate to the Rust executable codecs.

The surface is additive. Beyond the codecs, the package exposes the native LML
tooling (canonical formatter, JSON/YAML/XML transfers, JSON/YAML Schema
generation, include manifests, security bounds and hydrated instances), live
models with source spans, capability matrices with named refusal clauses,
exact lexical values, portable declarations and serialization hook slots, graph
snapshot delta-put, and the agent-contract export helpers with explicit
refusal boundaries.
"""
from typing import Optional

from ._lutaml_native import (
    ExactDecimal,
    ExactInteger,
    Graph,
    GraphError,
    LiveModel,
    LiveModelError,
    LmlCastError,
    LmlIoError,
    LmlParseError,
    LmlValidationError,
    LutamlError,
    NodeView,
    PortableBundle,
    PortableDeclaration,
    PortableFloat,
    Record,
    UnsupportedFeatureError,
    __version__,
    bundle_checksum,
    canonical_float,
    capabilities,
    capability_clauses,
    capability_lookup,
    capability_matrix,
    capability_refuse,
    check_feature,
    edit_refusal_clauses,
    edit_unsupported_clause,
    edit_unsupported_surfaces,
    float_wire,
    from_neutral,
    generate_json_codecs,
    generate_models,
    integer_in_range,
    is_exact_decimal,
    is_exact_integer,
    is_plan_format,
    jcs_canonical_json,
    jcs_canonical_sha256,
    lml_bounds,
    lml_canonical,
    lml_canonical_sha256,
    lml_from_json,
    lml_from_xml,
    lml_from_yaml,
    lml_to_json,
    lml_to_xml,
    lml_to_yaml,
    lml_tooling_capabilities,
    lml_tooling_capability,
    lml_tooling_refusal,
    lml_tooling_refusals,
    model_names,
    parse_float_wire,
    parse_refusal_clause,
    plan_format,
    refusal_clause,
    refusal_for,
    refuse,
    registry_detect_json,
    require_format,
    ruby_canonical_json,
    supported_formats,
    to_neutral,
    valid_hostname,
    validate_bundle,
    validate_portable,
    verify_bundle,
    write_portable,
)
from .contracts import (
    AGENT_CONTRACT_BOUNDARIES,
    AGENT_CONTRACT_REFUSAL_REASONS,
    ASYNCAPI_CONTRACT_CLAUSE,
    CONTRACT_IDENTITY_CLAUSE,
    DETACHED_SIGNATURE_CLAUSE,
    JSON_SCHEMA_DIALECT,
    MCP_TOOL_SCHEMA_CLAUSE,
    ODCS_CONTRACT_CLAUSE,
    OPENAPI_CONTRACT_CLAUSE,
    VALIDATION_RECEIPT_CLAUSE,
    agent_contract_boundaries,
    agent_contract_capabilities,
    agent_contract_refusal_reasons,
    asyncapi_contract,
    contract_identity,
    json_schema,
    mcp_tool_schema,
    odcs_contract,
    openapi_contract,
    schema_digest,
    schema_value,
    sign_bundle,
    validation_receipt,
    verify_contract_identity,
    verify_receipt,
    verify_signature,
    yaml_schema,
)
from ._lml import (
    LmlAttributeMetadata,
    LmlClassMetadata,
    LmlCompiledModel,
    LmlEnumMetadata,
    LmlMappingMetadata,
    LmlMetadata,
    LmlModel,
    LmlNamespaceMetadata,
    compile,
    load,
)

# Convenience aliases matching the Ruby LML entry points.
LmlError = LutamlError
CompiledModel = LmlCompiledModel
LoadedModel = LmlCompiledModel


def canonical_form(format: str, text: str) -> str:
    """Canonical form for XML (C14N 1.1), JSON (RFC 8785 JCS), or YAML."""
    from ._lutaml_native import canonical_form as _canonical_form

    return _canonical_form(format, text)


def canonical_digest(format: str, text: str) -> str:
    """Lowercase SHA-256 digest of the canonical form."""
    from ._lutaml_native import canonical_digest as _canonical_digest

    return _canonical_digest(format, text)


def canonical_equivalent(
    format: str, first: str, second: str, profile: Optional[str] = None
) -> bool:
    """Canonical equivalence under the default or a named canon profile."""
    from ._lutaml_native import canonical_equivalent as _canonical_equivalent

    return _canonical_equivalent(format, first, second, profile)


def canonical_diff(
    format: str, first: str, second: str, profile: Optional[str] = None
) -> str:
    """Structured canon diff as a JSON object."""
    from ._lutaml_native import canonical_diff as _canonical_diff

    return _canonical_diff(format, first, second, profile)


def grammar_values(artifact_json: str, format: str, entry: str, input: str) -> str:
    """Parse a grammar-lens input with a sealed PARG artifact JSON envelope."""
    from ._lutaml_native import grammar_values as _grammar_values

    return _grammar_values(artifact_json, format, entry, input)


def grammar_values_with_bounds(
    artifact_json: str,
    format: str,
    entry: str,
    input: str,
    bounds_json: str,
) -> str:
    """Parse a grammar-lens input with explicit security bounds JSON."""
    from ._lutaml_native import (
        grammar_values_with_bounds as _grammar_values_with_bounds,
    )

    return _grammar_values_with_bounds(
        artifact_json, format, entry, input, bounds_json
    )


def grammar_render(
    artifact_json: str, format: str, entry: str, input: str, variant: str
) -> str:
    """Render a named artifact render variant from a grammar-lens input."""
    from ._lutaml_native import grammar_render as _grammar_render

    return _grammar_render(artifact_json, format, entry, input, variant)


def grammar_canonical_sha256(
    artifact_json: str, format: str, entry: str, input: str
) -> str:
    """``sha256(JCS(bound value tree))`` of a grammar-lens input."""
    from ._lutaml_native import (
        grammar_canonical_sha256 as _grammar_canonical_sha256,
    )

    return _grammar_canonical_sha256(artifact_json, format, entry, input)


def grammar_constrained_descriptor(
    artifact_json: str, entry: str, expected_identity_json: Optional[str] = None
) -> str:
    """The constrained-generation descriptor derived from a sealed PARG artifact."""
    from ._lutaml_native import (
        grammar_constrained_descriptor as _grammar_constrained_descriptor,
    )

    return _grammar_constrained_descriptor(
        artifact_json, entry, expected_identity_json
    )


def grammar_constrained_state(artifact_json: str, entry: str, prefix: str) -> str:
    """The constrained state of ``prefix`` under the artifact entry."""
    from ._lutaml_native import (
        grammar_constrained_state as _grammar_constrained_state,
    )

    return _grammar_constrained_state(artifact_json, entry, prefix)


def grammar_constrained_allowed_tokens(
    artifact_json: str, entry: str, prefix: str, vocabulary_json: str
) -> str:
    """The allowed token texts from ``vocabulary_json`` at ``prefix``."""
    from ._lutaml_native import (
        grammar_constrained_allowed_tokens as _grammar_constrained_allowed_tokens,
    )

    return _grammar_constrained_allowed_tokens(
        artifact_json, entry, prefix, vocabulary_json
    )


def grammar_constrained_generate(
    artifact_json: str, entry: str, prefix: str, vocabulary_json: str, cap: int
) -> str:
    """Deterministically generate from ``prefix`` up to ``cap`` tokens."""
    from ._lutaml_native import (
        grammar_constrained_generate as _grammar_constrained_generate,
    )

    return _grammar_constrained_generate(
        artifact_json, entry, prefix, vocabulary_json, cap
    )


__all__ = [
    "AGENT_CONTRACT_BOUNDARIES",
    "AGENT_CONTRACT_REFUSAL_REASONS",
    "ASYNCAPI_CONTRACT_CLAUSE",
    "CONTRACT_IDENTITY_CLAUSE",
    "CompiledModel",
    "DETACHED_SIGNATURE_CLAUSE",
    "ExactDecimal",
    "ExactInteger",
    "Graph",
    "GraphError",
    "JSON_SCHEMA_DIALECT",
    "LiveModel",
    "LiveModelError",
    "LmlAttributeMetadata",
    "LmlCastError",
    "LmlClassMetadata",
    "LmlCompiledModel",
    "LmlEnumMetadata",
    "LmlError",
    "LmlIoError",
    "LmlMappingMetadata",
    "LmlMetadata",
    "LmlModel",
    "LmlNamespaceMetadata",
    "LmlParseError",
    "LmlValidationError",
    "LoadedModel",
    "LutamlError",
    "MCP_TOOL_SCHEMA_CLAUSE",
    "NodeView",
    "ODCS_CONTRACT_CLAUSE",
    "OPENAPI_CONTRACT_CLAUSE",
    "PortableBundle",
    "PortableDeclaration",
    "PortableFloat",
    "Record",
    "UnsupportedFeatureError",
    "VALIDATION_RECEIPT_CLAUSE",
    "__version__",
    "agent_contract_boundaries",
    "agent_contract_capabilities",
    "agent_contract_refusal_reasons",
    "asyncapi_contract",
    "bundle_checksum",
    "canonical_diff",
    "canonical_digest",
    "canonical_equivalent",
    "canonical_float",
    "canonical_form",
    "capabilities",
    "capability_clauses",
    "capability_lookup",
    "capability_matrix",
    "capability_refuse",
    "check_feature",
    "compile",
    "contract_identity",
    "edit_refusal_clauses",
    "edit_unsupported_clause",
    "edit_unsupported_surfaces",
    "float_wire",
    "from_neutral",
    "generate_json_codecs",
    "generate_models",
    "grammar_canonical_sha256",
    "grammar_constrained_allowed_tokens",
    "grammar_constrained_descriptor",
    "grammar_constrained_generate",
    "grammar_constrained_state",
    "grammar_render",
    "grammar_values",
    "grammar_values_with_bounds",
    "integer_in_range",
    "is_exact_decimal",
    "is_exact_integer",
    "is_plan_format",
    "jcs_canonical_json",
    "jcs_canonical_sha256",
    "json_schema",
    "lml_bounds",
    "lml_canonical",
    "lml_canonical_sha256",
    "lml_from_json",
    "lml_from_xml",
    "lml_from_yaml",
    "lml_to_json",
    "lml_to_xml",
    "lml_to_yaml",
    "lml_tooling_capabilities",
    "lml_tooling_capability",
    "lml_tooling_refusal",
    "lml_tooling_refusals",
    "load",
    "mcp_tool_schema",
    "model_names",
    "odcs_contract",
    "openapi_contract",
    "parse_float_wire",
    "parse_refusal_clause",
    "plan_format",
    "refusal_clause",
    "refusal_for",
    "refuse",
    "registry_detect_json",
    "require_format",
    "ruby_canonical_json",
    "schema_digest",
    "schema_value",
    "sign_bundle",
    "supported_formats",
    "to_neutral",
    "valid_hostname",
    "validate_bundle",
    "validate_portable",
    "validation_receipt",
    "verify_bundle",
    "verify_contract_identity",
    "verify_receipt",
    "verify_signature",
    "write_portable",
    "yaml_schema",
]
