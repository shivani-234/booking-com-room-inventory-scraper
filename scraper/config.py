"""Load and validate the YAML scraper configuration."""

from pathlib import Path
import yaml


PROJECT_ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = PROJECT_ROOT / "configuration" / "config.yaml"


class ConfigurationError(Exception):
    """Raised when the project configuration is incomplete or invalid."""


def load_config():
    """Read the YAML configuration and return it as a dictionary."""

    if not CONFIG_PATH.exists():
        raise ConfigurationError(
            f"Configuration file not found: {CONFIG_PATH}"
        )

    with CONFIG_PATH.open("r", encoding="utf-8") as file:
        config = yaml.safe_load(file)

    if not isinstance(config, dict):
        raise ConfigurationError("Configuration must be a YAML mapping.")

    required_sections = ["project", "search", "scraping", "selectors", "output"]

    for section in required_sections:
        if section not in config:
            raise ConfigurationError(
                f"Missing configuration section: {section}"
            )

    project_url = config["project"].get("property_url", "")
    if not project_url.startswith("https://www.booking.com/"):
        raise ConfigurationError(
            "project.property_url must be a Booking.com HTTPS URL."
        )

    search = config["search"]

    if int(search.get("days_to_check", 0)) < 1:
        raise ConfigurationError("days_to_check must be at least 1.")

    if int(search.get("nights", 0)) < 1:
        raise ConfigurationError("nights must be at least 1.")

    if int(config["scraping"].get("max_attempts_per_date", 0)) != 3:
        raise ConfigurationError(
            "This assignment configuration must allow exactly 3 attempts per date."
        )

    if float(config["scraping"].get("minimum_delay_seconds", 0)) < 3:
        raise ConfigurationError(
            "minimum_delay_seconds must be at least 3."
        )

    return config


def validate_selectors(config):
    """Ensure the minimum selectors needed for room extraction exist."""

    selectors = config["selectors"]

    required = ["room_container", "room_name"]

    missing = [
        name for name in required
        if not str(selectors.get(name, "")).strip()
    ]

    if missing:
        raise ConfigurationError(
            "Verified CSS selectors are missing: "
            + ", ".join(missing)
            + ". Complete Phase 3 selector research before scraping."
        )