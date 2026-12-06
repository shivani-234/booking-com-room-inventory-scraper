
"""Extract room-category information from one rendered listing page."""

import re
from decimal import Decimal, InvalidOperation


def clean_text(value):
    """Normalize whitespace in visible text."""

    if value is None:
        return ""

    return " ".join(str(value).split())


def parse_explicit_room_count(text):
    """
    Extract a room count only when the page explicitly states it.

    Examples:
        2 rooms available
        1 room left
        Only 3 rooms left

    A guest count or a bare number is not accepted.
    """

    text = clean_text(text).lower()

    patterns = [
        r"\b(\d+)\s+rooms?\s+available\b",
        r"\b(\d+)\s+rooms?\s+left\b",
        r"\bonly\s+(\d+)\s+rooms?\s+left\b",
    ]

    for pattern in patterns:
        match = re.search(pattern, text)

        if match:
            return int(match.group(1))

    return None


def parse_inr_price(text):
    """
    Extract an INR price from text.

    Returns None if no valid INR price is found.
    """

    text = clean_text(text)

    if not text:
        return None

    # Support the rupee symbol and the text INR.
    match = re.search(
        r"(?:₹|INR)\s*([0-9][0-9,]*(?:\.[0-9]{1,2})?)",
        text,
        flags=re.IGNORECASE,
    )

    if not match:
        return None

    try:
        value = Decimal(match.group(1).replace(",", ""))

        if value <= 0:
            return None

        return float(value)

    except InvalidOperation:
        return None


def parse_quantity_options(options):
    """
    Convert dropdown values into positive selectable room quantities.

    Booking.com's dropdown includes 0 as its first option.
    Zero is not counted as an available quantity.
    """

    quantities = []

    for option in options or []:
        try:
            quantity = int(str(option).strip())

            if quantity > 0:
                quantities.append(quantity)

        except (TypeError, ValueError):
            continue

    return sorted(set(quantities))


def classify_room(
    availability_text="",
    sold_out=False,
    quantity_options=None,
    allow_quantity_selector_count=False,
    quantity_selector_may_be_capped=False,
):
    """
    Classify room availability using the available evidence.

    Evidence priority:
    1. Explicit sold-out evidence.
    2. Explicit room-availability count.
    3. Positive selectable quantity options, if enabled.
    4. Unknown availability.

    A dropdown maximum is not guaranteed to equal the hotel's
    complete inventory. The result is marked as potentially capped
    when the configuration says it may be capped.
    """

    availability_text = clean_text(availability_text)
    lower_text = availability_text.lower()

    sold_out_phrases = [
        "sold out",
        "fully booked",
        "no rooms available",
        "not available",
        "unavailable",
    ]

    # Check for explicit sold-out evidence first.
    if sold_out or any(
        phrase in lower_text for phrase in sold_out_phrases
    ):
        return {
            "rooms_available": 0,
            "availability_source": "explicit_sold_out_evidence",
            "status": "sold_out",
            "is_capped": False,
        }

    # An explicit count is stronger evidence than a dropdown.
    explicit_count = parse_explicit_room_count(availability_text)

    if explicit_count is not None:
        if explicit_count > 0:
            return {
                "rooms_available": explicit_count,
                "availability_source": "explicit_availability_text",
                "status": "ok",
                "is_capped": False,
            }

        return {
            "rooms_available": 0,
            "availability_source": "explicit_availability_text",
            "status": "sold_out",
            "is_capped": False,
        }

    # Use the dropdown only when explicitly enabled in configuration.
    if allow_quantity_selector_count:
        numeric_options = parse_quantity_options(quantity_options)

        if numeric_options:
            maximum = max(numeric_options)

            return {
                "rooms_available": maximum,
                "availability_source": (
                    "quantity_dropdown_max_selectable"
                ),
                "status": "ok",
                "is_capped": bool(
                    quantity_selector_may_be_capped
                ),
            }

        # A dropdown with no positive options is not enough by itself
        # to prove that the room is sold out.
        return {
            "rooms_available": None,
            "availability_source": "quantity_dropdown_no_positive_options",
            "status": "error",
            "is_capped": False,
        }

    # Never convert missing or unverified information into zero.
    return {
        "rooms_available": None,
        "availability_source": "not_explicitly_available",
        "status": "error",
        "is_capped": False,
    }


def minimum_price(values):
    """Return the lowest valid price, or None if no price was found."""

    valid = []

    for value in values:
        if value is not None:
            valid.append(value)

    return min(valid) if valid else None
