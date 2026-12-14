"""Vertex AI Gemini classifier client with bounded HTTP deadlines and exponential backoff retries."""

import logging
from typing import Any, TypeVar

from google import genai
from google.genai import types
from tenacity import before_sleep_log, retry, stop_after_attempt, wait_exponential

from app.runtime_settings import RuntimeSettings
from app.verdict_models import TextAssessmentPayload

SchemaT = TypeVar("SchemaT", bound=TextAssessmentPayload)
telemetry_logger = logging.getLogger("sentinel.classifier")

UPSTREAM_SAFETY_FLAGS = frozenset(
    {"SAFETY", "PROHIBITED_CONTENT", "IMAGE_SAFETY", "BLOCKLIST", "SPII"}
)


class VertexSafetyClassifier:
    """Resilient wrapper around `google.genai.Client` configured for Vertex AI inference."""

    def __init__(self, settings: RuntimeSettings) -> None:
        self._settings = settings
        self._upstream_invocations = 0
        self._sdk_client = genai.Client(
            vertexai=True,
            project=settings.gcp_project_id,
            location=settings.gcp_region,
            http_options=types.HttpOptions(timeout=settings.inference_timeout_ms),
        )

    @property
    def upstream_invocation_count(self) -> int:
        """Return cumulative live Vertex AI calls executed by this container process."""
        return self._upstream_invocations

    @staticmethod
    def build_media_part(payload_bytes: bytes, mime_type: str) -> types.Part:
        """Wrap validated binary image bytes into a Gemini SDK multimedia part."""
        return types.Part.from_bytes(data=payload_bytes, mime_type=mime_type)

    @staticmethod
    def _extract_filter_reason(raw_response: Any) -> str | None:
        prompt_fb = getattr(raw_response, "prompt_feedback", None)
        if prompt_fb is not None and getattr(prompt_fb, "block_reason", None):
            block_tag = prompt_fb.block_reason
            return getattr(block_tag, "name", str(block_tag))

        for candidate in getattr(raw_response, "candidates", None) or []:
            finish = getattr(candidate, "finish_reason", None)
            label = getattr(finish, "name", str(finish))
            if label in UPSTREAM_SAFETY_FLAGS:
                return label
        return None

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=8),
        before_sleep=before_sleep_log(telemetry_logger, logging.WARNING),
        reraise=True,
    )
    def classify_payload(
        self,
        contents: Any,
        system_directive: str,
        output_schema: type[SchemaT],
    ) -> SchemaT:
        """Invoke Vertex AI with retry/backoff, converting platform safety blocks into flagged verdicts."""
        self._upstream_invocations += 1
        generation_cfg = types.GenerateContentConfig(
            system_instruction=system_directive,
            response_mime_type="application/json",
            response_schema=output_schema,
        )
        vertex_reply = self._sdk_client.models.generate_content(
            model=self._settings.vertex_model_id,
            contents=contents,
            config=generation_cfg,
        )

        if not vertex_reply.text:
            block_code = self._extract_filter_reason(vertex_reply)
            if block_code:
                fallback_data = {
                    "is_violation": True,
                    "classification_label": "upstream_safety_intervention",
                    "rationale_summary": f"Upstream Vertex AI safety filter rejected payload ({block_code}).",
                    "extracted_ocr_text": "",
                }
                return output_schema.model_validate(fallback_data)
            raise ValueError("Empty response received from Vertex AI model endpoint.")

        return output_schema.model_validate_json(vertex_reply.text)
