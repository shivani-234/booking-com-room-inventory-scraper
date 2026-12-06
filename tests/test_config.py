
"""Tests for the Phase 4 YAML configuration."""

from scraper.config import load_config


def test_configuration_loads():
    """The YAML configuration should load successfully."""

    config = load_config()

    assert config["project"]["name"]
    assert config["project"]["property_name"]
    assert config["project"]["property_url"]


def test_search_settings_match_assignment():
    """Check the required booking search settings."""

    config = load_config()
    search = config["search"]

    assert search["days_to_check"] == 30
    assert search["nights"] == 1
    assert search["adults"] == 2
    assert search["children"] == 0
    assert search["rooms"] == 1
    assert search["currency"] == "INR"
    assert search["language"] == "en-gb"


def test_scraper_limits_are_safe():
    """Check the minimum delay and retry limit."""

    config = load_config()
    scraper = config["scraping"]

    assert scraper["minimum_delay_seconds"] >= 3
    assert scraper["max_attempts_per_date"] == 3
    assert scraper["page_timeout_ms"] > 0


def test_output_configuration_exists():
    """Check that output paths are configured."""

    config = load_config()

    assert config["output"]["directory"]
    assert config["output"]["filename_prefix"]
    assert config["output"]["log_directory"]


def test_selectors_section_exists():
    """Check that the selector configuration is present."""

    config = load_config()

    assert "room_container" in config["selectors"]
    assert "room_name" in config["selectors"]
    assert "availability_text" in config["selectors"]
    assert "price" in config["selectors"]
