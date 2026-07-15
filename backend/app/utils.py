"""
Utility functions.
"""

import re
import unicodedata


def slugify(text: str) -> str:
    """
    Convert a string to a URL-friendly slug.
    e.g. "My Payment Service" -> "my-payment-service"
    """
    # Normalize unicode characters
    text = unicodedata.normalize("NFKD", text)
    # Convert to lowercase
    text = text.lower()
    # Replace spaces and underscores with hyphens
    text = re.sub(r"[\s_]+", "-", text)
    # Remove non-alphanumeric characters (except hyphens)
    text = re.sub(r"[^a-z0-9-]", "", text)
    # Remove leading/trailing hyphens and collapse multiples
    text = re.sub(r"-+", "-", text).strip("-")
    return text
