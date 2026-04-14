"""
api/schemas.py — Pydantic request and response models for FastAPI routes.
All API input/output shapes defined here. Routes stay thin — validation here.
Status: SCAFFOLD — implemented in Step 17.
"""
from typing import Optional, Any
from pydantic import BaseModel, Field


class OnboardRequest(BaseModel):
    """POST /run — Start a new onboarding workflow run."""

    client_name: str = Field(..., min_length=1, max_length=100, description="Client company name")


class OnboardResponse(BaseModel):
    """Response from POST /run."""

    run_id: str = Field(..., description="UUID of the created workflow run")
    status: str = Field(..., description="Initial status: 'started'")


class ApproveRequest(BaseModel):
    """POST /approve/{run_id} — Submit approval decision."""

    approved: bool = Field(..., description="True to approve research and generate report")
    feedback: Optional[str] = Field(
        default=None,
        max_length=2000,
        description="Optional reviewer feedback (shown in trace)",
    )


class ApproveResponse(BaseModel):
    """Response from POST /approve/{run_id}."""

    run_id: str = Field(..., description="UUID of the workflow run")
    status: str = Field(..., description="Updated status: 'approved' or 'rejected'")


class HealthResponse(BaseModel):
    """Response from GET /health."""

    status: str = Field(..., description="'ok' if healthy")
    db: str = Field(..., description="'ok' or 'error'")
    version: str = Field(..., description="API version")


class ErrorResponse(BaseModel):
    """Standard error response body."""

    error: str = Field(..., description="Error message")
    detail: Optional[str] = Field(default=None, description="Additional error detail")
