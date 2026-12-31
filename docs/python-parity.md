# Python runtime parity and explicit boundaries

`lutaml` binds the `lutaml-rs` crate through PyO3. This page lists the surfaces
exposed in Python, the tests that pin them, and the features that refuse by
name instead of approximating.

## Supported surfaces

| Surface | Python API | Backed by | Tests |
|---|---|---|---|
| Compiled contract identity | `validate_bundle`, `Record` | `build.rs` compiled fixture | `tests/test_lutaml.py` |
| Portable-v2 loading | `validate_portable`, `write_portable`, `PortableBundle` | `lutaml_rs::lml::Snapshot` | `tests/test_lutaml.py` |
| Portable declarations | `PortableDeclaration`, `verify_bundle`, `jcs_canonical_*`, `ruby_canonical_json`, `bundle_checksum` | `lutaml_rs::portable` | `tests/test_portable_declaration.py`, `tests/test_contracts.py` |
| Rust generators | `model_names`, `generate_models`, `generate_json_codecs` | `lutaml_rs::generator`, `lutaml_rs::codecs` | `tests/test_lutaml.py` |
| LML model runtime | `compile`, `load`, `LmlCompiledModel`, `LmlModel` codecs | `LmlRuntime`, `ModelCodec` | `tests/test_lml.py` |
| LML document tooling | `to_lml`, `to_json`/`to_yaml`/`to_xml`, `lml_*` helpers, `include_manifest`, `verify_include_manifest`, `hydrate`, `instances`, `security_bounds`, `validate_bounds` | `lutaml_rs::lml::{formatter,transfer,runtime,bounds}` | `tests/test_lml_tooling.py` |
| JSON/YAML Schema export | `to_json_schema`, `to_yaml_schema`, `schema_value`, `json_schema`, `yaml_schema`, `schema_digest` | `lutaml_rs::lml::schema` | `tests/test_lml_tooling.py`, `tests/test_contracts.py` |
| Live models | `LiveModel` with spans, `apply`, direct attribute/path edits, `validate` | `lutaml_rs::lml::live::LiveModel` | `tests/test_lml_tooling.py` |
| Execution graph | `Graph`, `NodeView`, `execute_json`, direct operations, `delta_put`/`delta_put_json` | `lutaml_rs::graph::InstanceGraph` | `tests/test_graph.py`, `tests/test_graph_delta.py` |
| Serialization hooks | `PortableDeclaration.serialization_hooks`, `all_hooks`, `custom_serialization` | `lutaml_rs::portable::bindings` | `tests/test_portable_declaration.py` |
| Exact values | `ExactDecimal`, `ExactInteger`, `PortableFloat`, `float_wire`, lexical predicates | `lutaml_rs::values` | `tests/test_values.py` |
| Capability matrices and refusals | `capability_matrix`, `capability_lookup`, `capability_clauses`, `check_feature`, `require_format`, `plan_format`, `edit_*`, `lml_tooling_*` | `lutaml_rs::capability`, `lutaml_rs::edit`, `lutaml_rs::lml::capabilities` | `tests/test_capabilities.py` |
| Canonical equivalence (optional `canon` feature) | `canonical_form`, `canonical_digest`, `canonical_equivalent`, `canonical_diff` | `lutaml_rs::canon` | `tests/test_lutaml.py` |
| Grammar lenses (optional `grammar` feature) | `grammar_*` | `lutaml_rs::grammar` | `tests/test_grammar.py` |
| Document registry detection | `registry_detect_json` | `lutaml_rs::registry::wire` | `tests/test_registry.py` |

## Refused surfaces (named clauses)

Refusals raise `LutamlError` subclasses carrying `clause`, `feature` and
`detail` attributes. Agent-facing exports that have no Rust
implementation in `lutaml-rs` 0.1.8 refuse explicitly:

| Surface | Helper | Clause |
|---|---|---|
| MCP tool schemas | `mcp_tool_schema()` | `agent/mcp_tool_schema_unsupported` |
| ODCS v3.2 contracts | `odcs_contract()` | `agent/odcs_contract_unsupported` |
| OpenAPI 3.1 contracts | `openapi_contract()` | `agent/openapi_unsupported` |
| AsyncAPI contracts | `asyncapi_contract()` | `agent/asyncapi_unsupported` |
| Contract identities | `contract_identity()`, `verify_contract_identity()` | `agent/contract_identity_unsupported` |
| Detached signatures | `sign_bundle()`, `verify_signature()` | `agent/detached_signature_unsupported` |
| Validation receipts | `validation_receipt()`, `verify_receipt()` | `agent/validation_receipt_unsupported` |

The shared contract layer is Ruby-only; Python does not mint or verify
contract identities, and `schema_digest()` is only a JCS SHA-256 content digest
of schema text. `agent_contract_refusal_reasons()` lists the shared contract
layer's unsupported-construct reason codes (`union_type`, `external_ref`,
`map_type`, `untyped_object`, `nested_array`, `composition`,
`unsupported_dialect`, `mixed_enum`, `nested_choice_schema`,
`recursive_schema`, `lambda_default`). LinkML and Ruby-side Pydantic
import/export bridges are likewise Ruby-only with no `lutaml-rs` API to bind;
the Python Pydantic recipe builds models locally from LML metadata.

Refusals forwarded from the shared capability matrices include:

- model evolution (`model.evolution`), runtime registers
  (`model.runtime-register`), Liquid (`model.liquid`), custom methods
  (`model.custom-method`), value maps (`model.value-map`), and other rows in
  `capability_matrix()`;
- unsupported formats (`format.rdf`, `format.jsonld`, `format.unsupported`,
  and the rest of `capability_clauses()`);
- editing refusals (`edit.delta_unsupported`, `edit.delta_schema_changed`,
  `edit.residue_move_unsupported`, `edit.path_filter_unsupported`,
  `edit.path_patch_wire_unsupported`, `edit.host_delta_put_unsupported`);
- LML tooling refusals (`schema/unsupported_xsd`,
  `schema/unsupported_relaxng`, `schema/unsupported_enum_from_table`,
  `live/unsupported_shape`, `live/transfer_spans_unpositioned`, ...);
- schema-generation refusals (`schema/unsupported_enum_from_table`,
  `schema/unsupported_default_value`).

## Upstream probe note

`lml_tooling_capabilities()` returns the `lutaml-rs` compile-time probe
verbatim. Its `binding.python.lml_tooling` row still reports `available:
false` because the probe table lives in the `lutaml-rs` crate; this package
exposes the corresponding schema, include-manifest, transfer and live-model
APIs and reports them through `capabilities()` (`lml-tooling`, `lml-schema`,
`lml-live`, `lml-transfer`, ...).

## Verification

Run the complete suite with:

```sh
python3 run_tests.py
python3 run_tests.py --features grammar
```

`tests/test_packaging.py` checks the `py.typed` markers, `.pyi` stub syntax,
public-name coverage and project metadata. `tests/test_examples.py` runs the
recipes in `examples/`. Benchmark numbers for the Rust engine live in the
`lutaml-rs` benchmark ledger; this package does not claim Python benchmark
figures.
