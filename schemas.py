"""
Pydantic models for all API request/response payloads.
"""

from pydantic import BaseModel, Field
from typing import Optional


# ──────────────────────────────────────────────
# Contract Upload
# ──────────────────────────────────────────────

class UploadResponse(BaseModel):
    filename: str
    file_type: str
    char_count: int
    preview: str = Field(description="First 500 chars of extracted text")
    full_text: str


# ──────────────────────────────────────────────
# Contract Analysis
# ──────────────────────────────────────────────

class AnalyzeRequest(BaseModel):
    contract_text: str
    detect_clauses: bool = True
    generate_risk_score: bool = True
    generate_summary: bool = True
    apply_rules: bool = False
    output_language: str = "en"
    custom_rules: Optional[list] = None


class ClauseItem(BaseModel):
    clause_type: str
    severity: str = Field(description="HIGH, MEDIUM, or LOW")
    text: str = Field(description="The actual clause text from the contract")
    explanation: str = Field(description="Plain-language explanation")


class RiskBreakdown(BaseModel):
    category: str
    score: int = Field(ge=0, le=100)
    color: str = Field(default="#D94040")


class AnalysisResult(BaseModel):
    risk_score: int = Field(ge=0, le=100)
    risk_level: str = Field(description="LOW, MEDIUM, or HIGH")
    recommendation: str = Field(description="SIGN, NEGOTIATE, or REJECT")
    recommendation_detail: str
    clauses: list[ClauseItem] = []
    high_risk_count: int = 0
    medium_risk_count: int = 0
    low_risk_count: int = 0
    total_clauses: int = 0
    risk_breakdown: list[RiskBreakdown] = []
    summary: str = ""
    contract_type: str = ""
    duration: str = ""
    scope: str = ""
    key_issues: str = ""


# ──────────────────────────────────────────────
# Chatbot
# ──────────────────────────────────────────────

class ChatMessage(BaseModel):
    role: str = Field(description="'user' or 'assistant'")
    content: str


class ChatRequest(BaseModel):
    message: str
    history: list[ChatMessage] = []
    language: str = "en"


class ChatResponse(BaseModel):
    reply: str
    language: str


# ──────────────────────────────────────────────
# Translation
# ──────────────────────────────────────────────

class TranslateRequest(BaseModel):
    text: str
    target_language: str = Field(description="Language code: hi, ta, te, mr, bn, gu, kn")
    source_language: str = "en"


class TranslateResponse(BaseModel):
    translated_text: str
    target_language: str


# ──────────────────────────────────────────────
# Rule Engine
# ──────────────────────────────────────────────

class Rule(BaseModel):
    field: str
    operator: str
    value: str
    action: str = Field(description="FLAG, WARN, or PASS")
    enabled: bool = True


class RuleEvalRequest(BaseModel):
    clauses: list[ClauseItem]
    rules: list[Rule]
    contract_text: str = ""


class RuleViolation(BaseModel):
    rule: Rule
    clause: Optional[ClauseItem] = None
    message: str


class RuleEvalResponse(BaseModel):
    violations: list[RuleViolation] = []
    passed: int = 0
    flagged: int = 0
    warned: int = 0


class PresetResponse(BaseModel):
    name: str
    description: str
    rules: list[Rule]
