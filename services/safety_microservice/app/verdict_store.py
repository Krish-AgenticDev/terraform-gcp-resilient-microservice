"""Firestore-backed distributed verdict cache scoped by active governance policy."""

import hashlib
import time
from typing import Any

from google.cloud import firestore


class FirestoreVerdictStore:
    """Stores TTL-bounded classification decisions without persisting raw user media uploads."""

    COLLECTION_NAME = "safety_verdict_cache"

    def __init__(
        self,
        gcp_project_id: str,
        governance_mode: str,
        ttl_seconds: int = 3_600,
    ) -> None:
        self._db_client = firestore.Client(project=gcp_project_id)
        self._governance_mode = governance_mode
        self._ttl_seconds = ttl_seconds

    def compute_text_digest(self, raw_text: str) -> str:
        """Hash normalized text together with `governance_mode` to prevent stale cross-revision reads."""
        canonical = f"text:{self._governance_mode}:{raw_text.strip().lower()}".encode("utf-8")
        return hashlib.sha256(canonical).hexdigest()

    def compute_media_digest(self, payload_bytes: bytes) -> str:
        """Hash raw image bytes scoped by `governance_mode`; raw image blobs are never stored."""
        prefix = f"media:{self._governance_mode}:".encode("utf-8")
        return hashlib.sha256(prefix + payload_bytes).hexdigest()

    def fetch_cached_verdict(self, cache_digest: str) -> dict[str, Any] | None:
        """Return cached verdict dictionary when present and within TTL, otherwise `None`."""
        snapshot = self._db_client.collection(self.COLLECTION_NAME).document(cache_digest).get()
        if not snapshot.exists:
            return None

        record = snapshot.to_dict() or {}
        stored_epoch = float(record.get("persisted_epoch", 0.0))
        if (time.time() - stored_epoch) >= self._ttl_seconds:
            return None

        return {field: val for field, val in record.items() if field != "persisted_epoch"}

    def persist_verdict(self, cache_digest: str, verdict_payload: dict[str, Any]) -> None:
        """Upsert decision fields with current epoch timestamp for lazy TTL eviction."""
        document_body = {**verdict_payload, "persisted_epoch": time.time()}
        self._db_client.collection(self.COLLECTION_NAME).document(cache_digest).set(document_body)
