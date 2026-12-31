//! Capability matrices, named refusal clauses, and LML tooling probes.
//!
//! Mirrors `lutaml_rs::capability`, `lutaml_rs::lml::capabilities`, and the
//! `wasi`/Ruby host-facing probes: every entry is declarative data and every
//! unsupported feature refuses with a stable clause id instead of silently
//! approximating.

use lutaml_rs::capability::{self, CapabilityEntry, NamedRefusal};
use lutaml_rs::lml::capabilities as lml_capabilities;
use pyo3::prelude::*;

use crate::graph::serde_to_py;

/// Build the structured `UnsupportedFeatureError` carrying the feature name,
/// stable clause id, and detail line.
pub(crate) fn unsupported_feature_error(
    py: Python<'_>,
    feature: &str,
    clause: &str,
    detail: &str,
) -> PyErr {
    let message = format!("refused clause {clause}: {detail}");
    let error = crate::UnsupportedFeatureError::new_err(message);
    let value = error.value_bound(py);
    let _ = value.setattr("feature", feature);
    let _ = value.setattr("clause", clause);
    let _ = value.setattr("detail", detail);
    error
}

pub(crate) fn named_refusal_error(py: Python<'_>, refusal: &NamedRefusal) -> PyErr {
    unsupported_feature_error(py, &refusal.feature, refusal.clause_id(), &refusal.detail)
}

fn entry_to_py(py: Python<'_>, entry: &CapabilityEntry) -> PyResult<Py<PyAny>> {
    serde_to_py(py, entry)
}

/// The model, format, and execution capability matrices as nested lists of
/// entry maps (`id`, `area`, `title`, `status`, `clause`, `evidence`, `scope`,
/// `aliases`).
#[pyfunction]
fn capability_matrix(py: Python<'_>) -> PyResult<Py<PyAny>> {
    let dict = pyo3::types::PyDict::new_bound(py);
    dict.set_item("model", serde_to_py(py, capability::model_capabilities())?)?;
    dict.set_item(
        "format",
        serde_to_py(py, capability::format_capabilities())?,
    )?;
    dict.set_item(
        "execution",
        serde_to_py(py, capability::execution_capabilities())?,
    )?;
    Ok(dict.into_any().unbind())
}

/// Look up one capability entry by id, alias, or refusal clause id.
#[pyfunction]
fn capability_lookup(py: Python<'_>, query: &str) -> PyResult<Py<PyAny>> {
    match capability::lookup(query) {
        Some(entry) => Ok(entry_to_py(py, entry)?),
        None => Ok(py.None()),
    }
}

/// The registered named refusal clauses in catalogue order.
#[pyfunction]
fn capability_clauses(py: Python<'_>) -> PyResult<Py<PyAny>> {
    serde_to_py(py, capability::REFUSAL_CLAUSES)
}

/// The refusal clause attached to a capability query, if the entry is refused.
#[pyfunction]
fn refusal_clause(py: Python<'_>, query: &str) -> PyResult<Py<PyAny>> {
    match capability::refusal_clause(query) {
        Some(clause) => serde_to_py(py, clause),
        None => Ok(py.None()),
    }
}

/// Look up the refused entry for a capability query, if any.
#[pyfunction]
fn refusal_for(py: Python<'_>, query: &str) -> PyResult<Py<PyAny>> {
    match capability::refusal_for(query) {
        Some(entry) => entry_to_py(py, entry),
        None => Ok(py.None()),
    }
}

/// Recover the stable clause id carried by a `refused clause <id>: ...` detail.
#[pyfunction]
fn parse_refusal_clause(detail: &str) -> Option<String> {
    capability::parse_refusal_clause(detail).map(str::to_owned)
}

/// Return the capability entry for `feature`, or raise
/// `UnsupportedFeatureError` naming the clause when the feature is refused or
/// unknown.
#[pyfunction]
fn check_feature(py: Python<'_>, feature: &str) -> PyResult<Py<PyAny>> {
    match capability::check_feature(feature) {
        Ok(entry) => entry_to_py(py, entry),
        Err(refusal) => Err(named_refusal_error(py, &refusal)),
    }
}

/// Return the capability entry for a format name, or raise
/// `UnsupportedFeatureError` with the named refusal clause.
#[pyfunction]
fn require_format(py: Python<'_>, name: &str) -> PyResult<Py<PyAny>> {
    match capability::require_format(name) {
        Ok(entry) => entry_to_py(py, entry),
        Err(refusal) => Err(named_refusal_error(py, &refusal)),
    }
}

/// Resolve a format name to its canonical plan format (`xml`, `json`, `yaml`,
/// `toml`, `hash`), refusing unknown or unsupported names by clause.
#[pyfunction]
fn plan_format(py: Python<'_>, name: &str) -> PyResult<String> {
    capability::plan_format(name)
        .map(|format| format.as_str().to_owned())
        .map_err(|refusal| named_refusal_error(py, &refusal))
}

/// The supported plan format names in stable order.
#[pyfunction]
fn supported_formats() -> Vec<&'static str> {
    capability::supported_formats().to_vec()
}

/// Whether `name` resolves to a supported plan format.
#[pyfunction]
fn is_plan_format(name: &str) -> bool {
    capability::is_plan_format(name)
}

/// Raise `UnsupportedFeatureError` for an explicitly refused feature. Used by
/// host-level surfaces (such as agent-contract exports that have no Rust
/// implementation) to refuse by name instead of approximating.
#[pyfunction]
fn refuse(py: Python<'_>, feature: &str, clause: &str, detail: &str) -> PyResult<()> {
    Err(unsupported_feature_error(py, feature, clause, detail))
}

/// Structured refusal for a capability entry, or `None` when the query is
/// supported/partial/unknown.
#[pyfunction]
fn capability_refuse(py: Python<'_>, feature: &str, detail: &str) -> PyResult<Py<PyAny>> {
    match capability::refuse(feature, detail) {
        Some(refusal) => {
            let dict = pyo3::types::PyDict::new_bound(py);
            dict.set_item("feature", refusal.feature.as_str())?;
            dict.set_item("clause", refusal.clause.id)?;
            dict.set_item("detail", refusal.detail.as_str())?;
            dict.set_item("line", refusal.line())?;
            Ok(dict.into_any().unbind())
        }
        None => Ok(py.None()),
    }
}

// ---------------------------------------------------------------------------
// Editing surface refusal clauses (paths, delta put, complement residue)
// ---------------------------------------------------------------------------

/// Named refusal clauses of the editing, path, delta-put, and complement
/// residue surfaces in stable order.
#[pyfunction]
fn edit_refusal_clauses() -> Vec<&'static str> {
    use lutaml_rs::edit::{
        DELTA_CHILD_MAP_UNSUPPORTED, DELTA_CUSTOM_METHOD_UNSUPPORTED, DELTA_SCHEMA_CHANGED,
        DELTA_UNMAPPED_UNSUPPORTED, DELTA_UNSUPPORTED, DELTA_VALUE_MAP_UNSUPPORTED,
        HOST_DELTA_PUT_UNSUPPORTED, PATH_FILTER_UNSUPPORTED, PATH_PATCH_WIRE_UNSUPPORTED,
        RESIDUE_MOVE_UNSUPPORTED, RESIDUE_NODE_REMOVAL,
    };
    vec![
        DELTA_UNSUPPORTED,
        DELTA_CUSTOM_METHOD_UNSUPPORTED,
        DELTA_VALUE_MAP_UNSUPPORTED,
        DELTA_CHILD_MAP_UNSUPPORTED,
        DELTA_UNMAPPED_UNSUPPORTED,
        DELTA_SCHEMA_CHANGED,
        RESIDUE_MOVE_UNSUPPORTED,
        RESIDUE_NODE_REMOVAL,
        PATH_FILTER_UNSUPPORTED,
        PATH_PATCH_WIRE_UNSUPPORTED,
        HOST_DELTA_PUT_UNSUPPORTED,
    ]
}

/// The named refusal clauses keyed by editing surface (`path_filter`,
/// `path_patch_wire`, `host_delta_put`).
#[pyfunction]
fn edit_unsupported_surfaces(py: Python<'_>) -> PyResult<Py<PyAny>> {
    let list = pyo3::types::PyList::empty_bound(py);
    for (surface, clause) in lutaml_rs::edit::UNSUPPORTED_SURFACES {
        let dict = pyo3::types::PyDict::new_bound(py);
        dict.set_item("surface", *surface)?;
        dict.set_item("clause", *clause)?;
        list.append(dict)?;
    }
    Ok(list.into_any().unbind())
}

/// The named refusal clause for one editing surface, or ``None``.
#[pyfunction]
fn edit_unsupported_clause(surface: &str) -> Option<String> {
    lutaml_rs::edit::unsupported_clause(surface).map(str::to_owned)
}

// ---------------------------------------------------------------------------
// LML tooling capability probe
// ---------------------------------------------------------------------------

/// Compile-time LML tooling capability probe (`lml.document_graph`,
/// `lml.schema.json`, `lml.live_models`, ...).
#[pyfunction]
fn lml_tooling_capabilities(py: Python<'_>) -> PyResult<Py<PyAny>> {
    serde_to_py(py, &lml_capabilities::tooling_capabilities())
}

/// Named refusal clauses of the LML tooling surface.
#[pyfunction]
fn lml_tooling_refusals(py: Python<'_>) -> PyResult<Py<PyAny>> {
    serde_to_py(py, &lml_capabilities::tooling_refusals())
}

/// Look up one LML tooling capability by id.
#[pyfunction]
fn lml_tooling_capability(py: Python<'_>, id: &str) -> PyResult<Py<PyAny>> {
    match lml_capabilities::capability(id) {
        Some(entry) => serde_to_py(py, &entry),
        None => Ok(py.None()),
    }
}

/// Look up one LML tooling refusal clause by id.
#[pyfunction]
fn lml_tooling_refusal(py: Python<'_>, id: &str) -> PyResult<Py<PyAny>> {
    match lml_capabilities::refusal(id) {
        Some(entry) => serde_to_py(py, &entry),
        None => Ok(py.None()),
    }
}

pub(crate) fn register(module: &Bound<'_, PyModule>) -> PyResult<()> {
    module.add_function(wrap_pyfunction!(capability_matrix, module)?)?;
    module.add_function(wrap_pyfunction!(capability_lookup, module)?)?;
    module.add_function(wrap_pyfunction!(capability_clauses, module)?)?;
    module.add_function(wrap_pyfunction!(refusal_clause, module)?)?;
    module.add_function(wrap_pyfunction!(refusal_for, module)?)?;
    module.add_function(wrap_pyfunction!(parse_refusal_clause, module)?)?;
    module.add_function(wrap_pyfunction!(check_feature, module)?)?;
    module.add_function(wrap_pyfunction!(require_format, module)?)?;
    module.add_function(wrap_pyfunction!(plan_format, module)?)?;
    module.add_function(wrap_pyfunction!(supported_formats, module)?)?;
    module.add_function(wrap_pyfunction!(is_plan_format, module)?)?;
    module.add_function(wrap_pyfunction!(refuse, module)?)?;
    module.add_function(wrap_pyfunction!(capability_refuse, module)?)?;
    module.add_function(wrap_pyfunction!(edit_refusal_clauses, module)?)?;
    module.add_function(wrap_pyfunction!(edit_unsupported_surfaces, module)?)?;
    module.add_function(wrap_pyfunction!(edit_unsupported_clause, module)?)?;
    module.add_function(wrap_pyfunction!(lml_tooling_capabilities, module)?)?;
    module.add_function(wrap_pyfunction!(lml_tooling_refusals, module)?)?;
    module.add_function(wrap_pyfunction!(lml_tooling_capability, module)?)?;
    module.add_function(wrap_pyfunction!(lml_tooling_refusal, module)?)?;
    Ok(())
}
