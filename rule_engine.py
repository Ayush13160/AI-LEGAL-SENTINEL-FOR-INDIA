"""
Rule engine — evaluates extracted clauses against user-defined or preset rules.
Uses Ollama Mistral to intelligently match rules to contract content.
"""

import logging
from backend.services.ollama_client import chat_completion
from backend.models.schemas import (
    Rule, ClauseItem, RuleViolation, RuleEvalResponse, PresetResponse
)

logger = logging.getLogger(__name__)


# ──────────────────────────────────────────────
# Preset Rule Sets
# ──────────────────────────────────────────────

ICA_PRESET = PresetResponse(
    name="Indian Contract Act 1872",
    description="Rules based on Indian Contract Act standards — valid consideration, free consent, lawful object, and capacity requirements.",
    rules=[
        Rule(field="payment_days", operator=">", value="45", action="FLAG"),
        Rule(field="ip_assignment", operator="==", value="perpetual", action="FLAG"),
        Rule(field="non_compete_months", operator=">", value="12", action="WARN"),
        Rule(field="jurisdiction", operator="!=", value="India", action="WARN"),
        Rule(field="liability_cap", operator="==", value="null", action="FLAG"),
        Rule(field="termination_notice_days", operator="<", value="14", action="WARN"),
        Rule(field="unilateral_termination", operator="==", value="true", action="FLAG"),
        Rule(field="penalty_clause", operator="==", value="true", action="WARN"),
        Rule(field="force_majeure", operator="==", value="false", action="WARN"),
        Rule(field="dispute_resolution", operator="==", value="foreign_court", action="FLAG"),
        Rule(field="consideration", operator="==", value="undefined", action="FLAG"),
        Rule(field="free_consent_violation", operator="==", value="true", action="FLAG"),
    ]
)

IT_FREELANCE_PRESET = PresetResponse(
    name="IT / Freelance Specific Rules",
    description="Pre-configured rules for tech freelancers covering source code ownership, SLA penalties, data privacy, and compliance.",
    rules=[
        Rule(field="source_code_ownership", operator="==", value="client_perpetual", action="FLAG"),
        Rule(field="sla_penalty_uncapped", operator="==", value="true", action="FLAG"),
        Rule(field="data_privacy_clause", operator="==", value="false", action="WARN"),
        Rule(field="payment_days", operator=">", value="30", action="WARN"),
        Rule(field="scope_creep_protection", operator="==", value="false", action="WARN"),
        Rule(field="revision_limit", operator="==", value="unlimited", action="WARN"),
        Rule(field="ndna_duration_months", operator=">", value="24", action="FLAG"),
        Rule(field="indemnity_uncapped", operator="==", value="true", action="FLAG"),
        Rule(field="gst_clause", operator="==", value="false", action="WARN"),
    ]
)

STATE_PRESETS = {
    "Maharashtra": PresetResponse(
        name="Maharashtra State Rules",
        description="Maharashtra-specific labor laws, stamp duty requirements, and compliance mandates.",
        rules=[
            Rule(field="stamp_duty_compliance", operator="==", value="false", action="WARN"),
            Rule(field="shops_and_establishments_act", operator="==", value="false", action="WARN"),
            Rule(field="jurisdiction", operator="!=", value="Maharashtra", action="WARN"),
            Rule(field="payment_days", operator=">", value="45", action="FLAG"),
        ]
    ),
    "Karnataka": PresetResponse(
        name="Karnataka State Rules",
        description="Karnataka-specific labor laws and IT sector regulations.",
        rules=[
            Rule(field="jurisdiction", operator="!=", value="Karnataka", action="WARN"),
            Rule(field="payment_days", operator=">", value="45", action="FLAG"),
            Rule(field="it_sector_compliance", operator="==", value="false", action="WARN"),
        ]
    ),
}


def get_presets() -> list[PresetResponse]:
    """Return all available rule presets."""
    presets = [ICA_PRESET, IT_FREELANCE_PRESET]
    for state_name, preset in STATE_PRESETS.items():
        presets.append(preset)
    return presets


def get_preset_by_name(name: str) -> PresetResponse | None:
    """Get a specific preset by name keyword."""
    name_lower = name.lower()
    if "ica" in name_lower or "contract act" in name_lower:
        return ICA_PRESET
    elif "it" in name_lower or "freelance" in name_lower:
        return IT_FREELANCE_PRESET
    else:
        for state_name, preset in STATE_PRESETS.items():
            if state_name.lower() in name_lower:
                return preset
    return None


async def evaluate_rules(
    clauses: list[ClauseItem],
    rules: list[Rule],
    contract_text: str = "",
) -> RuleEvalResponse:
    """
    Evaluate rules against extracted clauses using AI-powered matching.
    For each enabled rule, ask Ollama if the contract violates it.
    """
    if not rules:
        return RuleEvalResponse(violations=[], passed=0, flagged=0, warned=0)

    enabled_rules = [r for r in rules if r.enabled]

    # Build a concise clause summary for the AI
    clause_summary = "\n".join(
        f"- [{c.severity}] {c.clause_type}: {c.text[:200]}"
        for c in clauses
    )

    # Build rule descriptions
    rule_descriptions = "\n".join(
        f"Rule {i+1}: IF {r.field} {r.operator} {r.value} THEN {r.action}"
        for i, r in enumerate(enabled_rules)
    )

    system_prompt = """You are a contract rule engine. Given contract clauses and rules, determine which rules are violated.
Return a JSON array of objects, each with: {"rule_index": <0-based>, "violated": true/false, "message": "<explanation>"}.
Return ONLY the JSON array, no other text."""

    user_prompt = f"""Contract clauses:
{clause_summary}

Contract text excerpt:
{contract_text[:3000] if contract_text else 'Not provided'}

Rules to evaluate:
{rule_descriptions}

For each rule, determine if the contract violates it based on the clauses and text.
Return a JSON array with one entry per rule."""

    violations = []
    flagged = 0
    warned = 0
    passed = 0

    try:
        response = await chat_completion(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            temperature=0.1,
        )

        import json
        import re

        # Extract JSON array
        text = response.strip()
        try:
            results = json.loads(text)
        except json.JSONDecodeError:
            match = re.search(r'\[[\s\S]*\]', text)
            if match:
                results = json.loads(match.group(0))
            else:
                results = []

        for item in results:
            idx = item.get("rule_index", -1)
            if 0 <= idx < len(enabled_rules) and item.get("violated", False):
                rule = enabled_rules[idx]
                matching_clause = None
                # Try to find a related clause
                for c in clauses:
                    if rule.field.replace("_", " ").lower() in c.clause_type.lower():
                        matching_clause = c
                        break

                violations.append(RuleViolation(
                    rule=rule,
                    clause=matching_clause,
                    message=item.get("message", f"Rule violated: {rule.field} {rule.operator} {rule.value}"),
                ))

                if rule.action == "FLAG":
                    flagged += 1
                elif rule.action == "WARN":
                    warned += 1

        passed = len(enabled_rules) - flagged - warned

    except Exception as e:
        logger.error(f"Rule evaluation error: {e}")
        # Fallback: basic keyword matching
        for rule in enabled_rules:
            field_words = rule.field.replace("_", " ").lower()
            found = False
            for clause in clauses:
                if field_words in clause.clause_type.lower() or field_words in clause.text.lower():
                    if clause.severity == "HIGH" and rule.action == "FLAG":
                        violations.append(RuleViolation(
                            rule=rule,
                            clause=clause,
                            message=f"Clause '{clause.clause_type}' may violate rule: {rule.field} {rule.operator} {rule.value}",
                        ))
                        flagged += 1
                        found = True
                        break
                    elif clause.severity in ("HIGH", "MEDIUM") and rule.action == "WARN":
                        violations.append(RuleViolation(
                            rule=rule,
                            clause=clause,
                            message=f"Clause '{clause.clause_type}' may violate rule: {rule.field} {rule.operator} {rule.value}",
                        ))
                        warned += 1
                        found = True
                        break
            if not found:
                passed += 1

    return RuleEvalResponse(
        violations=violations,
        passed=passed,
        flagged=flagged,
        warned=warned,
    )
