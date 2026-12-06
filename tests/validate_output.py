
"""
Validate the Booking.com room inventory CSV.

Checks:
- Expected date coverage
- Missing room categories
- Duplicate room/date combinations
- Missing prices and quantities
- Invalid status values
- Estimated or capped quantities

This script does not modify the original CSV.
"""

import csv
import sys
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
OUTPUT_DIR = PROJECT_ROOT / "data" / "output"

REQUIRED_COLUMNS = [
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

VALID_STATUSES = {
    "ok",
    "sold_out",
    "no_rooms_listed",
    "error",
}


def find_latest_csv():
    """Find the most recently generated inventory CSV."""
    files = list(OUTPUT_DIR.glob("room_inventory_*.csv"))

    if not files:
        raise FileNotFoundError(
            f"No inventory CSV found in {OUTPUT_DIR}"
        )

    return max(files, key=lambda file: file.stat().st_mtime)


def load_csv(csv_path):
    """Load the CSV and verify its required columns."""
    with csv_path.open(
        "r",
        newline="",
        encoding="utf-8-sig",
    ) as file:

        reader = csv.DictReader(file)

        missing_columns = [
            column
            for column in REQUIRED_COLUMNS
            if column not in (reader.fieldnames or [])
        ]

        if missing_columns:
            raise ValueError(
                f"Missing CSV columns: {missing_columns}"
            )

        return list(reader)


def validate_records(records):
    """Run quality checks and print a report."""

    problems = []
    warnings = []

    status_counts = Counter()
    date_counts = Counter()
    room_date_pairs = Counter()

    capped_records = 0
    missing_prices = 0
    missing_room_names = 0
    missing_quantities = 0

    for row_number, row in enumerate(records, start=2):

        checkin = row["checkin_date"].strip()
        checkout = row["checkout_date"].strip()
        room_name = row["room_category"].strip()
        status = row["status"].strip()
        quantity = row["rooms_available"].strip()
        price = row["min_price_inr"].strip()

        status_counts[status] += 1

        # Validate date format.
        try:
            checkin_date = date.fromisoformat(checkin)
            checkout_date = date.fromisoformat(checkout)
            date_counts[checkin] += 1

            if checkout_date != checkin_date + timedelta(days=1):
                problems.append(
                    f"Row {row_number}: checkout is not one night "
                    "after check-in."
                )

        except ValueError:
            problems.append(
                f"Row {row_number}: invalid check-in or checkout date."
            )
            continue

        # Check allowed statuses.
        if status not in VALID_STATUSES:
            problems.append(
                f"Row {row_number}: unknown status '{status}'."
            )

        # Check room name.
        if not room_name:
            missing_room_names += 1

            if status not in {"no_rooms_listed", "error"}:
                problems.append(
                    f"Row {row_number}: room category is missing "
                    f"but status is '{status}'."
                )

        # Check quantity.
        if quantity:
            try:
                if int(quantity) < 0:
                    problems.append(
                        f"Row {row_number}: negative room quantity."
                    )
            except ValueError:
                problems.append(
                    f"Row {row_number}: invalid room quantity '{quantity}'."
                )
        else:
            missing_quantities += 1

            if status == "ok":
                problems.append(
                    f"Row {row_number}: status is ok but quantity is missing."
                )

        # Check price.
        if price:
            try:
                if float(price) < 0:
                    problems.append(
                        f"Row {row_number}: negative price."
                    )
            except ValueError:
                problems.append(
                    f"Row {row_number}: invalid price '{price}'."
                )
        else:
            missing_prices += 1

            if status == "ok":
                warnings.append(
                    f"Row {row_number}: available room has no parsed price."
                )

        # Check whether quantity is capped/estimated.
        if row["is_capped"].strip().lower() in {"true", "1", "yes"}:
            capped_records += 1

        # Identify duplicate room/date records.
        if room_name:
            key = (checkin, room_name)
            room_date_pairs[key] += 1

    for key, count in room_date_pairs.items():
        if count > 1:
            problems.append(
                f"Duplicate room/date record: {key} appears {count} times."
            )

    return {
        "problems": problems,
        "warnings": warnings,
        "status_counts": status_counts,
        "date_counts": date_counts,
        "capped_records": capped_records,
        "missing_prices": missing_prices,
        "missing_room_names": missing_room_names,
        "missing_quantities": missing_quantities,
    }


def main():

    try:
        csv_path = find_latest_csv()
        records = load_csv(csv_path)

    except Exception as error:
        print("VALIDATION COULD NOT START")
        print(type(error).__name__, "-", error)
        sys.exit(1)

    report = validate_records(records)

    print("=" * 65)
    print("BOOKING.COM CSV VALIDATION REPORT")
    print("=" * 65)

    print("\nCSV file:", csv_path.name)
    print("Total records:", len(records))
    print("Unique check-in dates:", len(report["date_counts"]))

    print("\nSTATUS SUMMARY")
    for status, count in sorted(report["status_counts"].items()):
        print(f"{status}: {count}")

    print("\nDATA QUALITY SUMMARY")
    print("Missing room names:", report["missing_room_names"])
    print("Missing quantities:", report["missing_quantities"])
    print("Missing prices:", report["missing_prices"])
    print("Capped/estimated quantity records:", report["capped_records"])

    print("\nDATE COVERAGE")
    for checkin, count in sorted(report["date_counts"].items()):
        print(f"{checkin}: {count} record(s)")

    print("\nPROBLEMS")
    if report["problems"]:
        for problem in report["problems"]:
            print("-", problem)
    else:
        print("No structural problems detected.")

    print("\nWARNINGS")
    if report["warnings"]:
        for warning in report["warnings"]:
            print("-", warning)
    else:
        print("No price warnings.")

    # Save a text report for project documentation.
    report_file = (
        PROJECT_ROOT
        / "data"
        / "output"
        / "validation_report.txt"
    )

    report_file.parent.mkdir(parents=True, exist_ok=True)

    with report_file.open("w", encoding="utf-8") as file:
        file.write("BOOKING.COM CSV VALIDATION REPORT\n")
        file.write("=" * 50 + "\n")
        file.write(f"CSV file: {csv_path.name}\n")
        file.write(f"Total records: {len(records)}\n")
        file.write(
            f"Unique check-in dates: {len(report['date_counts'])}\n"
        )

        file.write("\nPROBLEMS\n")
        for item in report["problems"]:
            file.write(f"- {item}\n")

        file.write("\nWARNINGS\n")
        for item in report["warnings"]:
            file.write(f"- {item}\n")

    print("\nValidation report saved:")
    print(report_file)

    print("\n" + "=" * 65)
    print("VALIDATION FINISHED")
    print("=" * 65)


if __name__ == "__main__":
    main()
