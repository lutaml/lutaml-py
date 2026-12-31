from typing import Any, Dict, List, Mapping, Optional, Tuple

from ._lutaml_native import (
    ExactDecimal as ExactDecimal,
    ExactInteger as ExactInteger,
    Graph as Graph,
    GraphError as GraphError,
    LiveModel as LiveModel,
    LiveModelError as LiveModelError,
    LmlCastError as LmlCastError,
    LmlIoError as LmlIoError,
    LmlParseError as LmlParseError,
    LmlValidationError as LmlValidationError,
    LutamlError as LutamlError,
    NodeView as NodeView,
    PortableBundle as PortableBundle,
    PortableDeclaration as PortableDeclaration,
    PortableFloat as PortableFloat,
    Record as Record,
    UnsupportedFeatureError as UnsupportedFeatureError,
    __version__ as __version__,
    bundle_checksum as bundle_checksum,
    canonical_float as canonical_float,
    capabilities as capabilities,
    capability_clauses as capability_clauses,
    capability_lookup as capability_lookup,
    capability_matrix as capability_matrix,
    capability_refuse as capability_refuse,
    check_feature as check_feature,
    edit_refusal_clauses as edit_refusal_clauses,
    edit_unsupported_clause as edit_unsupported_clause,
    edit_unsupported_surfaces as edit_unsupported_surfaces,
    float_wire as float_wire,
    from_neutral as from_neutral,
    generate_json_codecs as generate_json_codecs,
    generate_models as generate_models,
    integer_in_range as integer_in_range,
    is_exact_decimal as is_exact_decimal,
    is_exact_integer as is_exact_integer,
    is_plan_format as is_plan_format,
    jcs_canonical_json as jcs_canonical_json,
    jcs_canonical_sha256 as jcs_canonical_sha256,
    lml_bounds as lml_bounds,
    lml_canonical as lml_canonical,
    lml_canonical_sha256 as lml_canonical_sha256,
    lml_from_json as lml_from_json,
    lml_from_xml as lml_from_xml,
    lml_from_yaml as lml_from_yaml,
    lml_to_json as lml_to_json,
    lml_to_xml as lml_to_xml,
    lml_to_yaml as lml_to_yaml,
    lml_tooling_capabilities as lml_tooling_capabilities,
    lml_tooling_capability as lml_tooling_capability,
    lml_tooling_refusal as lml_tooling_refusal,
    lml_tooling_refusals as lml_tooling_refusals,
    model_names as model_names,
    parse_float_wire as parse_float_wire,
    parse_refusal_clause as parse_refusal_clause,
    plan_format as plan_format,
    refusal_clause as refusal_clause,
    refusal_for as refusal_for,
    refuse as refuse,
    registry_detect_json as registry_detect_json,
    require_format as require_format,
    ruby_canonical_json as ruby_canonical_json,
    supported_formats as supported_formats,
    to_neutral as to_neutral,
    valid_hostname as valid_hostname,
    validate_bundle as validate_bundle,
    validate_portable as validate_portable,
    verify_bundle as verify_bundle,
    write_portable as write_portable,
)

def canonical_form(format: str, text: str) -> str: ...
def canonical_digest(format: str, text: str) -> str: ...
def canonical_equivalent(
    format: str, first: str, second: str, profile: Optional[str] = None
) -> bool: ...
def canonical_diff(
    format: str, first: str, second: str, profile: Optional[str] = None
) -> str: ...

AGENT_CONTRACT_BOUNDARIES: Dict[str, Dict[str, Any]]
AGENT_CONTRACT_REFUSAL_REASONS: tuple[str, ...]
ASYNCAPI_CONTRACT_CLAUSE: str
CONTRACT_IDENTITY_CLAUSE: str
DETACHED_SIGNATURE_CLAUSE: str
JSON_SCHEMA_DIALECT: str
MCP_TOOL_SCHEMA_CLAUSE: str
ODCS_CONTRACT_CLAUSE: str
OPENAPI_CONTRACT_CLAUSE: str
VALIDATION_RECEIPT_CLAUSE: str

def agent_contract_boundaries() -> Dict[str, str]: ...
def agent_contract_capabilities() -> List[Dict[str, Any]]: ...
def agent_contract_refusal_reasons() -> List[str]: ...
def asyncapi_contract(*args: Any, **kwargs: Any) -> Any: ...
def contract_identity(*args: Any, **kwargs: Any) -> Any: ...
def json_schema(
    source: Any,
    root: Optional[str] = None,
    id: Optional[str] = None,
    title: Optional[str] = None,
    description: Optional[str] = None,
    pretty: bool = False,
) -> str: ...
def mcp_tool_schema(*args: Any, **kwargs: Any) -> Any: ...
def odcs_contract(*args: Any, **kwargs: Any) -> Any: ...
def openapi_contract(*args: Any, **kwargs: Any) -> Any: ...
def schema_digest(schema: str) -> str: ...
def schema_value(
    source: Any,
    root: Optional[str] = None,
    id: Optional[str] = None,
    title: Optional[str] = None,
    description: Optional[str] = None,
) -> Dict[str, Any]: ...
def sign_bundle(*args: Any, **kwargs: Any) -> Any: ...
def validation_receipt(*args: Any, **kwargs: Any) -> Any: ...
def verify_contract_identity(*args: Any, **kwargs: Any) -> Any: ...
def verify_receipt(*args: Any, **kwargs: Any) -> Any: ...
def verify_signature(*args: Any, **kwargs: Any) -> Any: ...
def yaml_schema(
    source: Any,
    root: Optional[str] = None,
    id: Optional[str] = None,
    title: Optional[str] = None,
    description: Optional[str] = None,
    pretty: bool = False,
) -> str: ...

def grammar_values(artifact_json: str, format: str, entry: str, input: str) -> str: ...
def grammar_values_with_bounds(
    artifact_json: str,
    format: str,
    entry: str,
    input: str,
    bounds_json: str,
) -> str: ...
def grammar_render(
    artifact_json: str,
    format: str,
    entry: str,
    input: str,
    variant: str,
) -> str: ...
def grammar_canonical_sha256(
    artifact_json: str, format: str, entry: str, input: str
) -> str: ...
def grammar_constrained_descriptor(
    artifact_json: str, entry: str, expected_identity_json: Optional[str] = None
) -> str: ...
def grammar_constrained_state(artifact_json: str, entry: str, prefix: str) -> str: ...
def grammar_constrained_allowed_tokens(
    artifact_json: str, entry: str, prefix: str, vocabulary_json: str
) -> str: ...
def grammar_constrained_generate(
    artifact_json: str,
    entry: str,
    prefix: str,
    vocabulary_json: str,
    cap: int,
) -> str: ...

class LmlMetadata(Mapping[str, Any]):
    def __getattr__(self, name: str) -> Any: ...
    def to_dict(self) -> Dict[str, Any]: ...

class LmlAttributeMetadata(LmlMetadata): ...
class LmlClassMetadata(LmlMetadata): ...
class LmlEnumMetadata(LmlMetadata): ...
class LmlNamespaceMetadata(LmlMetadata): ...
class LmlMappingMetadata(LmlMetadata): ...

class LmlModel:
    __lml_name__: str
    __lml_metadata__: LmlClassMetadata
    attributes: Dict[str, LmlAttributeMetadata]
    attribute_names: Tuple[str, ...]
    metadata: LmlClassMetadata
    namespace: Optional[LmlNamespaceMetadata]
    mappings: Dict[str, List[LmlMappingMetadata]]
    xml_mappings: List[LmlMappingMetadata]
    key_value_mappings: List[LmlMappingMetadata]
    enums: Dict[str, LmlEnumMetadata]
    defaults: Dict[str, Any]
    def __init__(self, *args: Any, **kwargs: Any) -> None: ...
    @classmethod
    def from_json(cls, text: str) -> LmlModel: ...
    @classmethod
    def from_yaml(cls, text: str) -> LmlModel: ...
    @classmethod
    def from_toml(cls, text: str) -> LmlModel: ...
    @classmethod
    def from_xml(cls, text: str) -> LmlModel: ...
    @classmethod
    def from_format(cls, format: str, text: str) -> LmlModel: ...
    @classmethod
    def from_map(cls, mapping: Mapping[str, Any]) -> LmlModel: ...
    @classmethod
    def from_dict(cls, mapping: Mapping[str, Any]) -> LmlModel: ...
    @classmethod
    def from_hash(cls, mapping: Mapping[str, Any]) -> LmlModel: ...
    def to_json(self) -> str: ...
    def to_yaml(self) -> str: ...
    def to_toml(self) -> str: ...
    def to_xml(self) -> str: ...
    def to_format(self, format: str) -> str: ...
    def validate(self) -> None: ...
    def to_dict(self) -> Dict[str, Any]: ...
    def to_map(self) -> Dict[str, Any]: ...
    def to_hash(self) -> Dict[str, Any]: ...

class LmlCompiledModel(Mapping[str, type]):
    name: Optional[str]
    versions: Dict[str, str]
    classes: Dict[str, type]
    class_metadata: Dict[str, LmlClassMetadata]
    data_types: Dict[str, type]
    data_type_metadata: Dict[str, LmlClassMetadata]
    class_names: List[str]
    names: List[str]
    enums: Dict[str, LmlEnumMetadata]
    namespaces: Dict[str, LmlNamespaceMetadata]
    grammars: List[LmlMetadata]
    security_bounds: Dict[str, int]
    metadata: LmlMetadata
    @property
    def source_path(self) -> Optional[str]: ...
    def get_class(self, name: str) -> type: ...
    def codec(self, name: str) -> Any: ...
    def __getattr__(self, name: str) -> Any: ...
    def to_lml(self) -> str: ...
    def to_json(self) -> str: ...
    def to_yaml(self) -> str: ...
    def to_xml(self, prefix: Optional[str] = None) -> str: ...
    def to_format(self, format: str) -> str: ...
    def include_manifest(self) -> List[Dict[str, str]]: ...
    def verify_include_manifest(self) -> None: ...
    def to_json_schema(
        self,
        root: Optional[str] = None,
        id: Optional[str] = None,
        title: Optional[str] = None,
        description: Optional[str] = None,
        pretty: bool = False,
    ) -> str: ...
    def to_yaml_schema(
        self,
        root: Optional[str] = None,
        id: Optional[str] = None,
        title: Optional[str] = None,
        description: Optional[str] = None,
        pretty: bool = False,
    ) -> str: ...
    def schema_value(
        self,
        root: Optional[str] = None,
        id: Optional[str] = None,
        title: Optional[str] = None,
        description: Optional[str] = None,
    ) -> Dict[str, Any]: ...
    def hydrate(self, name: str) -> Optional[Dict[str, Any]]: ...
    def instances(self) -> List[Dict[str, Any]]: ...
    def instance_names(self) -> List[str]: ...
    def validate_bounds(self, bounds: Mapping[str, int]) -> None: ...
    def grammar_bounds(self, name: str) -> Optional[Dict[str, int]]: ...

LmlError = LutamlError
CompiledModel = LmlCompiledModel
LoadedModel = LmlCompiledModel

def compile(
    text: str, bounds: Optional[Mapping[str, int]] = None
) -> LmlCompiledModel: ...
def load(
    input: Any, bounds: Optional[Mapping[str, int]] = None
) -> LmlCompiledModel: ...

__all__: list[str]
