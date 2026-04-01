"""
Rule engine endpoints — evaluate rules and get presets.
"""

import logging
from fastapi import APIRouter, HTTPException

from backend.models.schemas import (
    RuleEvalRequest, RuleEvalResponse, PresetResponse,
)
from backend.services.rule_engine import (
    evaluate_rules, get_presets, get_preset_by_name,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/rules", tags=["rules"])


@router.get("/presets", response_model=list[PresetResponse])
async def list_presets():
    """Return all available rule presets."""
    return get_presets()


@router.get("/presets/{name}", response_model=PresetResponse)
async def get_preset(name: str):
    """Get a specific preset by name (ica, it, maharashtra, etc.)."""
    preset = get_preset_by_name(name)
    if not preset:
        raise HTTPException(status_code=404, detail=f"Preset '{name}' not found")
    return preset


@router.post("/evaluate", response_model=RuleEvalResponse)
async def evaluate(request: RuleEvalRequest):
    """
    Evaluate custom rules against extracted clauses.
    Uses AI to intelligently match rules to contract content.
    """
    try:
        result = await evaluate_rules(
            clauses=request.clauses,
            rules=request.rules,
            contract_text=request.contract_text,
        )
        return result
    except ConnectionError as e:
        raise HTTPException(status_code=503, detail=str(e))
    except Exception as e:
        logger.error(f"Rule evaluation error: {e}")
        raise HTTPException(status_code=500, detail=f"Rule evaluation failed: {str(e)}")
