# Google Maps Scraper

A Python script that scrapes business listings from Google Maps search results using Playwright.

## Extracted Fields

| Field    | Description                  |
|----------|------------------------------|
| name     | Business name                |
| address  | Street address               |
| phone    | Phone number                 |
| website  | Website URL                  |
| rating   | Star rating (e.g. 4.5)      |
| reviews  | Number of reviews            |
| category | Business category            |
| url      | Google Maps listing URL      |

## Setup

```bash
pip install -r requirements.txt
playwright install chromium
```

## Usage

```bash
# Basic search (saves to results.csv)
python google_maps_scraper.py "restaurants in New York"

# Limit to 50 results, save as JSON
python google_maps_scraper.py "plumbers in Chicago" --max 50 --output results.json

# Run with visible browser window
python google_maps_scraper.py "coffee shops in Seattle" --headed
```

### Arguments

| Argument        | Description                                      | Default       |
|-----------------|--------------------------------------------------|---------------|
| `query`         | Search query (required)                          | —             |
| `--max`         | Maximum number of results to scrape              | 20            |
| `--output, -o`  | Output file path (.csv or .json)                 | results.csv   |
| `--headed`      | Show the browser window while scraping           | off           |

## Notes

- Google Maps loads results dynamically, so the scraper scrolls the results panel to load more listings before extracting data.
- The scraper clicks into each listing to get full details (address, phone, website), then navigates back to the results list.
- Running in headless mode is faster but `--headed` can be useful for debugging.
- Google may rate-limit or block automated requests. Use reasonable `--max` values and consider adding delays between runs.
