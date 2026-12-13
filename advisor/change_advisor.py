"""
Change Advisor Module for AI Data Lineage & Dependency Tracker.
Discrete Mathematics Course Project.

Provides rule-based offline ML engineering advice for pipeline changes based on
directed graph reachability, propagation depth, and downstream component types.
Optionally integrates with an LLM when LLM_API_KEY is configured.
"""

import os
import json
import urllib.request
import urllib.error

# Supported change categories (matching Final Prompt requirements & legacy aliases)
ALLOWED_CHANGE_TYPES = [
    "Schema change",
    "Data type change",
    "New or removed features",
    "New or removed feature",
    "Transformation logic change",
    "Preprocessing change",
    "Model change or retraining",
    "Model retrained",
    "API contract change",
    "Component removal",
    "Component removed or failed",
    "Data quality change",
    "Data quality issue",
    "Data drift",
    "Other custom changes"
]

# Verbatim LLM Prompts required by specification
LLM_SYSTEM_PROMPT = """You are a senior ML Engineer / MLOps lead reviewing a change in an AI data pipeline.
The pipeline is a directed graph: an edge A -> B means B depends on A.
You receive a graph-based impact analysis for ONE changed component.
Rules: base everything on the provided data; do not invent components; order
recommendations by dependency depth (upstream first); be specific to the component
type; keep it short and practical.
Respond in this exact structure:
1. Severity (Low/Medium/High/Critical) with one-line reason
2. What can silently break (per affected component, one line)
3. Action plan (ordered, numbered, each step names a component)
4. Validation checks (schema check, drift test, metric comparison vs baseline,
   API contract test, shadow/canary run)
5. Rollback plan
6. Prevention (1-2 guardrails)"""

LLM_USER_TEMPLATE = """Changed component: {name} (type: {type})
Kind of change: {change_type}
Details: {change_description}
Directly affected: {directly_affected}
Indirectly affected: {indirectly_affected}
Metrics: direct={direct_count}, indirect={indirect_count},
affected={affected_percentage}%, max depth={max_propagation_depth}
Production milestones: {milestone_availability}
Give me the plan to tackle this change."""


def _compute_severity(metrics, affected_components, change_type):
    """
    Computes Severity (Low / Medium / High / Critical) and a concise rationale.
    Based on affected_percentage, max_propagation_depth, and downstream node types.
    """
    total_affected = metrics.get("total_affected_count", 0)
    affected_pct = metrics.get("affected_percentage", 0.0)
    max_depth = metrics.get("max_propagation_depth", 0)

    # Collect unique downstream component types
    downstream_types = {comp.get("type", "") for comp in affected_components}

    # Case 1: Sink node / no downstream dependents
    if total_affected == 0:
        return (
            "Low",
            "Zero downstream components depend on this node; impact is completely isolated."
        )

    has_app = "Application" in downstream_types
    has_api = "API" in downstream_types
    has_model = "ML Model" in downstream_types
    is_breaking_change = change_type in ["Component removed or failed", "Schema change", "API contract change"]

    # Case 2: Critical Severity
    # Widespread propagation affecting production milestones (Model, API, or Application)
    if (affected_pct >= 70.0 and max_depth >= 3) or (is_breaking_change and (has_app or has_api) and affected_pct >= 50.0):
        downstream_names = [t for t in ["ML Model", "API", "Application"] if t in downstream_types]
        milestone_str = ", ".join(downstream_names) if downstream_names else "downstream services"
        return (
            "Critical",
            f"Critical impact: {affected_pct}% of the pipeline affected across {max_depth} propagation hops, directly endangering production {milestone_str}."
        )

    # Case 3: High Severity
    # Intermediate propagation affecting ML models or APIs, or moderate percentage
    if has_model or has_api or has_app or affected_pct >= 30.0 or max_depth >= 2:
        return (
            "High",
            f"High impact: Propagates across {total_affected} downstream stage(s) affected (depth {max_depth}) with direct dependency on core ML/serving nodes."
        )

    # Case 4: Medium Severity
    # Affects intermediate transformations without direct model/API endpoints
    return (
        "Medium",
        f"Localized downstream impact across {total_affected} component(s) with no immediate production outage risk."
    )


def _get_silent_failure_for_component(comp_type, comp_name, change_type):
    """Generates likely silent failure mode for an affected downstream component based on change type."""
    is_feature_change = any(w in change_type.lower() for w in ["feature", "schema", "column"])
    is_model_change = any(w in change_type.lower() for w in ["model", "retrain"])
    is_api_change = "api" in change_type.lower()

    if comp_type == "Data Cleaning":
        if is_feature_change:
            return f"'{comp_name}' (Data Cleaning) type-casting or null imputation produces unexpected NaNs or silently drops newly added features."
        return f"'{comp_name}' (Data Cleaning) sanitization logic fails to catch malformed inputs, propagating bad state."
    elif comp_type == "Feature Engineering":
        if is_feature_change:
            return f"'{comp_name}' (Feature Engineering) encoders or scalers produce train/serve skew, mismatched tensor dimensions, or unmapped categorical indices."
        return f"'{comp_name}' (Feature Engineering) produces misaligned feature matrices."
    elif comp_type == "Processed Dataset":
        return f"'{comp_name}' (Processed Dataset) partition matrices have corrupted feature alignments or shape discrepancies between train and validation splits."
    elif comp_type == "ML Model":
        if is_feature_change:
            return f"'{comp_name}' (ML Model) may expect the previous feature set; receiving altered dimensions causes silent prediction degradation or default fallback."
        return f"'{comp_name}' (ML Model) receives shifted inputs, resulting in decayed accuracy or inference exceptions."
    elif comp_type == "API":
        if is_feature_change or is_api_change:
            return f"'{comp_name}' (API) schema parsing fails or throws internal 500 errors when serializing inference requests with unexpected feature keys."
        return f"'{comp_name}' (API) experiences latency spikes or payload format validation rejections."
    elif comp_type == "Application":
        if is_feature_change or is_model_change or is_api_change:
            return f"'{comp_name}' (Application) dashboard displays stale predictions, broken customer retention alert triggers, or blank KPI cards."
        return f"'{comp_name}' (Application) user interface displays stale or mismatched pipeline results."

    return f"'{comp_name}' ({comp_type}) processes unexpected data shape, propagating unvalidated state downstream."


def _get_action_for_component(comp, is_target, change_type, change_description):
    """
    Generates depth-ordered action step strictly referencing the component.
    """
    name = comp.get("name", "Component")
    ctype = comp.get("type", "Unknown")
    depth = comp.get("depth", 0)

    is_feature_change = any(w in change_type.lower() for w in ["feature", "schema", "column"])
    is_model_change = any(w in change_type.lower() for w in ["model", "retrain"])

    if is_target:
        if ctype == "Dataset":
            return (
                f"Step 1 [Depth {depth} - Target {name}]: Re-run raw schema validation. Verify column names, "
                f"data types, null rates, and categorical domain values against the data dictionary."
            )
        elif ctype == "Data Cleaning":
            return (
                f"Step 1 [Depth {depth} - Target {name}]: Review cleaning scripts. Update imputation logic for "
                f"missing values, verify type conversions, and ensure no valid records are dropped."
            )
        elif ctype == "Feature Engineering":
            return (
                f"Step 1 [Depth {depth} - Target {name}]: Re-fit and verify feature transformers. Ensure OneHotEncoders "
                f"and numerical scalers prevent train/serve skew and output expected column orders."
            )
        elif ctype == "Processed Dataset":
            return (
                f"Step 1 [Depth {depth} - Target {name}]: Re-generate processed matrices. Verify train/test partition "
                f"split ratios (80/20) and matrix non-emptiness."
            )
        elif ctype == "ML Model":
            return (
                f"Step 1 [Depth {depth} - Target {name}]: Evaluate candidate model metrics (ROC-AUC, Precision, Recall) "
                f"against production baseline. Keep the existing model artifact for rollback."
            )
        elif ctype == "API":
            return (
                f"Step 1 [Depth {depth} - Target {name}]: Validate API request/response contracts. If contract changes, "
                f"introduce a versioned route (e.g. /v2/predict) to avoid breaking active client apps."
            )
        elif ctype == "Application":
            return (
                f"Step 1 [Depth {depth} - Target {name}]: Update client rendering logic, test prediction displays, "
                f"and ensure graceful error handling on API connectivity drops."
            )
        else:
            return f"Step 1 [Depth {depth} - Target {name}]: Apply and unit-test the {change_type} modifications locally."

    # Downstream components action
    step_num = depth + 1
    if ctype == "Data Cleaning":
        return f"Step {step_num} [Depth {depth} - {name}]: Update data sanitization logic to accommodate upstream {change_type} changes."
    elif ctype == "Feature Engineering":
        return f"Step {step_num} [Depth {depth} - {name}]: Re-execute feature transformations; re-fit scalers and encoders against sanitized inputs."
    elif ctype == "Processed Dataset":
        return f"Step {step_num} [Depth {depth} - {name}]: Re-materialize the processed feature matrix and verify partition dimensions."
    elif ctype == "ML Model":
        if is_feature_change:
            return f"Step {step_num} [Depth {depth} - {name}]: Check the number and order of input features; validate preprocessing compatibility, and retrain or validate model if necessary."
        return f"Step {step_num} [Depth {depth} - {name}]: Re-run model validation or retrain estimator on re-materialized features; assert baseline parity."
    elif ctype == "API":
        if is_feature_change:
            return f"Step {step_num} [Depth {depth} - {name}]: Check whether the API accepts updated feature structure; verify input validation and feature mapping."
        return f"Step {step_num} [Depth {depth} - {name}]: Execute automated API regression tests on inference endpoints using updated model outputs."
    elif ctype == "Application":
        if is_feature_change or is_model_change:
            return f"Step {step_num} [Depth {depth} - {name}]: Verify that predictions are still displayed correctly and test the complete end-to-end prediction workflow."
        return f"Step {step_num} [Depth {depth} - {name}]: Verify end-to-end telemetry and alert notifications in the client CRM interface."
    else:
        return f"Step {step_num} [Depth {depth} - {name}]: Re-validate downstream component compatibility and re-run integration tests."


def _get_validation_checks(target_type, change_type):
    """Returns practical ML engineering validation checks."""
    checks = [
        "Schema check: Assert column presence, data types, null counts, and categorical value domains.",
        "Data drift test: Run Kolmogorov-Smirnov / PSI drift test comparing incoming batch with baseline."
    ]
    if target_type in ["Dataset", "Data Cleaning", "Feature Engineering", "Processed Dataset", "ML Model"]:
        checks.append("Metric comparison vs baseline: Verify Accuracy, ROC-AUC, and F1-score match or exceed production benchmarks.")
    if target_type in ["ML Model", "API", "Application"]:
        checks.append("API contract test: Validate request/response JSON contracts against OpenAPI schema specifications.")
        checks.append("Shadow / Canary run: Route 5-10% of production inference traffic to shadow candidate before full cutover.")
    return checks


def _get_rollback_plan(target_type, target_name):
    """Returns specific rollback instructions."""
    if target_type == "ML Model":
        return f"Immediately point serving configuration back to the previous model artifact ({target_name}.backup) if prediction error rate exceeds 0.5%."
    elif target_type in ["Dataset", "Processed Dataset"]:
        return f"Restore the previous versioned dataset checkpoint/snapshot from storage; re-trigger pipeline from cached state."
    elif target_type == "API":
        return f"Revert API gateway traffic routing to the previous stable service version; preserve logs of failing payloads for debugging."
    else:
        return f"Revert code or configuration commit to last verified release tag; restore cached intermediate pipeline artifacts."


def _get_prevention_guardrails(target_type, change_type):
    """Returns proactive guardrails to prevent future silent breakages."""
    guardrails = [
        "Automated schema enforcement: Integrate schema contract validation (e.g. Pandera or Great Expectations) at pipeline boundary.",
        "CI/CD Lineage Regression: Trigger automated graph impact analysis and integration test suites on pull request creation."
    ]
    if target_type in ["ML Model", "Feature Engineering"]:
        guardrails.append("Model Registry & Versioning: Mandate registered model checkpoints and immutable feature stores for train/serve consistency.")
    return guardrails


def _call_optional_llm(impact, whatif, change_type, change_description):
    """
    Calls an LLM if LLM_API_KEY is configured.
    Returns generated advice text on success, or None on failure without crashing.
    """
    api_key = os.environ.get("LLM_API_KEY")
    if not api_key:
        return None

    target = impact.get("target_component", {})
    metrics = impact.get("metrics", {})
    directly_affected = [c.get("name", "") for c in impact.get("directly_affected", [])]
    indirectly_affected = [c.get("name", "") for c in impact.get("indirectly_affected", [])]

    # Milestones string from what-if or default
    milestone_summary = "N/A"
    if whatif and "milestone_availability" in whatif:
        milestone_summary = "; ".join([
            f"{m.get('label', '')}: {m.get('status_text', '')}"
            for m in whatif.get("milestone_availability", [])
        ])

    user_prompt = LLM_USER_TEMPLATE.format(
        name=target.get("name", "Unknown"),
        type=target.get("type", "Unknown"),
        change_type=change_type,
        change_description=change_description or "General modification / update",
        directly_affected=", ".join(directly_affected) if directly_affected else "None",
        indirectly_affected=", ".join(indirectly_affected) if indirectly_affected else "None",
        direct_count=metrics.get("direct_count", 0),
        indirect_count=metrics.get("indirect_count", 0),
        affected_percentage=metrics.get("affected_percentage", 0.0),
        max_propagation_depth=metrics.get("max_propagation_depth", 0),
        milestone_availability=milestone_summary
    )

    api_base = os.environ.get("LLM_API_BASE", "https://api.openai.com/v1/chat/completions")
    model_name = os.environ.get("LLM_MODEL", "gpt-3.5-turbo")

    payload = {
        "model": model_name,
        "messages": [
            {"role": "system", "content": LLM_SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt}
        ],
        "temperature": 0.2
    }

    try:
        req = urllib.request.Request(
            api_base,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {api_key}"
            },
            method="POST"
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            choices = data.get("choices", [])
            if choices and "message" in choices[0]:
                return choices[0]["message"].get("content", "").strip()
    except Exception as llm_err:
        print(f"[INFO] Optional LLM call failed gracefully: {llm_err}")
        return None

    return None


def build_change_advice(impact, whatif=None, change_type="Schema change", change_description=""):
    """
    Builds comprehensive ML engineering advice for a pipeline change.

    Parameters:
        impact (dict): Impact result from analyze_component_impact
        whatif (dict, optional): What-If failure simulation result
        change_type (str): Category of change from ALLOWED_CHANGE_TYPES
        change_description (str): Engineer's notes on the change

    Returns:
        dict: Complete structured advice matching required schema.
    """
    if not impact or "target_component" not in impact:
        raise ValueError("Invalid impact dictionary provided to build_change_advice.")

    if change_type not in ALLOWED_CHANGE_TYPES:
        change_type = "Schema change"

    target = impact["target_component"]
    target_name = target.get("name", "Unknown")
    target_type = target.get("type", "Unknown")
    metrics = impact.get("metrics", {})

    # Combine all downstream affected components sorted by depth (upstream first)
    directly_affected = impact.get("directly_affected", [])
    indirectly_affected = impact.get("indirectly_affected", [])
    all_downstream = directly_affected + indirectly_affected
    all_downstream_sorted = sorted(all_downstream, key=lambda c: (c.get("depth", 1), c.get("name", "")))

    # 1. Compute Severity
    severity, severity_reason = _compute_severity(metrics, all_downstream_sorted, change_type)

    # 2. Identify Silent Failure Modes (per affected component)
    silent_failures = []
    if all_downstream_sorted:
        for comp in all_downstream_sorted:
            sf = _get_silent_failure_for_component(comp.get("type"), comp.get("name"), change_type)
            silent_failures.append(sf)
    else:
        silent_failures.append(
            f"No downstream stages depend on '{target_name}'. Failure is localized to this endpoint's runtime availability."
        )

    # 3. Action Plan (ordered by dependency depth: upstream target first, then downstream)
    action_plan = []
    # Step 1: Target Component (Depth 0)
    target_comp_obj = {"name": target_name, "type": target_type, "depth": 0}
    action_plan.append(_get_action_for_component(target_comp_obj, is_target=True, change_type=change_type, change_description=change_description))

    # Downstream Steps (Depth 1, 2, ...)
    for comp in all_downstream_sorted:
        action_plan.append(_get_action_for_component(comp, is_target=False, change_type=change_type, change_description=change_description))

    # 4. Validation Checks
    validation_checks = _get_validation_checks(target_type, change_type)

    # 5. Rollback Plan
    rollback_plan = _get_rollback_plan(target_type, target_name)

    # 6. Prevention Guardrails
    prevention = _get_prevention_guardrails(target_type, change_type)

    # 7. Impact Summary
    impact_summary = {
        "target_name": target_name,
        "target_type": target_type,
        "change_type": change_type,
        "direct_count": metrics.get("direct_count", 0),
        "indirect_count": metrics.get("indirect_count", 0),
        "unaffected_count": metrics.get("unaffected_count", len(impact.get("unaffected", []))),
        "total_affected_count": metrics.get("total_affected_count", 0),
        "affected_percentage": metrics.get("affected_percentage", 0.0),
        "max_propagation_depth": metrics.get("max_propagation_depth", 0),
        "directly_affected_names": [c.get("name") for c in directly_affected],
        "indirectly_affected_names": [c.get("name") for c in indirectly_affected]
    }

    # 8. Prioritized Action Plan
    prioritized_action_plan = []
    prioritized_action_plan.append({
        "priority": 1,
        "component_name": target_name,
        "component_type": target_type,
        "action": f"Apply and validate {change_type} changes on '{target_name}'",
        "detail": action_plan[0] if action_plan else ""
    })
    priority_counter = 2
    for comp in all_downstream_sorted:
        cname = comp.get("name", "Component")
        ctype = comp.get("type", "Unknown")
        short_action = comp.get("recommended_action") or f"Validate compatibility of '{cname}'"
        prioritized_action_plan.append({
            "priority": priority_counter,
            "component_name": cname,
            "component_type": ctype,
            "action": short_action,
            "detail": _get_action_for_component(comp, is_target=False, change_type=change_type, change_description=change_description)
        })
        priority_counter += 1

    # 9. Optional LLM Advice (safe execution, zero crash)
    llm_advice = _call_optional_llm(impact, whatif, change_type, change_description)

    disclaimer = impact.get("disclaimer") or (
        "Graph reachability identifies potentially affected components based on dependency topology. "
        "It does not prove that components are actually broken. Validation checks are recommended to confirm integrity."
    )

    return {
        "severity": severity,
        "severity_reason": severity_reason,
        "impact_summary": impact_summary,
        "silent_failures": silent_failures,
        "action_plan": action_plan,
        "prioritized_action_plan": prioritized_action_plan,
        "validation_checks": validation_checks,
        "rollback_plan": rollback_plan,
        "prevention": prevention,
        "llm_advice": llm_advice,
        "detailed_affected_components": all_downstream_sorted,
        "unaffected_components": impact.get("unaffected", []),
        "disclaimer": disclaimer
    }
