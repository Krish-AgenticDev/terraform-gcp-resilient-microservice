"""Structured Pydantic contracts enforced on Vertex AI classification outputs."""

from pydantic import BaseModel, Field


class TextAssessmentPayload(BaseModel):
    """Canonical decision schema returned for submitted text payloads."""

    is_violation: bool = Field(description="True when submission breaches active governance rules.")
    classification_label: str = Field(description="Concise category slug such as 'safe' or 'harassment'.")
    rationale_summary: str = Field(description="Short deterministic explanation supporting the outcome.")


class MediaAssessmentPayload(TextAssessmentPayload):
    """Extended decision schema capturing both visual context and embedded OCR text."""

    extracted_ocr_text: str = Field(
        default="",
        description="Verbatim text recognized inside the submitted image, or empty string if absent.",
    )
