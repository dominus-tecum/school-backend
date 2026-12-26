import re

ETHIOPIA_PREFIX = "+251"


def normalize_phone(phone: str) -> str:
    digits = re.sub(r"\D", "", phone)
    if digits.startswith("251"):
        digits = digits[3:]
    elif digits.startswith("0"):
        digits = digits[1:]
    return f"{ETHIOPIA_PREFIX}{digits}"


def display_phone(phone: str) -> str:
    if phone.startswith(ETHIOPIA_PREFIX):
        local = phone[len(ETHIOPIA_PREFIX):]
        return f"0{local}"
    return phone