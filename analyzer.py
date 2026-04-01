"""
Contract analysis orchestration service.
Sends contract text to Ollama Mistral and parses structured results.
"""

import asyncio
import json
import logging
import re

from backend.services.ollama_client import chat_completion
from backend.services.translator import translate_text
from backend.prompts.templates import (
    CONTRACT_ANALYSIS_SYSTEM,
    CONTRACT_ANALYSIS_USER,
)
from backend.models.schemas import (
    AnalysisResult,
    ClauseItem,
    RiskBreakdown,
)

logger = logging.getLogger(__name__)


def _extract_json(text: str) -> dict:
    """
    Extract JSON from LLM response text.
    Handles cases where the model wraps JSON in markdown code blocks.
    """
    # Try direct parse first
    text = text.strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    # Try to extract from markdown code blocks
    patterns = [
        r"```json\s*([\s\S]*?)\s*```",
        r"```\s*([\s\S]*?)\s*```",
        r"\{[\s\S]*\}",
    ]

    for pattern in patterns:
        match = re.search(pattern, text)
        if match:
            candidate = match.group(1) if match.lastindex else match.group(0)
            try:
                return json.loads(candidate.strip())
            except json.JSONDecodeError:
                continue

    logger.error(f"Could not extract JSON from response: {text[:500]}")
    raise ValueError("AI response was not valid JSON. Please try again.")


def _build_fallback_result(contract_text: str) -> AnalysisResult:
    """Build a fallback result when AI parsing fails."""
    return AnalysisResult(
        risk_score=50,
        risk_level="MEDIUM",
        recommendation="NEGOTIATE",
        recommendation_detail="Could not fully analyze the contract. Please review manually or try again.",
        clauses=[],
        high_risk_count=0,
        medium_risk_count=0,
        low_risk_count=0,
        total_clauses=0,
        risk_breakdown=[],
        summary="Analysis could not be completed. The contract text may be too short or unclear.",
        contract_type="Unknown",
        duration="Not specified",
        scope="Not specified",
        key_issues="Analysis incomplete",
    )


async def analyze_contract(contract_text: str, output_language: str = "en") -> AnalysisResult:
    """
    Full contract analysis using Ollama Mistral.
    Returns structured AnalysisResult with risk score, clauses, and summary.
    """
    # Truncate very long contracts to stay within context window
    max_chars = 12000
    truncated = False
    if len(contract_text) > max_chars:
        contract_text = contract_text[:max_chars]
        truncated = True
        logger.warning(f"Contract truncated to {max_chars} chars for analysis")

    user_prompt = CONTRACT_ANALYSIS_USER.format(contract_text=contract_text)

    try:
        response_text = await chat_completion(
            system_prompt=CONTRACT_ANALYSIS_SYSTEM,
            user_prompt=user_prompt,
            temperature=0.2,
        )

        data = _extract_json(response_text)
        logger.info(f"Successfully parsed AI analysis response")

    except (ConnectionError, TimeoutError) as e:
        logger.error(f"Ollama connection error: {e}")
        raise
    except ValueError as e:
        logger.error(f"JSON parse error: {e}")
        return _build_fallback_result(contract_text)
    except Exception as e:
        logger.error(f"Analysis error: {e}")
        return _build_fallback_result(contract_text)

    # Parse clauses
    clauses = []
    for c in data.get("clauses") or []:
        try:
            clauses.append(ClauseItem(
                clause_type=c.get("clause_type") or "Unknown",
                severity=(c.get("severity") or "MEDIUM").upper(),
                text=c.get("text") or "",
                explanation=c.get("explanation") or "",
            ))
        except Exception as e:
            logger.warning(f"Skipping malformed clause: {e}")
            continue

    # Parse risk breakdown
    risk_breakdown = []
    color_map = {"IP Rights": "#D94040", "Payment Terms": "#D97820", "Termination": "#D94040",
                 "Non-Compete": "#2A8A5A", "Liability": "#D97820", "Jurisdiction": "#79A8F0"}
    for rb in data.get("risk_breakdown") or []:
        try:
            cat = rb.get("category") or "Other"
            risk_breakdown.append(RiskBreakdown(
                category=cat,
                score=min(100, max(0, int(rb.get("score") or 50))),
                color=color_map.get(cat) or "#D97820",
            ))
        except Exception:
            continue

    # Count by severity
    high = sum(1 for c in clauses if c.severity == "HIGH")
    medium = sum(1 for c in clauses if c.severity == "MEDIUM")
    low = sum(1 for c in clauses if c.severity == "LOW")

    risk_score = min(100, max(0, int(data.get("risk_score") or 50)))

    # Determine risk level
    if risk_score <= 35:
        risk_level = "LOW"
    elif risk_score <= 65:
        risk_level = "MEDIUM"
    else:
        risk_level = "HIGH"

    summary = data.get("summary") or ""
    if truncated:
        summary += "\n\n⚠️ Note: The contract was truncated for analysis. Some clauses at the end may not have been analyzed."

    result = AnalysisResult(
        risk_score=risk_score,
        risk_level=str(data.get("risk_level") or risk_level),
        recommendation=str(data.get("recommendation") or "NEGOTIATE"),
        recommendation_detail=str(data.get("recommendation_detail") or ""),
        clauses=clauses,
        high_risk_count=high,
        medium_risk_count=medium,
        low_risk_count=low,
        total_clauses=len(clauses),
        risk_breakdown=risk_breakdown,
        summary=str(summary),
        contract_type=str(data.get("contract_type") or "Unknown"),
        duration=str(data.get("duration") or "Not specified"),
        scope=str(data.get("scope") or "Not specified"),
        key_issues=str(data.get("key_issues") or ""),
    )

    # ─── MULTILINGUAL SUPPORT ───
    if output_language != "en":
        logger.info(f"Translating results to {output_language}...")
        try:
            # Prepare tasks for parallel execution
            tasks = []
            
            # Helper to wrap translation with fallback
            async def safe_translate(text: str) -> str:
                if not text or not isinstance(text, str) or len(text.strip()) < 2:
                    return text or ""
                try:
                    # Individual translation timeout to prevent one slow call from blocking everything
                    res = await asyncio.wait_for(translate_text(text, output_language), timeout=45.0)
                    return res if res and isinstance(res, str) else text
                except Exception as e:
                    logger.warning(f"Translation failed for field: {e}")
                    return text

            # 1. Main fields
            summary_task = safe_translate(result.summary)
            rec_detail_task = safe_translate(result.recommendation_detail)
            key_issues_task = safe_translate(result.key_issues)
            
            # 2. Clause explanations
            clause_tasks = [safe_translate(c.explanation) for c in result.clauses if c.explanation]
            
            # Gather all results
            all_results = await asyncio.gather(
                summary_task, rec_detail_task, key_issues_task, *clause_tasks
            )
            
            # DEBUG
            logger.info(f"Parallel translation results gathered: {len(all_results)} items")
            for i, res in enumerate(all_results[:3]):
                logger.info(f"Result {i} type: {type(res)}")
            
            # Assign results back
            result.summary = all_results[0]
            result.recommendation_detail = all_results[1]
            result.key_issues = all_results[2]
            
            # Assign clause explanations back
            explanation_idx = 3
            for clause in result.clauses:
                if clause.explanation:
                    clause.explanation = all_results[explanation_idx]
                    explanation_idx += 1
            
            logger.info(f"Translation to {output_language} complete (parallelized)")
        except Exception as e:
            logger.error(f"Multilingual translation orchestration failed: {e}")
            result.summary += f"\n\n(Translation attempted but failed partially, displaying in available languages)"

    logger.info(
        f"Analysis complete: score={result.risk_score}, "
        f"clauses={result.total_clauses} (H:{high} M:{medium} L:{low})"
    )
    return result
