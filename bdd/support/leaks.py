"""Finding private details in text: what the privacy checks look for.

``details`` is what a poster typed: email, phone, and where they apply the
microchip number, the secret mark and the exact pin (lat, lng). Every form in
which such a detail could show up is looked for: the phone as typed, as
digits, in the international form; the coordinates to 6 and 5 decimals.
"""

# A Croatian number's area or network code ("091").
AREA_CODE_DIGITS = 3
# Three words from inside the secret mark, not its first or last two.
SECRET_MARK_PART = slice(-5, -2)


def private_strings(details: dict) -> dict[str, str]:
    found = {"email": details["email"], "email name": details["email"].split("@")[0]}
    if details.get("phone"):
        digits = "".join(c for c in details["phone"] if c.isdigit())
        found.update(
            {
                "phone as typed": details["phone"],
                "phone digits": digits,
                "phone without area code": digits[AREA_CODE_DIGITS:],
                "phone end": details["phone"].split(" ", 1)[1],
                "phone international": "385" + digits[1:],
            }
        )
    if details.get("microchip"):
        found["microchip"] = details["microchip"]
    if details.get("secret mark"):
        found["secret mark"] = details["secret mark"]
        found["part of the secret mark"] = " ".join(
            details["secret mark"].split()[SECRET_MARK_PART]
        )
    if details.get("exact"):
        lat, lng = details["exact"]
        found.update(
            {
                "exact latitude": f"{lat:.6f}",
                "exact longitude": f"{lng:.6f}",
                "exact latitude, 5 decimals": f"{lat:.6f}"[:-1],
                "exact longitude, 5 decimals": f"{lng:.6f}"[:-1],
            }
        )
    return found


def leaks(details: dict, text: str) -> list[str]:
    """Names of the private details that appear in ``text``."""
    return [name for name, value in private_strings(details).items() if value in text]
