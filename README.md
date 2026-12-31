# lutaml Python bindings

`lutaml` packages the `lutaml-rs` crate as a Python extension module
(`lutaml._lutaml_native`) through `pyo3` and `maturin`. The wheel targets
ABI3 Python 3.9+ (`abi3-py39`).

## Surface

The compiled fixture binding mirrors the Ruby binding:

- `validate_bundle()` returns the compiled bundle identity as a dict with
  `id`, `version`, and `checksum` (and takes no runtime input).
- `Record.parse(text)` parses and validates a portable-exact-json-v1 record;
  `record.serialize()` writes it back. `from_json` and `to_json` are aliases.

The portable-v2 contract and generator surface from the Rust crate:

- `validate_portable(source, format=None)` validates JSON (default) or YAML
  portable documents and returns `{id, version, checksum}`.
- `write_portable(source, format=None)` validates and returns the pinned
  canonical JSON text.
- `PortableBundle.load(source, format=None)` returns an immutable snapshot
  with `checksum`, `canonical_json`, `id`, `version`, `roots`,
  `verify_checksum`, `write`, and `bundle_json`.
- `model_names`, `generate_models`, and `generate_json_codecs` expose the
  stable model ID/type-name map and the Rust model/JSON-codec generators.
  `bindings` accepts either a dict keyed by value-type ID or the CLI shape
  `{"types": {id: {"rust_type": ..., "codec": ...}}}`.

`import lutaml_rs` is a compatibility alias for `import lutaml`. Both packages
ship `py.typed` and `.pyi` stubs; the native functions and classes carry
docstrings. Rust parse, validation, generation, and serialization run with the
GIL released (`Python.allow_threads`).

With the optional `canon` Cargo feature (`cargo check --features canon`), the
extension also exposes the Rust-native canonical-equivalence surface:
`canonical_form(format, text)`, `canonical_digest(format, text)`,
`canonical_equivalent(format, first, second, profile=None)`, and
`canonical_diff(format, first, second, profile=None)` (JSON comparison
object), for XML (C14N 1.1), JSON (RFC 8785 JCS), and YAML. The functions are
present on the package but raise `ImportError` when the native module was built
without the feature; `capabilities()` reports `"canonical-equivalence"` when it
is compiled in. Default builds remain unchanged.
## Pure-LML runtime

The executable LML model codecs from the Rust crate are exposed as dynamic
Python classes:

- `lutaml.compile(text)` compiles inline LML source text; `lutaml.load(input)`
  loads inline text, a single `.lml`/`.lutaml` file (resolving `require` and
  `include` relative to the file), or a directory of `.lml`/`.lutaml` files.
  Both return a `LmlCompiledModel` mapping class names to generated classes
  (also accessible as attributes, e.g. `model.Item`).
- Generated classes inherit from `lutaml.LmlModel` and carry `attributes`,
  `attribute_names`, `metadata` (including definitions, defaults, collections,
  cardinalities, enum values, patterns, wire names, namespaces and mappings),
  `namespace`, `mappings`, `xml_mappings`, `key_value_mappings`, `enums` and
  `defaults`.
- Each class implements `from_json`/`from_yaml`/`from_toml`/`from_xml`,
  `from_format`, `from_map` and matching instance `to_*` methods backed by the
  Rust `ModelCodec` plans; parsed fields become Python attributes (nested model
  instances become generated child classes). Instances expose `to_dict`,
  `validate` and equality/repr helpers.
- Errors map to native `LutamlError` subclasses: `LmlParseError`,
  `LmlValidationError`, `LmlCastError` and `LmlIoError` (all `ValueError`s).
- The compiled model registry exposes `classes`, `class_metadata`,
  `data_types`, `data_type_metadata`, `enums`, `namespaces`, `metadata`,
  `class_names`, `versions` and `name`.

## Build and test

From this directory:

```sh
cargo check
python3 run_tests.py        # cargo build + copy cdylib + pytest
python3 run_tests.py --features grammar   # also exercise the grammar surface
```

Extra arguments are forwarded to `cargo build` (for example
`--features grammar` or `--features canon`); feature-gated tests skip when the
capability is absent.

With maturin installed (`python3 -m maturin`):

```sh
python3 -m maturin build --out dist
```

`run_tests.py` copies the built cdylib into `python/lutaml/` with the
interpreter extension suffix, runs pytest with `PYTHONPATH=python`, then removes
the copied binary. Generated binaries belong under `target/` or `dist/` and are
ignored.

## Scope

The extension module and `lutaml` package are additive over `lutaml-rs`: new
plan or codec entry points are added alongside existing names without changing
these names or signatures, and capability-gated surfaces (`grammar`, `canon`)
report through `capabilities()`. Known gaps are noted in the sections below.

## Grammar lenses and constrained generation (optional `grammar` feature)

Enable the optional `grammar` feature (parsanol pipeline) to expose the
grammar-lens and grammar-constrained generation surface (rung 6; SOTA 2027):

```sh
cargo build --features grammar
# or: maturin build --features grammar
```

The functions mirror the WASM `portable_grammar_*` and Ruby `GrammarLens` /
`ConstrainedDecoder` entry points; artifact arguments are sealed PARG artifact
JSON envelopes and results are JSON text:

- `grammar_values(artifact_json, format, entry, input)` — bound value map JSON.
- `grammar_values_with_bounds(artifact_json, format, entry, input, bounds_json)`
  — as above with explicit security bounds JSON.
- `grammar_render(artifact_json, format, entry, input, variant)` — rendered text.
- `grammar_canonical_sha256(artifact_json, format, entry, input)` —
  `sha256(JCS(bound value tree))`.
- `grammar_constrained_descriptor(artifact_json, entry, expected_identity_json=None)`
  — the constrained-generation descriptor (refuses a stale identity pin).
- `grammar_constrained_state(artifact_json, entry, prefix)` — completion state
  and allowed next characters/terminals.
- `grammar_constrained_allowed_tokens(artifact_json, entry, prefix, vocabulary_json)`.
- `grammar_constrained_generate(artifact_json, entry, prefix, vocabulary_json, cap)`
  — greedy constrained generation (`{"text", "tokens", "complete"}`).

`capabilities()` reports `"grammar"` when the feature is compiled in; the
constrained descriptor/state/allowed-token results match the shared golden
fixture `tests/fixtures/grammar/constrained_states.json` (pinned in the Rust,
Ruby, WASM and Python suites).


## Live instance graph bindings

`lutaml.Graph` and `lutaml.NodeView` are thin host views over
`lutaml_rs::graph::InstanceGraph` (the same names are re-exported by
`lutaml_rs`):

- `Graph(schema)` / `Graph.from_schema(schema)` / `Graph.from_snapshot(text)`
  accept a JSON-compatible mapping or JSON text for the schema/snapshot wire.
- `graph.execute_json(request)` runs the shared `GraphRequest` JSON protocol
  and returns the response envelope JSON string. `graph.apply(operation)` runs
  one operation object directly.
- Direct methods mirror the kernel operations (`create`, `get_attribute`,
  `set_attribute`, `remove_attribute`, `clear_attribute`, `insert`,
  `get_entry`, `set_entry`, `remove_entry`, `move_entry`, `attach_child`,
  `remove_child`, `move_child`, `clear_children`, `link`, `unlink`,
  `clear_links`, `add_residue`, `clear_residue`, `clear_node`, `remove_node`,
  `set_root`, path methods, `dirty`, `clear_dirty`, `mutation_log`).
- Attribute selectors may be an attribute id string or the wire selector map
  (`{"by":"id",...}`, `{"by":"key",...}`, `{"by":"name",...}`). Values accept
  native Python values, `NodeView` handles, or tagged input maps
  (`{"kind":"value"|"node"|"collection"|"null",...}`).
- `NodeView` handle views expose `handle`/`node_id`, `model_id`, `name`,
  `namespace_prefix`, `attribute`, `set_attribute`, collection/entry methods,
  `children`, `links`, `residue`, and `compile_path`.
- Failures raise `GraphError` (a `LutamlError`/`ValueError` subclass) with
  `code`, `node`, `attribute`, and `path` attributes; `execute_json` returns
  structured error envelopes instead.
- `to_neutral` / `from_neutral` convert Python values to and from the neutral
  value map representation.

`ext/python/tests/test_graph.py` replays the shared
`tests/fixtures/graph/binding_sequence.json` fixture through both
`execute_json` and the direct methods and asserts the exact responses and
snapshot matched by the Rust, Ruby, and Node-WASM tests.

Remaining gap: path lenses address attributes and collection entries only;
children and links are reached through their address/method forms rather than
dotted path syntax.
The executable codec surface covers classes, inheritance, data types, enums,
namespaces, XML and key-value mappings, defaults, collections and scalar
validation. Keyed `map_key`/`map_value` key-value mappings and non-XML
key-value `value_map` rules remain unimplemented in the shared Rust runtime.

## LML runtime tooling: schemas, transfers, includes, bounds, and instances

`LmlCompiledModel` (returned by `lutaml.compile` and `lutaml.load`) exposes the
full native LML document runtime in addition to the executable codecs:

- `model.to_lml()` renders the canonical LML form; `model.to_json()`,
  `model.to_yaml()`, `model.to_xml(prefix=None)` and
  `model.to_format(format)` emit the document transfers. The module-level
  helpers `lutaml.lml_canonical`, `lutaml.lml_to_json`, `lutaml.lml_from_json`,
  `lutaml.lml_to_yaml`, `lutaml.lml_from_yaml`, `lutaml.lml_to_xml`,
  `lutaml.lml_from_xml` and `lutaml.lml_canonical_sha256` operate on LML text
  directly.
- `model.to_json_schema(root=None, id=None, title=None, description=None,
  pretty=False)`, `model.to_yaml_schema(...)` and `model.schema_value(...)`
  generate JSON Schema (draft 2020-12) and YAML Schema output matching the Ruby
  generator, including root inference, `values { ... }` anonymous enums, and
  `$defs` recursion. Unsupported schema constructs refuse by clause
  (`schema/unsupported_enum_from_table`, `schema/unsupported_default_value`).
- `model.include_manifest()` returns the deterministic per-file
  `[{"path", "sha256"}]` manifest in depth-first read order and
  `model.verify_include_manifest()` re-reads and verifies every file.
- `model.hydrate(name)`, `model.instances()` and `model.instance_names()`
  expose hydrated document instances with their typed attribute views.
- `lutaml.lml_bounds()` returns the default grammar security bounds;
  `lutaml.compile(text, bounds={...})` applies them at parse time and
  `model.validate_bounds(bounds)` validates a loaded document graph.
  Exceeded bounds raise `LmlParseError` with `kind="security"`, the
  `security/LML-S0n` code, and a span. `model.grammar_bounds(name)` reports the
  effective bounds of a named grammar declaration.

## Live models

`lutaml.LiveModel.from_lml(source)` mirrors `lutaml_rs::lml::live::LiveModel`:
a graph-backed live instance model with incremental source updates and
source-offset spans.

- `live.source()`, `live.put()`/`live.to_lml()` read the incrementally
  maintained and canonical LML text.
- `live.instances()`, `live.instance_info(node)`, `live.root`,
  `live.node_ids()`, `live.node_for_path(path)`, and the span accessors
  `node_span(node)`, `value_span(node, attr)`, `statement_span(node, attr)`
  and `attribute_name_span(node, attr)` (each returning `{start_offset,
  end_offset, start_line, start_column, end_line, end_column}`) expose live
  state and positions.
- Mutations go through `live.apply(operation)` (the same `{"op": ...}` wire
  map as `Graph.apply`) or the convenience methods `set_attribute`,
  `remove_attribute`, `clear_attribute`, `get_attribute`, `set_path`,
  `get_path`, `remove_path` and `clear_path`.
- `live.validate()` returns diagnostic maps (`code`, `severity`, `message`,
  `span`, `path`, `remedy`). Failed or unsupported operations raise
  `LiveModelError` carrying the same fields plus `unsupported_shape`; shapes
  outside attribute/collection-entry edits refuse with
  `live/unsupported_shape` and leave the model, graph and source unchanged.
- `live.graph_snapshot()` / `live.graph_snapshot_json()` emit the live graph
  snapshot.

## Capability matrices, named refusals, and structured errors

- `lutaml.capability_matrix()` returns the model/format/execution capability
  matrices; `lutaml.capability_lookup(query)`, `lutaml.refusal_clause(query)`,
  `lutaml.refusal_for(query)` and `lutaml.capability_clauses()` expose the
  entries and the stable named refusal catalogue.
- `lutaml.check_feature(feature)`, `lutaml.require_format(name)` and
  `lutaml.plan_format(name)` return the entry or raise
  `UnsupportedFeatureError` (a `LutamlError`/`ValueError` subclass) with
  `feature`, `clause` and `detail` attributes. Refused surfaces include model
  evolution (`model.evolution`), runtime registers
  (`model.runtime-register`), Liquid, custom methods, value maps, and
  unsupported formats (`format.rdf`, `format.unsupported`, ...).
- `lutaml.supported_formats()` and `lutaml.is_plan_format(name)` describe the
  compiled plan formats (`xml`, `json`, `yaml`, `toml`, `hash`).
- `lutaml.edit_refusal_clauses()`, `lutaml.edit_unsupported_surfaces()` and
  `lutaml.edit_unsupported_clause(surface)` expose the editing/path/delta
  refusal clauses (`edit.delta_*`, `edit.residue_move_unsupported`,
  `edit.path_filter_unsupported`, `edit.path_patch_wire_unsupported`,
  `edit.host_delta_put_unsupported`).
- `lutaml.lml_tooling_capabilities()`, `lutaml.lml_tooling_refusals()`,
  `lutaml.lml_tooling_capability(id)` and `lutaml.lml_tooling_refusal(id)`
  expose the LML tooling probe. The crate's compile-time probe still lists
  `binding.python.lml_tooling` as unavailable because the probe lives in
  `lutaml-rs`; this package now exposes the corresponding schema, include
  manifest, transfer and live-model APIs.
- `lutaml.refuse(feature, clause, detail)` raises `UnsupportedFeatureError`
  with the named clause; `lutaml.capability_refuse(feature, detail)` returns
  the structured refusal record or `None`.
- Native exceptions carry structured attributes: `LutamlError` from contract
  errors exposes `reason`, `model_id`, `attribute`, `format`, `rule`,
  `location`, `klass`, `detail` and `clause`; LML errors expose `kind`,
  `code`, `detail`, `line`, `column` and `span`; graph errors keep `code`,
  `message`, `node`, `attribute` and `path`.

## Exact values

`lutaml_rs::values` is bound without a floating-point bridge:

- `lutaml.ExactDecimal` validates plain-decimal lexical forms (`1.50`, `.5`,
  `5.`, `+1`), keeps the authored lexical form (`value`), renders the
  canonical spelling (`canonical()`), and exposes exact `numerator` /
  `denominator` integers and `from_rational(numerator, denominator)`
  (non-terminating rationals such as `1/3` are refused).
- `lutaml.ExactInteger` keeps arbitrary-size integer spellings and exposes
  `integer` as a Python `int`.
- `lutaml.PortableFloat`, `lutaml.float_wire(value)` and
  `lutaml.parse_float_wire(text)` implement the Ruby-compatible shortest
  round-trip float wire spelling; NaN and infinities are refused.
- `lutaml.is_exact_decimal`, `lutaml.is_exact_integer`,
  `lutaml.integer_in_range`, `lutaml.canonical_float` and
  `lutaml.valid_hostname` expose the shared lexical predicates.

## Portable declarations, hooks, and canonical verification

- `lutaml.PortableDeclaration.load(source, format=None)` (and `load_json`,
  `load_with_bindings`) wraps `lutaml_rs::portable::PortableDeclaration` and
  exposes `checksum`, `canonical_json`, `roots`, `model_ids`, `source()`,
  `bundle_json()`, `verify_materialization(bindings=None)`,
  `plan_graph(format)` / `plan_graph_json(format)` for the key-value formats,
  and the serialization hook seam: `serialization_hooks(model_id)`,
  `all_hooks()`, and `custom_serialization(model_id, name)` which refuses
  unimplemented declared hook slots with `reason="CustomSerialization"` naming
  the slot. Trusted `default_bindings` / `polymorphic_bindings` tables are
  validated with the same refusal gates as Ruby.
- `lutaml.jcs_canonical_json(text)` / `lutaml.jcs_canonical_sha256(text)`
  implement RFC 8785 canonical JSON; `lutaml.ruby_canonical_json(value)` and
  `lutaml.bundle_checksum(value)` implement the bundle canonical spelling and
  semantic checksum (excluding `provenance`).
- `lutaml.verify_bundle(source, expected_checksum=None, format=None)` verifies
  a portable bundle or v1 document, optionally checks an expected checksum,
  and reports whether the supplied JSON is already canonical
  (`is_canonical_json`). Checksum mismatches carry
  `reason="ChecksumMismatch"`.
- `lutaml.Graph.delta_put(previous)` and `graph.delta_put_json(previous)`
  expose `InstanceGraph::delta_put`; refusals carry the named clause
  (`edit.delta_schema_changed`, `edit.delta_unsupported`).

## Agent-contract export helpers and explicit boundaries

`lutaml.contracts` (re-exported from `lutaml`) provides:

- `lutaml.json_schema(source, root=None, ...)`, `lutaml.yaml_schema(...)` and
  `lutaml.schema_value(...)` export schema contracts from a compiled model,
  LML source text or path. `lutaml.schema_digest(schema)` returns the JCS
  SHA-256 of the schema text as a content digest; it is not a shared contract
  identity and the schema output carries no `x-lutaml-contract` annotation.
- The shared contract layer (contract identities, MCP tool schemas, ODCS v3.2
  contracts, detached signatures, and validation receipts) is Ruby-only and
  has no implementation in `lutaml-rs` 0.1.8. Python neither mints nor
  verifies identities, and the helpers `mcp_tool_schema`, `odcs_contract`,
  `contract_identity`, `verify_contract_identity`, `sign_bundle`,
  `verify_signature`, `validation_receipt`, `verify_receipt`,
  `openapi_contract` and `asyncapi_contract` refuse by name with stable
  clauses (`agent/mcp_tool_schema_unsupported`,
  `agent/odcs_contract_unsupported`, `agent/openapi_unsupported`,
  `agent/asyncapi_unsupported`, `agent/contract_identity_unsupported`,
  `agent/detached_signature_unsupported`,
  `agent/validation_receipt_unsupported`). No partial contract is emitted.
- `lutaml.agent_contract_capabilities()`, `lutaml.agent_contract_boundaries()`
  and `lutaml.agent_contract_refusal_reasons()` list the supported and refused
  agent-contract surfaces and the shared contract layer's unsupported-construct
  reason codes.

## Typing, packaging, and examples

Both `lutaml` and `lutaml_rs` ship `py.typed`, `.pyi` stubs covering every
public name in `__all__`, and the native stub `_lutaml_native.pyi`.
`tests/test_packaging.py` checks metadata, stub syntax, and public-name
coverage. `tests/test_examples.py` runs the recipes under `examples/`:
`xml_json_yaml_workflow.py`, `live_editing.py`, `agent_contract.py`, and
`pydantic_interop.py` (which skips its Pydantic steps when Pydantic is not
installed).

## Known boundaries

- MCP tool schemas, ODCS v3.2, OpenAPI 3.1, AsyncAPI, contract identities,
  detached signature envelopes, and validation receipts are not implemented in
  `lutaml-rs` 0.1.8; the Python helpers refuse with the named clauses above
  and do not claim contract-identity parity with the Ruby contract layer.
  Canonical bundle verification is available through `verify_bundle` and
  `bundle_checksum`.
- LinkML and Ruby-side Pydantic import/export bridges (`Lutaml::Lml::LinkMl` /
  `Lutaml::Lml::Pydantic`) are Ruby-only with no `lutaml-rs` API to bind;
  `examples/pydantic_interop.py` builds Pydantic models locally from compiled
  LML metadata instead.
- XML and TOML portable codec generators (`PortableDeclaration::
  generate_xml_codecs` / `generate_toml_codecs`) are gated on `lutaml-rs`
  features not enabled by this binding; `generate_models` and
  `generate_json_codecs` remain available.
- LML document `to_xml`/`from_xml` transfers and live models are exposed, but
  JSON/YAML transfer positions remain unpositioned (named
  `live/transfer_spans_unpositioned` by the crate).
- `model.evolution`, `model.runtime-register`, path filters, and other refused
  model/format features refuse by clause through `capability_matrix()` and
  `check_feature()`.

## Ecosystem and compatibility

- [lutaml-rs](https://github.com/lutaml/lutaml-rs) — Rust engine powering the
  Python extension and its parity inventory.
- [lutaml](https://github.com/lutaml/lutaml) — Ruby runtime and the LutaML
  modelling guides (`docs/runtime-matrix.adoc` tracks cross-runtime support).
- [lutaml-ts](https://github.com/lutaml/lutaml-ts) — TypeScript/Node package.
- [lutaml.org](https://www.lutaml.org) — project website and guides.

Python wheels target ABI3 Python 3.9+ and are published for the platform matrix
in `.github/workflows/release.yml`.
