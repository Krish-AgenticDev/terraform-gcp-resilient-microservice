"""HTTP Flask application factory exposing multimodal classification, cache lookup, and telemetry endpoints."""

import logging
import os
from pathlib import Path
from typing import Any

from flask import Flask, Response, jsonify, request, send_from_directory

from app.media_inspector import detect_binary_media_mime
from app.policy_templates import PolicyInstructionComposer
from app.runtime_settings import RuntimeSettings, load_runtime_settings
from app.verdict_models import MediaAssessmentPayload, TextAssessmentPayload
from app.verdict_store import FirestoreVerdictStore
from app.vertex_classifier import VertexSafetyClassifier

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
service_logger = logging.getLogger("sentinel.http")

WEB_ROOT_DIR = Path(__file__).resolve().parent.parent / "web"


def create_http_application(settings: RuntimeSettings | None = None) -> Flask:
    """Build and configure the Flask HTTP server instance with caching and resilience controls."""
    active_settings = settings or load_runtime_settings()
    composer = PolicyInstructionComposer(active_settings.governance_mode)
    verdict_store = FirestoreVerdictStore(
        gcp_project_id=active_settings.gcp_project_id,
        governance_mode=active_settings.governance_mode,
        ttl_seconds=active_settings.verdict_cache_ttl_sec,
    )
    classifier = VertexSafetyClassifier(active_settings)

    flask_app = Flask(__name__)
    flask_app.config["MAX_CONTENT_LENGTH"] = active_settings.media_bytes_ceiling + (64 * 1024)

    def _resolve_with_cache(
        cache_digest: str,
        model_input: Any,
        directive: str,
        schema_cls: type[TextAssessmentPayload],
    ) -> tuple[Response, int]:
        cached_decision = verdict_store.fetch_cached_verdict(cache_digest)
        if cached_decision is not None:
            envelope = {
                **cached_decision,
                "served_from_cache": True,
                "active_policy": active_settings.governance_mode,
            }
            return jsonify(envelope), 200

        try:
            decision = classifier.classify_payload(model_input, directive, schema_cls)
        except Exception:
            service_logger.exception("Upstream classification invocation failed")
            return jsonify({"error": "upstream_inference_unavailable"}), 502

        serialized = decision.model_dump()
        verdict_store.persist_verdict(cache_digest, serialized)
        envelope = {
            **serialized,
            "served_from_cache": False,
            "active_policy": active_settings.governance_mode,
        }
        return jsonify(envelope), 200

    @flask_app.get("/")
    def render_console() -> Response:
        return send_from_directory(WEB_ROOT_DIR, "console.html")

    @flask_app.get("/readiness")
    def readiness_probe() -> tuple[Response, int]:
        return (
            jsonify(
                {
                    "status": "ready",
                    "service": "sentinel-classifier",
                    "active_policy": active_settings.governance_mode,
                    "model": active_settings.vertex_model_id,
                }
            ),
            200,
        )

    @flask_app.post("/v1/evaluate/text")
    def evaluate_text_endpoint() -> tuple[Response, int]:
        json_payload = request.get_json(silent=True, force=True)
        submitted = json_payload.get("content") if isinstance(json_payload, dict) else None
        if not isinstance(submitted, str) or not submitted.strip():
            return jsonify({"error": "JSON body must contain non-empty string field 'content'"}), 400
        if len(submitted) > active_settings.text_length_ceiling:
            return (
                jsonify(
                    {
                        "error": (
                            f"Payload exceeds maximum allowed length of "
                            f"{active_settings.text_length_ceiling} characters"
                        )
                    }
                ),
                413,
            )

        digest = verdict_store.compute_text_digest(submitted)
        return _resolve_with_cache(
            digest,
            submitted,
            composer.compose_text_directive(),
            TextAssessmentPayload,
        )

    @flask_app.post("/v1/evaluate/media")
    def evaluate_media_endpoint() -> tuple[Response, int]:
        uploaded = request.files.get("media")
        if uploaded is None:
            return jsonify({"error": "Multipart form field 'media' is required"}), 400

        raw_bytes = uploaded.read()
        if not raw_bytes:
            return jsonify({"error": "Uploaded media payload cannot be empty"}), 400
        if len(raw_bytes) > active_settings.media_bytes_ceiling:
            limit_mb = active_settings.media_bytes_ceiling // (1024 * 1024)
            return jsonify({"error": f"Media payload exceeds {limit_mb} MB ceiling"}), 413

        detected_mime = detect_binary_media_mime(raw_bytes)
        if detected_mime is None:
            return jsonify({"error": "Unsupported media type; expected JPEG, PNG, or WebP"}), 415

        media_input = [
            classifier.build_media_part(raw_bytes, detected_mime),
            "Assess this image payload for compliance.",
        ]
        digest = verdict_store.compute_media_digest(raw_bytes)
        return _resolve_with_cache(
            digest,
            media_input,
            composer.compose_media_directive(),
            MediaAssessmentPayload,
        )

    @flask_app.get("/v1/telemetry/counters")
    def telemetry_counters_endpoint() -> tuple[Response, int]:
        return jsonify({"vertex_invocations": classifier.upstream_invocation_count}), 200

    @flask_app.errorhandler(413)
    def handle_oversized_payload(_exc: Any) -> tuple[Response, int]:
        limit_mb = active_settings.media_bytes_ceiling // (1024 * 1024)
        return jsonify({"error": f"Request entity exceeds {limit_mb} MB ceiling"}), 413

    return flask_app


application = create_http_application()

if __name__ == "__main__":
    listen_port = int(os.environ.get("PORT", "8080"))
    application.run(host="0.0.0.0", port=listen_port)
