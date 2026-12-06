from scraper.extractor import (
    clean_text,
    parse_explicit_room_count,
    parse_inr_price,
    classify_room,
    minimum_price,
)


def test_clean_text():
    assert clean_text("  Deluxe   Double Room  ") == (
        "Deluxe Double Room"
    )


def test_parse_explicit_room_count():
    assert parse_explicit_room_count(
        "Only 2 rooms left"
    ) == 2


def test_parse_single_room_count():
    assert parse_explicit_room_count(
        "1 room available"
    ) == 1


def test_no_explicit_count():
    assert parse_explicit_room_count(
        "Sleeps 2 adults"
    ) is None


def test_parse_inr_price():
    assert parse_inr_price("₹12,345 per night") == 12345.0


def test_parse_inr_price_without_currency():
    assert parse_inr_price("12,345 per night") is None


def test_sold_out_classification():
    result = classify_room(
        availability_text="Fully booked",
    )

    assert result["status"] == "sold_out"
    assert result["rooms_available"] == 0


def test_positive_availability():
    result = classify_room(
        availability_text="2 rooms available",
    )

    assert result["status"] == "ok"
    assert result["rooms_available"] == 2


def test_unknown_count_is_not_zero():
    result = classify_room(
        availability_text="Deluxe Double Room",
    )

    assert result["status"] == "error"
    assert result["rooms_available"] is None


def test_quantity_selector_is_disabled_by_default():
    result = classify_room(
        availability_text="",
        quantity_options=["1", "2", "3"],
    )

    assert result["rooms_available"] is None


def test_minimum_price():
    assert minimum_price([12000.0, 9500.0, None]) == 9500.0