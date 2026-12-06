"""Run the configured one-property, 30-date room inventory scrape."""

import asyncio
import csv
import re
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode

from playwright.async_api import async_playwright

from scraper.config import PROJECT_ROOT
from scraper.extractor import (
    clean_text,
    classify_room,
    parse_inr_price,
    minimum_price,
)


CSV_COLUMNS = [
    "scrape_timestamp",
    "checkin_date",
    "checkout_date",
    "room_category",
    "rooms_available",
    "availability_source",
    "min_price_inr",
    "status",
    "room_type_id",
    "scarcity_message",
    "is_capped",
    "rate_plan_count",
    "error_detail",
]

CHALLENGE_PHRASES = [
    "captcha",
    "verify you are human",
    "unusual traffic",
    "automated requests",
    "robot check",
    "access denied",
]


class AccessChallengeError(Exception):
    """Raised when the page appears to show an access challenge."""


def build_booking_url(base_url, checkin, checkout, search):
    """Add the requested public search parameters to the hotel URL."""

    parts = urlsplit(base_url)

    query = dict(parse_qsl(parts.query, keep_blank_values=True))

    query.update({
        "checkin": checkin,
        "checkout": checkout,
        "group_adults": str(search["adults"]),
        "group_children": str(search["children"]),
        "no_rooms": str(search["rooms"]),
        "selected_currency": search["currency"],
        "lang": search["language"],
    })

    return urlunsplit((
        parts.scheme,
        parts.netloc,
        parts.path,
        urlencode(query),
        parts.fragment,
    ))


def make_row(
    scrape_timestamp,
    checkin,
    checkout,
    room_category="",
    rooms_available=None,
    availability_source="",
    min_price_inr=None,
    status="error",
    room_type_id="",
    scarcity_message="",
    is_capped=False,
    rate_plan_count=None,
    error_detail="",
):
    """Create a row using the exact assignment CSV schema."""

    return {
        "scrape_timestamp": scrape_timestamp,
        "checkin_date": checkin,
        "checkout_date": checkout,
        "room_category": room_category,
        "rooms_available": rooms_available,
        "availability_source": availability_source,
        "min_price_inr": min_price_inr,
        "status": status,
        "room_type_id": room_type_id,
        "scarcity_message": scarcity_message,
        "is_capped": is_capped,
        "rate_plan_count": rate_plan_count,
        "error_detail": error_detail,
    }


async def read_optional_text(container, selector):
    """Read text from the first matching child, if configured."""

    if not selector:
        return ""

    locator = container.locator(selector).first

    try:
        if await locator.count() == 0:
            return ""

        return clean_text(await locator.inner_text(timeout=2000))

    except Exception:
        return ""


async def read_optional_attribute(container, selector, attribute):
    """Read an optional attribute from the first matching child."""

    if not selector:
        return ""

    locator = container.locator(selector).first

    try:
        if await locator.count() == 0:
            return ""

        value = await locator.get_attribute(attribute, timeout=2000)
        return value or ""

    except Exception:
        return ""


async def read_quantity_options(container, selector):
    """Read numeric option values from a configured select element."""

    if not selector:
        return []

    locator = container.locator(selector).first

    try:
        if await locator.count() == 0:
            return []

        return await locator.locator("option").evaluate_all(
            """
            options => options
                .filter(option => !option.disabled)
                .map(option => option.value || option.textContent.trim())
            """
        )

    except Exception:
        return []


async def check_for_access_challenge(page):
    """Stop if visible page text contains a known challenge phrase."""

    text = (await page.locator("body").inner_text()).lower()

    found = [
        phrase for phrase in CHALLENGE_PHRASES
        if phrase in text
    ]

    if found:
        raise AccessChallengeError(
            "Possible access challenge detected: " + ", ".join(found)
        )


async def extract_date_rows(
    page,
    url,
    checkin,
    checkout,
    config,
    scrape_timestamp,
):
    """Open one date and extract all room-category rows."""

    settings = config["scraping"]
    selectors = config["selectors"]
    search = config["search"]

    response = await page.goto(
        url,
        wait_until="domcontentloaded",
        timeout=int(settings["page_timeout_ms"]),
    )

    if response and response.status >= 400:
        raise RuntimeError(
            f"HTTP response status {response.status}"
        )

    await page.wait_for_timeout(
        int(settings["post_load_wait_ms"])
    )

    await check_for_access_challenge(page)

    room_locator = page.locator(selectors["room_container"])
    room_count = await room_locator.count()

    if room_count == 0:
        return [
            make_row(
                scrape_timestamp,
                checkin,
                checkout,
                status="no_rooms_listed",
                availability_source="room_container_not_found",
                error_detail=(
                    "Page loaded, but the configured room-container "
                    "selector returned no elements."
                ),
            )
        ]

    rows = []

    for index in range(room_count):
        container = room_locator.nth(index)

        room_name = await read_optional_text(
            container,
            selectors.get("room_name", ""),
        )

        if not room_name:
            # Do not create a fake room category. This date will be
            # marked as an extraction error if no usable categories exist.
            continue

        availability_text = await read_optional_text(
            container,
            selectors.get("availability_text", ""),
        )

        sold_out_text = await read_optional_text(
            container,
            selectors.get("sold_out_indicator", ""),
        )

        sold_out = bool(sold_out_text)

        if sold_out_text:
            availability_text = (
                availability_text + " " + sold_out_text
            ).strip()

        quantity_options = await read_quantity_options(
            container,
            selectors.get("quantity_selector", ""),
        )

        availability = classify_room(
            availability_text=availability_text,
            sold_out=sold_out,
            quantity_options=quantity_options,
            allow_quantity_selector_count=bool(
                settings.get("allow_quantity_selector_count", False)
            ),
            quantity_selector_may_be_capped=bool(
                selectors.get("quantity_selector_may_be_capped", False)
            ),
        )

        room_id = await read_optional_attribute(
            container,
            selectors.get("room_id", ""),
            selectors.get("room_id_attribute", "data-room-id"),
        )

        if not room_id and selectors.get("room_id"):
            room_id = await read_optional_text(
                container,
                selectors["room_id"],
            )

        scarcity_message = await read_optional_text(
            container,
            selectors.get("scarcity_message", ""),
        )

        # Extract all prices belonging to this room container.
        price_values = []

        price_selector = selectors.get("price", "")

        if price_selector:
            price_locator = container.locator(price_selector)

            for price_index in range(await price_locator.count()):
                price_text = clean_text(
                    await price_locator.nth(price_index).inner_text()
                )
                parsed_price = parse_inr_price(price_text)

                if parsed_price is not None:
                    price_values.append(parsed_price)

        price = minimum_price(price_values)

        rate_plan_count = None
        rate_plan_selector = selectors.get("rate_plan", "")

        if rate_plan_selector:
            rate_plan_count = await container.locator(
                rate_plan_selector
            ).count()

        error_detail = ""

        if availability["status"] == "error":
            error_detail = (
                "Room category was found, but no reliable positive "
                "availability count or sold-out evidence was identified."
            )

        rows.append(
            make_row(
                scrape_timestamp=scrape_timestamp,
                checkin=checkin,
                checkout=checkout,
                room_category=room_name,
                rooms_available=availability["rooms_available"],
                availability_source=availability["availability_source"],
                min_price_inr=price,
                status=availability["status"],
                room_type_id=room_id,
                scarcity_message=scarcity_message,
                is_capped=availability["is_capped"],
                rate_plan_count=rate_plan_count,
                error_detail=error_detail,
            )
        )

    if not rows:
        return [
            make_row(
                scrape_timestamp,
                checkin,
                checkout,
                status="error",
                availability_source="room_name_not_extracted",
                error_detail=(
                    "Room containers were found, but no room names "
                    "could be extracted with the configured selector."
                ),
            )
        ]

    return rows


def write_csv(rows, output_path):
    """Write all collected rows using the required column order."""

    output_path.parent.mkdir(parents=True, exist_ok=True)

    with output_path.open(
        "w",
        newline="",
        encoding="utf-8-sig",
    ) as file:
        writer = csv.DictWriter(
            file,
            fieldnames=CSV_COLUMNS,
        )
        writer.writeheader()
        writer.writerows(rows)


def local_today(timezone_name):
    """Return the current date in the configured local timezone."""

    return datetime.now(ZoneInfo(timezone_name)).date()


async def run_scraper(config):
    """Run the configured date range and write CSV results."""

    project = config["project"]
    search = config["search"]
    settings = config["scraping"]
    selectors = config["selectors"]
    output = config["output"]

    timezone_name = search["timezone"]
    today = local_today(timezone_name)

    scrape_timestamp = datetime.now(
        ZoneInfo(timezone_name)
    ).isoformat(timespec="seconds")

    output_dir = PROJECT_ROOT / output["directory"]
    log_dir = PROJECT_ROOT / output["log_directory"]

    output_dir.mkdir(parents=True, exist_ok=True)
    log_dir.mkdir(parents=True, exist_ok=True)

    run_id = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_path = (
        output_dir
        / f"{output['filename_prefix']}_{run_id}.csv"
    )
    log_path = log_dir / f"scraper_{run_id}.log"

    all_rows = []
    previous_page_load = None
    stop_after_challenge = False

    def log(message):
        line = f"{datetime.now().isoformat()} {message}"
        print(line)

        with log_path.open("a", encoding="utf-8") as file:
            file.write(line + "\n")

    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(
            headless=bool(settings["headless"])
        )

        context = await browser.new_context(
            locale=search["locale"],
            timezone_id=timezone_name,
        )

        page = await context.new_page()

        try:
            for day_offset in range(int(search["days_to_check"])):
                checkin_date = today + timedelta(days=day_offset + 1)
                checkout_date = checkin_date + timedelta(
                    days=int(search["nights"])
                )

                checkin = checkin_date.isoformat()
                checkout = checkout_date.isoformat()

                url = build_booking_url(
                    project["property_url"],
                    checkin,
                    checkout,
                    search,
                )

                log(
                    f"START_DATE checkin={checkin} "
                    f"checkout={checkout}"
                )

                date_rows = None
                last_error = ""

                for attempt in range(
                    1,
                    int(settings["max_attempts_per_date"]) + 1,
                ):
                    # Ensure at least the configured delay between
                    # successive page navigations.
                    if previous_page_load is not None:
                        elapsed = (
                            asyncio.get_running_loop().time()
                            - previous_page_load
                        )
                        delay = max(
                            0,
                            float(settings["minimum_delay_seconds"])
                            - elapsed,
                        )

                        if delay:
                            await asyncio.sleep(delay)

                    previous_page_load = (
                        asyncio.get_running_loop().time()
                    )

                    try:
                        log(
                            f"ATTEMPT {attempt} "
                            f"checkin={checkin}"
                        )

                        date_rows = await extract_date_rows(
                            page=page,
                            url=url,
                            checkin=checkin,
                            checkout=checkout,
                            config=config,
                            scrape_timestamp=scrape_timestamp,
                        )

                        log(
                            f"DATE_COMPLETED checkin={checkin} "
                            f"rows={len(date_rows)}"
                        )
                        break

                    except AccessChallengeError as error:
                        last_error = str(error)
                        log(
                            f"ACCESS_CHALLENGE checkin={checkin} "
                            f"detail={last_error}"
                        )
                        stop_after_challenge = True
                        break

                    except Exception as error:
                        last_error = (
                            f"{type(error).__name__}: {error}"
                        )
                        log(
                            f"ATTEMPT_FAILED checkin={checkin} "
                            f"attempt={attempt} detail={last_error}"
                        )

                if date_rows is not None:
                    all_rows.extend(date_rows)

                elif stop_after_challenge:
                    all_rows.append(
                        make_row(
                            scrape_timestamp,
                            checkin,
                            checkout,
                            status="error",
                            availability_source="access_challenge",
                            error_detail=last_error,
                        )
                    )
                    break

                else:
                    all_rows.append(
                        make_row(
                            scrape_timestamp,
                            checkin,
                            checkout,
                            status="error",
                            availability_source="page_inspection_failed",
                            error_detail=last_error,
                        )
                    )

            write_csv(all_rows, output_path)
            log(f"CSV_SAVED path={output_path}")
            log(f"TOTAL_ROWS {len(all_rows)}")

        finally:
            await context.close()
            await browser.close()

    return output_path


def main():
    """Load the configuration and start the asynchronous scraper."""

    from scraper.config import load_config, validate_selectors

    config = load_config()
    validate_selectors(config)

    return asyncio.run(run_scraper(config))