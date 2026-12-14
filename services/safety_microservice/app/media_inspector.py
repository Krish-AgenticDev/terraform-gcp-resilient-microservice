"""Binary magic-byte verification ensuring uploaded payloads match approved image formats."""

from dataclasses import dataclass


@dataclass(frozen=True)
class BinaryHeaderRule:
    """Associates a leading byte sequence signature with its canonical MIME label."""

    offset: int
    signature: bytes
    mime_label: str


APPROVED_IMAGE_SIGNATURES: tuple[BinaryHeaderRule, ...] = (
    BinaryHeaderRule(offset=0, signature=b"\xff\xd8\xff", mime_label="image/jpeg"),
    BinaryHeaderRule(offset=0, signature=b"\x89PNG\r\n\x1a\n", mime_label="image/png"),
    BinaryHeaderRule(offset=8, signature=b"WEBP", mime_label="image/webp"),
)


def detect_binary_media_mime(payload_bytes: bytes) -> str | None:
    """Inspect magic-byte offsets rather than trusting client filenames or MIME headers."""
    if not payload_bytes:
        return None
    for rule in APPROVED_IMAGE_SIGNATURES:
        end_idx = rule.offset + len(rule.signature)
        if len(payload_bytes) >= end_idx and payload_bytes[rule.offset:end_idx] == rule.signature:
            if rule.mime_label == "image/webp" and not payload_bytes.startswith(b"RIFF"):
                continue
            return rule.mime_label
    return None
