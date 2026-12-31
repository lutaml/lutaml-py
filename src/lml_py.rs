//! Pure-LML runtime bindings: compile LML sources into executable model
//! classes, expose compiled model metadata, and delegate JSON/YAML/TOML/XML
//! parsing and emission to the Rust `ModelCodec` plans.

use std::collections::BTreeMap;

use lutaml_rs::contracts::BuiltinType;
use lutaml_rs::lml::schema::SchemaOptions;
use lutaml_rs::lml::{
    self, CompiledAttribute, CompiledClass, CompiledDataType, CompiledEnum, CompiledModel,
    CompiledTypeRef, HydratedInstance, LmlError, LmlErrorKind, LmlMapping, LmlNamespace,
    LmlRuntime, LmlSecurityBounds, LmlSerializationMapping, ModelCodec, ModelFormat, ModelValue,
};
use pyo3::exceptions::{PyKeyError, PyTypeError, PyValueError};
use pyo3::prelude::*;
use pyo3::types::{PyBool, PyDict, PyFloat, PyInt, PyList, PyString, PyTuple};
use serde_json::{json, Map, Value};

use crate::{LmlCastError, LmlIoError, LmlParseError, LmlValidationError, LutamlError};

pub(crate) fn lml_error(py: Python<'_>, error: &LmlError) -> PyErr {
    let message = error.to_string();
    let (kind, err) = match error.kind {
        LmlErrorKind::Parse => ("parse", LmlParseError::new_err(message)),
        LmlErrorKind::Transfer => ("transfer", LmlParseError::new_err(message)),
        LmlErrorKind::Security => ("security", LmlParseError::new_err(message)),
        LmlErrorKind::Validation => ("validation", LmlValidationError::new_err(message)),
        LmlErrorKind::Cast => ("cast", LmlCastError::new_err(message)),
        LmlErrorKind::Io => ("io", LmlIoError::new_err(message)),
        LmlErrorKind::Invalid => ("invalid", LutamlError::new_err(message)),
    };
    let value = err.value_bound(py);
    let _ = value.setattr("kind", kind);
    let _ = value.setattr("code", error.code.clone());
    let _ = value.setattr("detail", error.message.as_str());
    let _ = value.setattr("line", error.line);
    let _ = value.setattr("column", error.column);
    if let Ok(span) = crate::live_py::span_to_py(py, error.span.as_ref()) {
        let _ = value.setattr("span", span);
    }
    err
}

fn bounds_from_py(
    py: Python<'_>,
    bounds: Option<&Bound<'_, PyAny>>,
) -> PyResult<Option<LmlSecurityBounds>> {
    let Some(bounds) = bounds else {
        return Ok(None);
    };
    if bounds.is_none() {
        return Ok(None);
    }
    let json = crate::graph::neutral_json_from_py(py, bounds)?;
    let value: Value = serde_json::from_str(&json)
        .map_err(|error| PyValueError::new_err(format!("invalid security bounds: {error}")))?;
    let map = value
        .as_object()
        .ok_or_else(|| PyValueError::new_err("security bounds must be a mapping"))?;
    let mut result = LmlSecurityBounds::default();
    for (key, value) in map {
        let number = value.as_u64().ok_or_else(|| {
            PyValueError::new_err(format!(
                "security bound {key:?} must be a non-negative integer"
            ))
        })?;
        let number = usize::try_from(number)
            .map_err(|_| PyValueError::new_err(format!("security bound {key:?} is too large")))?;
        if !result.set_key(key, number) {
            return Err(PyValueError::new_err(format!(
                "unknown security bound {key:?}"
            )));
        }
    }
    Ok(Some(result))
}

fn bounds_dict(py: Python<'_>, bounds: &LmlSecurityBounds) -> PyResult<Py<PyAny>> {
    let dict = PyDict::new_bound(py);
    for (key, value) in bounds.all_entries() {
        dict.set_item(key, value)?;
    }
    Ok(dict.into_any().unbind())
}

fn schema_options(
    id: Option<String>,
    title: Option<String>,
    description: Option<String>,
    pretty: bool,
) -> SchemaOptions {
    SchemaOptions {
        id,
        title,
        description,
        pretty,
    }
}

fn hydrated_instance_value(instance: &HydratedInstance) -> Value {
    let mut attributes = Map::new();
    for (name, attribute) in &instance.attributes {
        let mut entry = Map::new();
        if let Some(value) = &attribute.value {
            entry.insert("value".into(), value.as_value().clone());
        }
        if let Some(reference) = &attribute.reference {
            entry.insert("reference".into(), json!(reference));
        }
        if let Some(type_name) = &attribute.type_name {
            entry.insert("type".into(), json!(type_name));
        }
        entry.insert("extended".into(), json!(attribute.extended));
        if !attribute.instances.is_empty() {
            entry.insert(
                "instances".into(),
                Value::Array(
                    attribute
                        .instances
                        .iter()
                        .map(hydrated_instance_value)
                        .collect(),
                ),
            );
        }
        attributes.insert(name.clone(), Value::Object(entry));
    }
    let mut out = Map::new();
    if let Some(name) = &instance.name {
        out.insert("name".into(), json!(name));
    }
    if let Some(type_name) = &instance.type_name {
        out.insert("type".into(), json!(type_name));
    }
    if let Some(isa) = &instance.isa {
        out.insert("isa".into(), json!(isa));
    }
    if let Some(definition) = &instance.definition {
        out.insert("definition".into(), json!(definition));
    }
    out.insert("attributes".into(), Value::Object(attributes));
    if let Some(nested) = &instance.nested {
        out.insert("nested".into(), hydrated_instance_value(nested));
    }
    Value::Object(out)
}

fn parse_format(format: &str) -> PyResult<ModelFormat> {
    match format.to_ascii_lowercase().as_str() {
        "json" => Ok(ModelFormat::Json),
        "yaml" | "yml" => Ok(ModelFormat::Yaml),
        "toml" => Ok(ModelFormat::Toml),
        "xml" => Ok(ModelFormat::Xml),
        other => Err(PyValueError::new_err(format!(
            "unsupported LML format {other:?}; expected \"json\", \"yaml\", \"toml\" or \"xml\""
        ))),
    }
}

// ---------------------------------------------------------------------------
// Model metadata
// ---------------------------------------------------------------------------

fn option_string(value: &Option<String>) -> Value {
    value
        .as_ref()
        .map(|text| Value::String(text.clone()))
        .unwrap_or(Value::Null)
}

fn namespace_json(namespace: &LmlNamespace) -> Value {
    json!({
        "name": option_string(&namespace.name),
        "uri": option_string(&namespace.uri),
        "prefix": option_string(&namespace.prefix),
    })
}

struct TypeDescriptor {
    descriptor: Value,
    kind: &'static str,
    name: String,
    enum_values: Option<Vec<String>>,
}

fn describe_type(type_ref: &CompiledTypeRef, model: &CompiledModel) -> TypeDescriptor {
    match type_ref {
        CompiledTypeRef::Builtin(name) => TypeDescriptor {
            descriptor: json!({"kind": "builtin", "name": name}),
            kind: "builtin",
            name: name.clone(),
            enum_values: None,
        },
        CompiledTypeRef::Model(name) => {
            if let Some(enumeration) = model.enums.get(name) {
                let values = enumeration.values.clone();
                TypeDescriptor {
                    descriptor: json!({"kind": "enum", "name": name, "values": values.clone()}),
                    kind: "enum",
                    name: name.clone(),
                    enum_values: Some(values),
                }
            } else if model.classes.contains_key(name) || model.data_types.contains_key(name) {
                TypeDescriptor {
                    descriptor: json!({"kind": "model", "name": name}),
                    kind: "model",
                    name: name.clone(),
                    enum_values: None,
                }
            } else {
                TypeDescriptor {
                    descriptor: json!({"kind": "unknown", "name": name}),
                    kind: "unknown",
                    name: name.clone(),
                    enum_values: None,
                }
            }
        }
        CompiledTypeRef::Collection(inner) => {
            let inner = describe_type(inner, model);
            TypeDescriptor {
                descriptor: json!({"kind": "collection", "element": inner.descriptor}),
                kind: inner.kind,
                name: inner.name,
                enum_values: inner.enum_values,
            }
        }
        CompiledTypeRef::Unknown(name) => TypeDescriptor {
            descriptor: json!({"kind": "unknown", "name": name}),
            kind: "unknown",
            name: name.clone(),
            enum_values: None,
        },
    }
}

struct MappingContext<'a> {
    serialization: &'a [LmlSerializationMapping],
    wire: &'a [LmlMapping],
}

fn mapping_format_matches(format: Option<&str>, target: &str, exact: bool) -> bool {
    match format {
        Some(value) if value == target => true,
        Some("key_value") | Some("hash") if !exact => true,
        _ => false,
    }
}

fn kv_wire(context: &MappingContext<'_>, format: &str, attribute: &str) -> String {
    if let Some(mapping) = context
        .serialization
        .iter()
        .find(|mapping| mapping_format_matches(mapping.format.as_deref(), format, true))
        .or_else(|| {
            context
                .serialization
                .iter()
                .find(|mapping| mapping_format_matches(mapping.format.as_deref(), format, false))
        })
    {
        for rule in &mapping.rules {
            if rule.kind.as_deref().unwrap_or("map") == "map"
                && rule.field.as_deref() == Some(attribute)
            {
                return rule.wire.clone().unwrap_or_else(|| attribute.to_owned());
            }
        }
        return attribute.to_owned();
    }
    for entry in context.wire {
        let matches = entry
            .format
            .as_deref()
            .is_some_and(|value| value == format || value == "key_value" || value == "hash");
        if matches && entry.to.as_deref() == Some(attribute) {
            return entry.wire.clone().unwrap_or_else(|| attribute.to_owned());
        }
    }
    attribute.to_owned()
}

fn xml_wire(context: &MappingContext<'_>, attribute: &str) -> String {
    if let Some(mapping) = context
        .serialization
        .iter()
        .find(|mapping| mapping.format.as_deref() == Some("xml"))
    {
        for rule in &mapping.rules {
            let kind = rule.kind.as_deref().unwrap_or("");
            if matches!(kind, "element" | "attribute" | "content" | "value")
                && rule.field.as_deref() == Some(attribute)
            {
                return rule.wire.clone().unwrap_or_else(|| attribute.to_owned());
            }
        }
    }
    attribute.to_owned()
}

fn attribute_json(
    attribute: &CompiledAttribute,
    model: &CompiledModel,
    context: &MappingContext<'_>,
) -> Value {
    let info = describe_type(&attribute.resolved_type, model);
    let values = if attribute.values.is_empty() {
        info.enum_values.clone().unwrap_or_default()
    } else {
        attribute.values.clone()
    };
    let wire = json!({
        "json": kv_wire(context, "json", &attribute.name),
        "yaml": kv_wire(context, "yaml", &attribute.name),
        "toml": kv_wire(context, "toml", &attribute.name),
        "xml": xml_wire(context, &attribute.name),
    });
    json!({
        "name": &attribute.name,
        "type_name": option_string(&attribute.type_name),
        "base_kind": info.kind,
        "base_name": &info.name,
        "resolved_type": info.descriptor,
        "collection": attribute.collection,
        "required": attribute.required,
        "cardinality": match &attribute.cardinality {
            Some(cardinality) => json!({
                "min": option_string(&cardinality.min),
                "max": option_string(&cardinality.max),
            }),
            None => Value::Null,
        },
        "default": attribute
            .default
            .as_ref()
            .map(|literal| literal.as_value().clone())
            .unwrap_or(Value::Null),
        "has_default": attribute.default.is_some(),
        "values": values,
        "pattern": option_string(&attribute.pattern),
        "render_nil": attribute.render_nil,
        "xml_role": option_string(&attribute.xml_role),
        "definition": option_string(&attribute.definition),
        "wire": wire,
    })
}

fn attributes_json(
    attributes: &[CompiledAttribute],
    model: &CompiledModel,
    context: &MappingContext<'_>,
) -> (Value, Vec<String>) {
    let mut map = Map::new();
    let mut names = Vec::with_capacity(attributes.len());
    for attribute in attributes {
        names.push(attribute.name.clone());
        map.insert(
            attribute.name.clone(),
            attribute_json(attribute, model, context),
        );
    }
    (Value::Object(map), names)
}

fn grouped_mappings(serialization: &[LmlSerializationMapping], wire: &[LmlMapping]) -> Value {
    let mut grouped: BTreeMap<String, Vec<Value>> = BTreeMap::new();
    for mapping in serialization {
        let format = mapping.format.clone().unwrap_or_else(|| "xml".to_owned());
        let value = serde_json::to_value(mapping).unwrap_or(Value::Null);
        grouped.entry(format).or_default().push(value);
    }
    for entry in wire {
        let format = entry
            .format
            .clone()
            .unwrap_or_else(|| "key_value".to_owned());
        let value = serde_json::to_value(entry).unwrap_or(Value::Null);
        grouped.entry(format).or_default().push(value);
    }
    let mut map = Map::new();
    for (format, entries) in grouped {
        map.insert(format, Value::Array(entries));
    }
    Value::Object(map)
}

fn class_json(name: &str, class: &CompiledClass, model: &CompiledModel) -> Value {
    let context = MappingContext {
        serialization: &class.xml_mappings,
        wire: &class.key_value_mappings,
    };
    let (attributes, attribute_names) = attributes_json(&class.attributes, model, &context);
    let xml_mappings: Vec<Value> = class
        .xml_mappings
        .iter()
        .map(|mapping| serde_json::to_value(mapping).unwrap_or(Value::Null))
        .collect();
    let key_value_mappings: Vec<Value> = class
        .key_value_mappings
        .iter()
        .map(|mapping| serde_json::to_value(mapping).unwrap_or(Value::Null))
        .collect();
    let mappings = grouped_mappings(&class.xml_mappings, &class.key_value_mappings);
    let xml_mapping = class
        .xml_mappings
        .iter()
        .find(|mapping| mapping.format.as_deref() == Some("xml"));
    let element_name = xml_mapping.and_then(|mapping| mapping.element_name.clone());
    let namespace_ref = xml_mapping.and_then(|mapping| mapping.namespace_ref.clone());
    json!({
        "name": name,
        "kind": "class",
        "parent": option_string(&class.parent),
        "abstract": class.is_abstract,
        "visibility": &class.visibility,
        "definition": option_string(&class.definition),
        "comments": &class.comments,
        "namespace": class.xml_namespace.as_ref().map(namespace_json),
        "attributes": attributes,
        "attribute_names": attribute_names,
        "mappings": mappings,
        "xml_mappings": xml_mappings,
        "key_value_mappings": key_value_mappings,
        "element_name": option_string(&element_name),
        "namespace_ref": option_string(&namespace_ref),
    })
}

fn data_type_json(name: &str, data_type: &CompiledDataType, model: &CompiledModel) -> Value {
    let context = MappingContext {
        serialization: &data_type.xml_mappings,
        wire: &data_type.key_value_mappings,
    };
    let (attributes, attribute_names) = attributes_json(&data_type.attributes, model, &context);
    let xml_mappings: Vec<Value> = data_type
        .xml_mappings
        .iter()
        .map(|mapping| serde_json::to_value(mapping).unwrap_or(Value::Null))
        .collect();
    let key_value_mappings: Vec<Value> = data_type
        .key_value_mappings
        .iter()
        .map(|mapping| serde_json::to_value(mapping).unwrap_or(Value::Null))
        .collect();
    let mappings = grouped_mappings(&data_type.xml_mappings, &data_type.key_value_mappings);
    let xml_mapping = data_type
        .xml_mappings
        .iter()
        .find(|mapping| mapping.format.as_deref() == Some("xml"));
    let element_name = xml_mapping.and_then(|mapping| mapping.element_name.clone());
    let namespace_ref = xml_mapping.and_then(|mapping| mapping.namespace_ref.clone());
    json!({
        "name": name,
        "kind": "data_type",
        "parent": Value::Null,
        "abstract": false,
        "visibility": "public",
        "definition": option_string(&data_type.definition),
        "comments": Vec::<String>::new(),
        "namespace": data_type.xml_namespace.as_ref().map(namespace_json),
        "attributes": attributes,
        "attribute_names": attribute_names,
        "mappings": mappings,
        "xml_mappings": xml_mappings,
        "key_value_mappings": key_value_mappings,
        "element_name": option_string(&element_name),
        "namespace_ref": option_string(&namespace_ref),
    })
}

fn enum_json(name: &str, enumeration: &CompiledEnum, model: &CompiledModel) -> Value {
    let context = MappingContext {
        serialization: &[],
        wire: &[],
    };
    let (members, member_names) = attributes_json(&enumeration.members, model, &context);
    json!({
        "name": name,
        "kind": "enum",
        "definition": option_string(&enumeration.definition),
        "values": &enumeration.values,
        "members": members,
        "member_names": member_names,
        "member_fields": serde_json::to_value(&enumeration.member_fields).unwrap_or(Value::Null),
        "from_table_name": option_string(&enumeration.from_table_name),
        "from_table_artifact": option_string(&enumeration.from_table_artifact),
    })
}

fn bounds_json(bounds: &lutaml_rs::lml::LmlSecurityBounds) -> Value {
    let mut map = Map::new();
    for (key, value) in bounds.all_entries() {
        map.insert(key.to_string(), Value::from(value as u64));
    }
    Value::Object(map)
}

fn build_metadata(model: &CompiledModel) -> Value {
    let grammars: Vec<Value> = model
        .grammars
        .iter()
        .map(|grammar| {
            json!({
                "name": option_string(&grammar.name),
                "source": option_string(&grammar.source),
                "root": option_string(&grammar.root),
                "bounds": bounds_json(&grammar.bounds),
            })
        })
        .collect();
    let namespaces: Map<String, Value> = model
        .namespaces
        .iter()
        .map(|(name, namespace)| (name.clone(), namespace_json(namespace)))
        .collect();
    let enums: Map<String, Value> = model
        .enums
        .iter()
        .map(|(name, enumeration)| (name.clone(), enum_json(name, enumeration, model)))
        .collect();
    let classes: Map<String, Value> = model
        .classes
        .iter()
        .map(|(name, class)| (name.clone(), class_json(name, class, model)))
        .collect();
    let data_types: Map<String, Value> = model
        .data_types
        .iter()
        .filter(|(name, _)| !model.classes.contains_key(*name))
        .map(|(name, data_type)| (name.clone(), data_type_json(name, data_type, model)))
        .collect();
    let primitives: Vec<String> = model.primitives.keys().cloned().collect();
    json!({
        "name": option_string(&model.name),
        "versions": &model.versions,
        "namespaces": namespaces,
        "enums": enums,
        "classes": classes,
        "data_types": data_types,
        "primitives": primitives,
        "grammars": grammars,
        "security_bounds": bounds_json(&lutaml_rs::lml::LmlSecurityBounds::default()),
    })
}

// ---------------------------------------------------------------------------
// Value conversions
// ---------------------------------------------------------------------------

fn number_to_py(py: Python<'_>, number: &str) -> Py<PyAny> {
    if let Ok(integer) = number.parse::<i64>() {
        return integer.into_py(py);
    }
    if let Ok(float) = number.parse::<f64>() {
        if float.is_finite() {
            return float.into_py(py);
        }
    }
    number.to_owned().into_py(py)
}

fn text_to_py(py: Python<'_>, builtin: &BuiltinType, value: &str) -> Py<PyAny> {
    match builtin {
        BuiltinType::Integer | BuiltinType::PositiveInteger | BuiltinType::NonNegativeInteger => {
            match value.parse::<i64>() {
                Ok(integer) => integer.into_py(py),
                Err(_) => value.to_owned().into_py(py),
            }
        }
        BuiltinType::Float => match value.parse::<f64>() {
            Ok(float) if float.is_finite() => float.into_py(py),
            _ => value.to_owned().into_py(py),
        },
        BuiltinType::Decimal | BuiltinType::Rational => {
            if let Ok(integer) = value.parse::<i64>() {
                integer.into_py(py)
            } else if let Ok(float) = value.parse::<f64>() {
                if float.is_finite() {
                    float.into_py(py)
                } else {
                    value.to_owned().into_py(py)
                }
            } else {
                value.to_owned().into_py(py)
            }
        }
        BuiltinType::Boolean => match value.to_ascii_lowercase().as_str() {
            "true" | "1" => true.into_py(py),
            "false" | "0" => false.into_py(py),
            _ => value.to_owned().into_py(py),
        },
        _ => value.to_owned().into_py(py),
    }
}

fn model_value_to_py(py: Python<'_>, value: &ModelValue) -> PyResult<Py<PyAny>> {
    match value {
        ModelValue::Null => Ok(py.None()),
        ModelValue::Bool(flag) => Ok((*flag).into_py(py)),
        ModelValue::Text { builtin, value } => Ok(text_to_py(py, builtin, value)),
        ModelValue::Number(number) => Ok(number_to_py(py, number)),
        ModelValue::List(items) => {
            let list = PyList::empty_bound(py);
            for item in items {
                list.append(model_value_to_py(py, item)?)?;
            }
            Ok(list.into_any().unbind())
        }
        ModelValue::Map(map) => {
            let dict = PyDict::new_bound(py);
            for (key, item) in map {
                dict.set_item(key, model_value_to_py(py, item)?)?;
            }
            Ok(dict.into_any().unbind())
        }
        ModelValue::Instance(instance) => {
            let nested = Py::new(
                py,
                PyLmlInstance {
                    instance: instance.clone(),
                },
            )?;
            Ok(nested.into_py(py))
        }
    }
}

fn model_instance_to_map(instance: &lutaml_rs::lml::ModelInstance) -> BTreeMap<String, ModelValue> {
    instance.fields().clone()
}

fn py_to_model_value(obj: &Bound<'_, PyAny>) -> PyResult<ModelValue> {
    if obj.is_none() {
        return Ok(ModelValue::Null);
    }
    if let Ok(flag) = obj.downcast::<PyBool>() {
        return Ok(ModelValue::Bool(flag.is_true()));
    }
    if obj.downcast::<PyInt>().is_ok() {
        if let Ok(integer) = obj.extract::<i64>() {
            return Ok(ModelValue::Number(integer.to_string()));
        }
        let text: String = obj.str()?.extract()?;
        return Ok(ModelValue::Number(text));
    }
    if let Ok(float) = obj.downcast::<PyFloat>() {
        let value: f64 = float.extract()?;
        return Ok(ModelValue::Number(lutaml_rs::values::float_wire(value)));
    }
    if let Ok(text) = obj.downcast::<PyString>() {
        let value: String = text.extract()?;
        return Ok(ModelValue::string(value));
    }
    if let Ok(list) = obj.downcast::<PyList>() {
        let mut items = Vec::new();
        for item in list.iter() {
            items.push(py_to_model_value(&item)?);
        }
        return Ok(ModelValue::List(items));
    }
    if let Ok(tuple) = obj.downcast::<PyTuple>() {
        let mut items = Vec::new();
        for item in tuple.iter() {
            items.push(py_to_model_value(&item)?);
        }
        return Ok(ModelValue::List(items));
    }
    if let Ok(dict) = obj.downcast::<PyDict>() {
        let mut map = BTreeMap::new();
        for (key, value) in dict.iter() {
            let key: String = key
                .extract()
                .map_err(|_| PyTypeError::new_err("model attribute names must be strings"))?;
            map.insert(key, py_to_model_value(&value)?);
        }
        return Ok(ModelValue::Map(map));
    }
    if let Ok(instance) = obj.downcast::<PyLmlInstance>() {
        return Ok(ModelValue::Instance(instance.borrow().instance.clone()));
    }
    Err(PyTypeError::new_err(format!(
        "unsupported model attribute value type {}",
        obj.get_type().name()?
    )))
}

fn py_fields_to_map(fields: &Bound<'_, PyAny>) -> PyResult<BTreeMap<String, ModelValue>> {
    if let Ok(instance) = fields.downcast::<PyLmlInstance>() {
        return Ok(model_instance_to_map(&instance.borrow().instance));
    }
    let dict = fields
        .downcast::<PyDict>()
        .map_err(|_| PyTypeError::new_err("model fields must be a dict"))?;
    let mut map = BTreeMap::new();
    for (key, value) in dict.iter() {
        let name: String = key
            .extract()
            .map_err(|_| PyTypeError::new_err("model attribute names must be strings"))?;
        map.insert(name, py_to_model_value(&value)?);
    }
    Ok(map)
}

// ---------------------------------------------------------------------------
// PyO3 classes
// ---------------------------------------------------------------------------

/// A hydrated LML model instance returned by the compiled codecs.
#[pyclass(name = "LmlInstance", module = "lutaml._lutaml_native")]
#[derive(Clone)]
pub(crate) struct PyLmlInstance {
    instance: lutaml_rs::lml::ModelInstance,
}

#[pymethods]
impl PyLmlInstance {
    #[getter]
    fn class_name(&self) -> &str {
        self.instance.class_name()
    }

    fn field_names(&self) -> Vec<String> {
        self.instance.fields().keys().cloned().collect()
    }

    fn fields(&self, py: Python<'_>) -> PyResult<Py<PyAny>> {
        let dict = PyDict::new_bound(py);
        for (name, value) in self.instance.fields() {
            dict.set_item(name, model_value_to_py(py, value)?)?;
        }
        Ok(dict.into_any().unbind())
    }

    fn to_map(&self, py: Python<'_>) -> PyResult<Py<PyAny>> {
        self.fields(py)
    }

    fn get(&self, py: Python<'_>, name: &str) -> PyResult<Py<PyAny>> {
        match self.instance.get(name) {
            Some(value) => model_value_to_py(py, value),
            None => Ok(py.None()),
        }
    }

    fn __repr__(&self) -> String {
        format!(
            "<lutaml.LmlInstance {} fields={}>",
            self.instance.class_name(),
            self.instance.fields().len()
        )
    }
}

/// An executable codec for one named LML model class.
#[pyclass(name = "LmlCodec", module = "lutaml._lutaml_native")]
#[derive(Clone)]
pub(crate) struct PyLmlCodec {
    codec: ModelCodec,
}

impl PyLmlCodec {
    fn parse(&self, py: Python<'_>, format: &str, input: String) -> PyResult<PyLmlInstance> {
        let format = parse_format(format)?;
        let codec = self.codec.clone();
        let instance = py
            .allow_threads(move || codec.from_format(format, &input))
            .map_err(|error| lml_error(py, &error))?;
        Ok(PyLmlInstance { instance })
    }

    fn emit(&self, py: Python<'_>, format: &str, fields: &Bound<'_, PyAny>) -> PyResult<String> {
        let format = parse_format(format)?;
        let map = py_fields_to_map(fields)?;
        let codec = self.codec.clone();
        py.allow_threads(move || {
            let instance = codec.from_map(&map)?;
            codec.to_format(format, &instance)
        })
        .map_err(|error| lml_error(py, &error))
    }

    fn instance_from_fields(
        &self,
        py: Python<'_>,
        fields: &Bound<'_, PyAny>,
    ) -> PyResult<PyLmlInstance> {
        let map = py_fields_to_map(fields)?;
        let codec = self.codec.clone();
        let instance = py
            .allow_threads(move || codec.from_map(&map))
            .map_err(|error| lml_error(py, &error))?;
        Ok(PyLmlInstance { instance })
    }

    fn validate_fields(&self, py: Python<'_>, fields: &Bound<'_, PyAny>) -> PyResult<()> {
        let map = py_fields_to_map(fields)?;
        let codec = self.codec.clone();
        py.allow_threads(move || {
            let instance = codec.from_map(&map)?;
            codec.validate(&instance)
        })
        .map_err(|error| lml_error(py, &error))
    }
}

#[pymethods]
#[allow(clippy::wrong_self_convention)]
impl PyLmlCodec {
    #[getter]
    fn class_name(&self) -> &str {
        self.codec.class_name()
    }

    fn attribute_names(&self) -> Vec<String> {
        self.codec.attribute_names()
    }

    /// Effective security bounds of this executable codec.
    #[getter]
    fn bounds(&self, py: Python<'_>) -> PyResult<Py<PyAny>> {
        bounds_dict(py, self.codec.bounds())
    }

    /// Return a copy of this codec with explicit security bounds
    /// (``{"max_input_bytes": N, ...}``).
    fn with_bounds(&self, py: Python<'_>, bounds: &Bound<'_, PyAny>) -> PyResult<Self> {
        let bounds = bounds_from_py(py, Some(bounds))?
            .ok_or_else(|| PyValueError::new_err("bounds must be a mapping"))?;
        Ok(Self {
            codec: self.codec.clone().with_bounds(bounds),
        })
    }

    fn attribute(&self, py: Python<'_>, name: &str) -> PyResult<Option<Py<PyAny>>> {
        let Some(attribute) = self.codec.attribute(name) else {
            return Ok(None);
        };
        let dict = PyDict::new_bound(py);
        dict.set_item("name", attribute.name)?;
        dict.set_item("type_name", attribute.type_name)?;
        dict.set_item("collection", attribute.collection)?;
        dict.set_item("required", attribute.required)?;
        dict.set_item("values", attribute.values)?;
        dict.set_item("pattern", attribute.pattern)?;
        dict.set_item("render_nil", attribute.render_nil)?;
        Ok(Some(dict.into_any().unbind()))
    }

    fn from_format(&self, py: Python<'_>, format: &str, input: String) -> PyResult<PyLmlInstance> {
        self.parse(py, format, input)
    }

    fn from_json(&self, py: Python<'_>, input: String) -> PyResult<PyLmlInstance> {
        self.parse(py, "json", input)
    }

    fn from_yaml(&self, py: Python<'_>, input: String) -> PyResult<PyLmlInstance> {
        self.parse(py, "yaml", input)
    }

    fn from_toml(&self, py: Python<'_>, input: String) -> PyResult<PyLmlInstance> {
        self.parse(py, "toml", input)
    }

    fn from_xml(&self, py: Python<'_>, input: String) -> PyResult<PyLmlInstance> {
        self.parse(py, "xml", input)
    }

    fn to_format(
        &self,
        py: Python<'_>,
        format: &str,
        fields: &Bound<'_, PyAny>,
    ) -> PyResult<String> {
        self.emit(py, format, fields)
    }

    fn to_json(&self, py: Python<'_>, fields: &Bound<'_, PyAny>) -> PyResult<String> {
        self.emit(py, "json", fields)
    }

    fn to_yaml(&self, py: Python<'_>, fields: &Bound<'_, PyAny>) -> PyResult<String> {
        self.emit(py, "yaml", fields)
    }

    fn to_toml(&self, py: Python<'_>, fields: &Bound<'_, PyAny>) -> PyResult<String> {
        self.emit(py, "toml", fields)
    }

    fn to_xml(&self, py: Python<'_>, fields: &Bound<'_, PyAny>) -> PyResult<String> {
        self.emit(py, "xml", fields)
    }

    fn from_map(&self, py: Python<'_>, fields: &Bound<'_, PyAny>) -> PyResult<PyLmlInstance> {
        self.instance_from_fields(py, fields)
    }

    fn validate(&self, py: Python<'_>, fields: &Bound<'_, PyAny>) -> PyResult<()> {
        self.validate_fields(py, fields)
    }
}

/// A compiled set of LML model classes with executable codecs.
#[pyclass(name = "LmlCompiled", module = "lutaml._lutaml_native")]
pub(crate) struct PyLmlCompiled {
    runtime: LmlRuntime,
    codecs: BTreeMap<String, ModelCodec>,
    metadata_json: String,
}

impl PyLmlCompiled {
    fn from_runtime(py: Python<'_>, runtime: LmlRuntime) -> PyResult<Self> {
        let codecs = runtime.codecs().map_err(|error| lml_error(py, &error))?;
        let metadata = build_metadata(runtime.model());
        let metadata_json = serde_json::to_string(&metadata)
            .map_err(|error| LutamlError::new_err(error.to_string()))?;
        Ok(Self {
            runtime,
            codecs,
            metadata_json,
        })
    }
}

#[pymethods]
impl PyLmlCompiled {
    /// Compile inline LML source text into executable model classes.
    /// ``bounds`` is an optional mapping overriding grammar security bounds.
    #[staticmethod]
    #[pyo3(signature = (source, bounds = None))]
    fn compile(
        py: Python<'_>,
        source: String,
        bounds: Option<&Bound<'_, PyAny>>,
    ) -> PyResult<Self> {
        let bounds = bounds_from_py(py, bounds)?;
        let runtime = py
            .allow_threads(move || match bounds {
                Some(bounds) => LmlRuntime::from_lml_with_bounds(&source, &bounds),
                None => LmlRuntime::from_lml(&source),
            })
            .map_err(|error| lml_error(py, &error))?;
        Self::from_runtime(py, runtime)
    }

    /// Load a `.lml`/`.lutaml` file or a directory of them.
    #[staticmethod]
    fn load_path(py: Python<'_>, path: String) -> PyResult<Self> {
        let runtime = py
            .allow_threads(move || {
                let path = std::path::PathBuf::from(path);
                if path.is_dir() {
                    LmlRuntime::from_dir(&path)
                } else {
                    LmlRuntime::from_file(&path)
                }
            })
            .map_err(|error| lml_error(py, &error))?;
        Self::from_runtime(py, runtime)
    }

    /// The source path this runtime was loaded from, if any.
    #[getter]
    fn source_path(&self) -> Option<String> {
        self.runtime.source_path().map(str::to_owned)
    }

    /// Render the canonical LML text form.
    fn to_lml(&self) -> String {
        self.runtime.to_lml()
    }

    /// Emit the document's JSON transfer.
    fn to_json(&self, py: Python<'_>) -> PyResult<String> {
        let runtime = self.runtime.clone();
        py.allow_threads(move || runtime.to_json())
            .map_err(|error| lml_error(py, &error))
    }

    /// Emit the document's YAML transfer.
    fn to_yaml(&self, py: Python<'_>) -> PyResult<String> {
        let runtime = self.runtime.clone();
        py.allow_threads(move || runtime.to_yaml())
            .map_err(|error| lml_error(py, &error))
    }

    /// Emit the document's XML transfer.
    #[pyo3(signature = (prefix = None))]
    fn to_xml(&self, py: Python<'_>, prefix: Option<&str>) -> PyResult<String> {
        let runtime = self.runtime.clone();
        let prefix = prefix.map(str::to_owned);
        py.allow_threads(move || runtime.to_xml_with_prefix(prefix.as_deref()))
            .map_err(|error| lml_error(py, &error))
    }

    /// Emit the document in ``lml``/``json``/``yaml``/``xml``.
    fn to_format(&self, py: Python<'_>, format: &str) -> PyResult<String> {
        match format.to_ascii_lowercase().as_str() {
            "lml" => Ok(self.runtime.to_lml()),
            "json" => self.to_json(py),
            "yaml" | "yml" => self.to_yaml(py),
            "xml" => self.to_xml(py, None),
            other => Err(PyValueError::new_err(format!(
                "unsupported LML document format {other:?}; expected \"lml\", \"json\", \"yaml\" or \"xml\""
            ))),
        }
    }

    /// The deterministic per-file include manifest
    /// (``[{"path", "sha256"}]``) in depth-first read order.
    fn include_manifest(&self, py: Python<'_>) -> PyResult<Py<PyAny>> {
        crate::graph::serde_to_py(py, self.runtime.include_manifest())
    }

    /// Re-read every manifest file and verify its SHA-256 digest.
    fn verify_include_manifest(&self, py: Python<'_>) -> PyResult<()> {
        for entry in self.runtime.include_manifest() {
            let bytes = std::fs::read(&entry.path).map_err(|error| {
                lml_error(
                    py,
                    &LmlError::io(format!("cannot read {}: {error}", entry.path)),
                )
            })?;
            entry
                .verify(&bytes)
                .map_err(|error| lml_error(py, &error))?;
        }
        Ok(())
    }

    /// Generate a JSON Schema (draft 2020-12) for the default or named root.
    #[pyo3(signature = (root = None, id = None, title = None, description = None, pretty = false))]
    fn to_json_schema(
        &self,
        py: Python<'_>,
        root: Option<&str>,
        id: Option<String>,
        title: Option<String>,
        description: Option<String>,
        pretty: bool,
    ) -> PyResult<String> {
        let runtime = self.runtime.clone();
        let options = schema_options(id, title, description, pretty);
        let root = root.map(str::to_owned);
        py.allow_threads(move || runtime.to_json_schema_with(root.as_deref(), &options))
            .map_err(|error| lml_error(py, &error))
    }

    /// Generate a YAML Schema for the default or named root.
    #[pyo3(signature = (root = None, id = None, title = None, description = None, pretty = false))]
    fn to_yaml_schema(
        &self,
        py: Python<'_>,
        root: Option<&str>,
        id: Option<String>,
        title: Option<String>,
        description: Option<String>,
        pretty: bool,
    ) -> PyResult<String> {
        let runtime = self.runtime.clone();
        let options = schema_options(id, title, description, pretty);
        let root = root.map(str::to_owned);
        py.allow_threads(move || runtime.to_yaml_schema_with(root.as_deref(), &options))
            .map_err(|error| lml_error(py, &error))
    }

    /// Build the schema as a Python mapping.
    #[pyo3(signature = (root = None, id = None, title = None, description = None))]
    fn schema_value(
        &self,
        py: Python<'_>,
        root: Option<&str>,
        id: Option<String>,
        title: Option<String>,
        description: Option<String>,
    ) -> PyResult<Py<PyAny>> {
        let runtime = self.runtime.clone();
        let options = schema_options(id, title, description, false);
        let root = root.map(str::to_owned);
        let value = py
            .allow_threads(move || runtime.schema_value(root.as_deref(), &options))
            .map_err(|error| lml_error(py, &error))?;
        let text = serde_json::to_string(&value)
            .map_err(|error| LutamlError::new_err(error.to_string()))?;
        crate::graph::json_text_to_py(py, &text)
    }

    /// Hydrate a named instance from the document, or ``None`` when absent.
    fn hydrate(&self, py: Python<'_>, name: &str) -> PyResult<Py<PyAny>> {
        match self.runtime.hydrate(name) {
            Some(instance) => crate::graph::serde_to_py(py, &hydrated_instance_value(&instance)),
            None => Ok(py.None()),
        }
    }

    /// Hydrate every top-level instance declared on the document.
    fn instances(&self, py: Python<'_>) -> PyResult<Py<PyAny>> {
        let runtime = self.runtime.clone();
        let hydrated = py
            .allow_threads(move || runtime.hydrate_all())
            .into_iter()
            .map(|instance| hydrated_instance_value(&instance))
            .collect();
        crate::graph::serde_to_py(py, &Value::Array(hydrated))
    }

    /// Names of the top-level instances declared on the document.
    fn instance_names(&self) -> Vec<String> {
        self.runtime
            .all_instances()
            .into_iter()
            .filter_map(|instance| instance.name.clone())
            .collect()
    }

    /// Validate this runtime's document graph against explicit security
    /// bounds (``{"max_input_bytes": N, ...}``).
    fn validate_bounds(&self, py: Python<'_>, bounds: &Bound<'_, PyAny>) -> PyResult<()> {
        let bounds = bounds_from_py(py, Some(bounds))?
            .ok_or_else(|| PyValueError::new_err("bounds must be a mapping"))?;
        self.runtime
            .validate_bounds(&bounds)
            .map_err(|error| lml_error(py, &error))
    }

    /// Effective security bounds of a named grammar declaration, if present.
    fn grammar_bounds(&self, py: Python<'_>, name: &str) -> PyResult<Py<PyAny>> {
        match self.runtime.grammar_bounds(name) {
            Some(bounds) => bounds_dict(py, bounds),
            None => Ok(py.None()),
        }
    }

    /// Canonical JSON-encoded model metadata.
    fn metadata_json(&self) -> &str {
        &self.metadata_json
    }

    /// Executable model class names (classes and data types).
    fn class_names(&self) -> Vec<String> {
        self.codecs.keys().cloned().collect()
    }

    /// Return the executable codec for one model class.
    fn codec(&self, name: &str) -> PyResult<PyLmlCodec> {
        self.codecs
            .get(name)
            .cloned()
            .map(|codec| PyLmlCodec { codec })
            .ok_or_else(|| PyKeyError::new_err(name.to_owned()))
    }

    fn __repr__(&self) -> String {
        format!("LmlCompiled(classes={:?})", self.class_names())
    }
}

/// Compile inline LML source text into a compiled model set.
#[pyfunction]
#[pyo3(signature = (source, bounds = None))]
pub(crate) fn compile_lml(
    py: Python<'_>,
    source: String,
    bounds: Option<&Bound<'_, PyAny>>,
) -> PyResult<PyLmlCompiled> {
    PyLmlCompiled::compile(py, source, bounds)
}

/// Load a `.lml`/`.lutaml` file or directory into a compiled model set.
#[pyfunction]
pub(crate) fn load_lml(py: Python<'_>, path: String) -> PyResult<PyLmlCompiled> {
    PyLmlCompiled::load_path(py, path)
}

/// Default grammar security bounds as a mapping.
#[pyfunction]
pub(crate) fn lml_bounds(py: Python<'_>) -> PyResult<Py<PyAny>> {
    bounds_dict(py, &LmlSecurityBounds::default())
}

/// Parse LML text and return the document's JSON transfer.
#[pyfunction]
pub(crate) fn lml_to_json(py: Python<'_>, input: String) -> PyResult<String> {
    py.allow_threads(move || {
        let document = lml::parse_lml(&input)?;
        lml::to_json(&document)
    })
    .map_err(|error| lml_error(py, &error))
}

/// Parse an LML JSON transfer and return its canonical LML text.
#[pyfunction]
pub(crate) fn lml_from_json(py: Python<'_>, input: String) -> PyResult<String> {
    py.allow_threads(move || {
        let document = lml::from_json(&input)?;
        Ok::<_, LmlError>(lml::format_canonical(&document))
    })
    .map_err(|error| lml_error(py, &error))
}

/// Parse LML text and return the document's YAML transfer.
#[pyfunction]
pub(crate) fn lml_to_yaml(py: Python<'_>, input: String) -> PyResult<String> {
    py.allow_threads(move || {
        let document = lml::parse_lml(&input)?;
        lml::to_yaml(&document)
    })
    .map_err(|error| lml_error(py, &error))
}

/// Parse an LML YAML transfer and return its canonical LML text.
#[pyfunction]
pub(crate) fn lml_from_yaml(py: Python<'_>, input: String) -> PyResult<String> {
    py.allow_threads(move || {
        let document = lml::from_yaml(&input)?;
        Ok::<_, LmlError>(lml::format_canonical(&document))
    })
    .map_err(|error| lml_error(py, &error))
}

/// Parse LML text and return the document's XML transfer.
#[pyfunction]
#[pyo3(signature = (input, prefix = None))]
pub(crate) fn lml_to_xml(py: Python<'_>, input: String, prefix: Option<&str>) -> PyResult<String> {
    let prefix = prefix.map(str::to_owned);
    py.allow_threads(move || {
        let document = lml::parse_lml(&input)?;
        lml::to_xml_with_prefix(&document, prefix.as_deref())
    })
    .map_err(|error| lml_error(py, &error))
}

/// Parse an LML XML transfer and return its canonical LML text.
#[pyfunction]
pub(crate) fn lml_from_xml(py: Python<'_>, input: String) -> PyResult<String> {
    py.allow_threads(move || {
        let document = lml::from_xml(&input)?;
        Ok::<_, LmlError>(lml::format_canonical(&document))
    })
    .map_err(|error| lml_error(py, &error))
}

/// Parse LML text and return its canonical formatted form.
#[pyfunction]
pub(crate) fn lml_canonical(py: Python<'_>, input: String) -> PyResult<String> {
    py.allow_threads(move || {
        let document = lml::parse_lml(&input)?;
        Ok::<_, LmlError>(lml::format_canonical(&document))
    })
    .map_err(|error| lml_error(py, &error))
}

/// Parse LML text and return the RFC 8785 sha256 of its JSON transfer tree.
#[pyfunction]
pub(crate) fn lml_canonical_sha256(py: Python<'_>, input: String) -> PyResult<String> {
    let text = py
        .allow_threads(move || {
            let document = lml::parse_lml(&input)?;
            lml::to_json(&document)
        })
        .map_err(|error| lml_error(py, &error))?;
    let value: Value = serde_json::from_str(&text)
        .map_err(|error| LutamlError::new_err(format!("invalid JSON transfer: {error}")))?;
    lutaml_rs::portable::jcs_canonical_sha256(&value)
        .ok_or_else(|| LutamlError::new_err("a non-finite float has no canonical JSON spelling"))
}
