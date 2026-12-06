"""Project entry point."""

from scraper.config import (
    load_config,
    validate_selectors,
    ConfigurationError,
)
from scraper.runner import run_scraper
import asyncio


def main():
    try:
        config = load_config()
        validate_selectors(config)

        print("Configuration loaded.")
        print("Property:", config["project"]["property_name"])
        print("Starting room inventory scraper...")

        output_path = asyncio.run(run_scraper(config))

        print("\nScraping process completed.")
        print("CSV output:", output_path)

    except ConfigurationError as error:
        print("\nConfiguration problem:")
        print(error)

    except KeyboardInterrupt:
        print("\nScraping stopped by user.")

    except Exception as error:
        print("\nUnexpected error:")
        print(f"{type(error).__name__}: {error}")


if __name__ == "__main__":
    main()