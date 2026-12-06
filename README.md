# Booking.com Room Inventory Scraper



## Project Overview

A Python-based web scraper that uses Playwright to inspect room availability information on Booking.com.



## Configured Property

- Property: Heaven & Harmony, Tapovan

- Search Period: 30 days

- Stay Duration: 1 night

- Adults: 2

- Children: 0

- Rooms: 1

- Currency: INR

- Timezone: Asia/Kolkata



## Technologies

- Python

- Playwright

- PyYAML

- Pytest

- CSV

- Excel (XLSX)



## Installation



Create a virtual environment:



&#x20;   python -m venv .venv



Activate it:



&#x20;   .venv\\Scripts\\Activate.ps1



Install dependencies:



&#x20;   python -m pip install -r requirements.txt



Install Chromium:



&#x20;   python -m playwright install chromium



## Run the Project



&#x20;   python main.py



## Run Tests



&#x20;   python -m pytest tests -v



## Output

Generated files are stored in data/output/.



Logs are stored in logs/.



## Important Note

The quantity selector may be capped. Therefore, the collected quantity is an availability estimate and not confirmed total hotel inventory.



## Disclaimer

This project is intended for educational and technical demonstration purposes. Follow the website's applicable terms and conditions.

