"""Privacy layer for RootFix: redacts PII (names, phone numbers, addresses) before any analysis."""
import re
from typing import Dict, List, Tuple

# Regex patterns for Indian phone numbers, emails, Aadhaar-like numbers, addresses, and common name prefixes
PHONE_PATTERN = re.compile(
    r"(?:\+?91[\s\-]?)?(?:\(?0?\d{2,4}\)?[\s\-]?)?\b[6-9]\d{4}[\s\-]?\d{5}\b"
)
EMAIL_PATTERN = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")

# Addresses: H.No / House No / Plot / Flat / Ward / Gali / Mohalla / Near ...
ADDRESS_PATTERN = re.compile(
    r"(?i)(?:\b(?:H\.?\s*No\.?|House\s*No\.?|Plot\s*No\.?|Flat\s*No\.?|Door\s*No\.?|Makan\s*No\.?|Ward\s*No\.?|Gali\s*No\.?|Lane\s*No\.?)\s*[:#\-]?\s*[A-Za-z0-9/\-]+(?:\s*,\s*[A-Za-z0-9\s\.\-]+){0,3})"
    r"|(?:\b(?:Near|Opp\.?|Opposite|Behind|Beside)\s+[A-Z][A-Za-z0-9\s]{2,25}(?:Temple|Mandir|Masjid|Mosque|School|Hospital|Chowk|Chauraha|Market|Bazar|Park|Station))"
    r"|(?:\b[A-Z][a-z]+(?:\s+[A-Z][a-z]+)?\s+(?:Nagar|Colony|Vihar|Puram|Enclave|Mohalla|Tola|Basti)\b)"
)

# Names introduced by common cues in English, Hindi, Hinglish
NAME_CUE_PATTERN = re.compile(
    r"(?i)\b(?:my name is|i am|this is|complainant|applicant|officer|mr\.?|mrs\.?|ms\.?|shri|smt\.?|mera naam|naam|submitted by|filed by|contact)\s*[:\-]?\s*([A-Z][a-z]+(?:\s+[A-Z][a-z]+){0,2})"
)

# Common Indian synthetic first+last name pairs that may appear without cues
COMMON_NAMES = [
    "Ramesh Kumar", "Sunita Devi", "Anil Verma", "Priya Sharma", "Suresh Yadav",
    "Meena Kumari", "Rajesh Gupta", "Kavita Singh", "Manoj Tiwari", "Rekha Mishra",
    "Vikash Patel", "Pooja Chauhan", "Amitabh Dubey", "Geeta Pandey", "Sanjay Maurya",
    "Neha Srivastava", "Deepak Rawat", "Asha Shukla", "Rakesh Kashyap", "Seema Nishad",
    "रमेश कुमार", "सुनीता देवी", "अनिल वर्मा", "राजेश गुप्ता", "मीना कुमारी",
]
COMMON_NAME_PATTERN = re.compile(
    r"\b(?:" + "|".join(re.escape(n) for n in COMMON_NAMES) + r")\b"
)


def redact_pii(text: str) -> Tuple[str, List[Dict[str, str]]]:
    """
    Redact phone numbers, emails, addresses, and personal names from grievance text.
    Returns (redacted_text, list_of_redactions).
    """
    if not text:
        return "", []

    redactions: List[Dict[str, str]] = []
    result = text

    def _replace(pattern: re.Pattern, label: str, current: str, group_idx: int = 0) -> str:
        def _sub(match: re.Match) -> str:
            if group_idx == 0:
                original = match.group(0)
                redactions.append({"type": label, "original": original, "replacement": f"[{label}]"})
                return f"[{label}]"
            else:
                full = match.group(0)
                target = match.group(group_idx)
                redactions.append({"type": label, "original": target, "replacement": f"[{label}]"})
                return full.replace(target, f"[{label}]")
        return pattern.sub(_sub, current)

    result = _replace(PHONE_PATTERN, "PHONE", result)
    result = _replace(EMAIL_PATTERN, "EMAIL", result)
    result = _replace(ADDRESS_PATTERN, "ADDRESS", result)
    result = _replace(COMMON_NAME_PATTERN, "NAME", result)
    result = _replace(NAME_CUE_PATTERN, "NAME", result, group_idx=1)

    return result, redactions


def get_privacy_demo_examples() -> List[Dict]:
    """Return representative before/after privacy redaction examples for the UI."""
    samples = [
        "My name is Ramesh Kumar, phone 9876543210. H.No. 42, Gandhi Nagar, Near Shiv Temple. Water supply is dirty and low pressure for 5 days.",
        "Sunita Devi (mob: +91 98123-45678) Plot No. 18, Shastri Colony se bol rahi hoon — bijli 3 din se nahi aa rahi hai.",
        "Complainant: Manoj Tiwari, 9765432109, Ward No. 7, Patel Nagar. Ration dealer extra paisa maang raha hai aur poora anaj nahi de raha.",
    ]
    examples = []
    for raw in samples:
        redacted, items = redact_pii(raw)
        examples.append({
            "before": raw,
            "after": redacted,
            "redacted_count": len(items),
            "entities": [i["type"] for i in items],
        })
    return examples
