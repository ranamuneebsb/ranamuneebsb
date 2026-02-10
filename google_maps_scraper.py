"""
Google Maps Scraper

Scrapes business listings from Google Maps search results using Playwright.
Extracts name, address, phone, website, rating, review count, and category.

Usage:
    python google_maps_scraper.py "restaurants in New York" --max 20
    python google_maps_scraper.py "plumbers in Chicago" --max 50 --output results.csv
"""

import argparse
import csv
import json
import re
import sys
import time

from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeout


def scroll_results_panel(page, panel_selector, max_scrolls=30, pause=1.5):
    """Scroll the results panel until no new results load."""
    previous_count = 0
    scrolls = 0

    while scrolls < max_scrolls:
        results = page.locator(f'{panel_selector} a[href*="google.com/maps/place"]')
        current_count = results.count()

        if current_count == previous_count and scrolls > 0:
            break

        previous_count = current_count

        # Scroll the results panel down
        page.evaluate(
            """(selector) => {
                const panel = document.querySelector(selector);
                if (panel) panel.scrollTop = panel.scrollHeight;
            }""",
            panel_selector,
        )
        time.sleep(pause)
        scrolls += 1

    return previous_count


def extract_text(element, selector, default=""):
    """Safely extract text from a child element."""
    try:
        child = element.locator(selector).first
        if child.count() > 0:
            return child.inner_text().strip()
    except Exception:
        pass
    return default


def scrape_listing_details(page, link, timeout=8000):
    """Click into a listing and scrape its detail panel."""
    data = {
        "name": "",
        "address": "",
        "phone": "",
        "website": "",
        "rating": "",
        "reviews": "",
        "category": "",
        "url": "",
    }

    try:
        link.click()
        # Wait for the detail panel to appear
        page.wait_for_selector('div[role="main"]', timeout=timeout)
        time.sleep(1.5)

        main = page.locator('div[role="main"]').first

        # Name
        name_el = main.locator("h1").first
        if name_el.count() > 0:
            data["name"] = name_el.inner_text().strip()

        # Rating and review count from the aria-label on the stars element
        try:
            stars_el = main.locator('span[role="img"]').first
            if stars_el.count() > 0:
                aria = stars_el.get_attribute("aria-label") or ""
                rating_match = re.search(r"([\d.]+)\s*star", aria, re.IGNORECASE)
                if rating_match:
                    data["rating"] = rating_match.group(1)
                review_match = re.search(r"([\d,]+)\s*review", aria, re.IGNORECASE)
                if review_match:
                    data["reviews"] = review_match.group(1).replace(",", "")
        except Exception:
            pass

        # Category (usually a button right after the stars row)
        try:
            cat_el = main.locator('button[jsaction*="category"]').first
            if cat_el.count() > 0:
                data["category"] = cat_el.inner_text().strip()
        except Exception:
            pass

        # Info rows: address, phone, website are in aria-label attributes
        info_buttons = main.locator('button[data-item-id]')
        for i in range(info_buttons.count()):
            btn = info_buttons.nth(i)
            item_id = btn.get_attribute("data-item-id") or ""
            aria = btn.get_attribute("aria-label") or ""

            if item_id.startswith("address") or "address" in item_id:
                data["address"] = aria.replace("Address: ", "").strip()
            elif item_id.startswith("phone") or "phone" in item_id:
                data["phone"] = aria.replace("Phone: ", "").strip()

        # Website from link
        try:
            website_link = main.locator('a[data-item-id="authority"]').first
            if website_link.count() > 0:
                data["website"] = website_link.get_attribute("href") or ""
        except Exception:
            pass

        # Grab the URL from the browser
        data["url"] = page.url

    except PlaywrightTimeout:
        pass
    except Exception as exc:
        print(f"  Warning: error scraping detail: {exc}", file=sys.stderr)

    return data


def scrape_google_maps(query, max_results=20, headless=True):
    """
    Scrape Google Maps for a given search query.

    Args:
        query: Search term, e.g. "restaurants in New York".
        max_results: Maximum number of listings to scrape.
        headless: Run browser without GUI.

    Returns:
        List of dicts with business information.
    """
    results = []
    search_url = f"https://www.google.com/maps/search/{query.replace(' ', '+')}"

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=headless)
        context = browser.new_context(
            viewport={"width": 1280, "height": 900},
            locale="en-US",
        )
        page = context.new_page()

        print(f"Searching Google Maps for: {query}")
        page.goto(search_url, wait_until="domcontentloaded", timeout=30000)
        time.sleep(3)

        # Accept cookies / consent if prompted
        try:
            consent_btn = page.locator('button:has-text("Accept all")')
            if consent_btn.count() > 0:
                consent_btn.first.click()
                time.sleep(1)
        except Exception:
            pass

        # Identify the scrollable results panel
        panel_selector = 'div[role="feed"]'
        try:
            page.wait_for_selector(panel_selector, timeout=10000)
        except PlaywrightTimeout:
            print("Could not find the results feed panel.", file=sys.stderr)
            browser.close()
            return results

        # Scroll to load listings
        print("Scrolling to load results...")
        total_loaded = scroll_results_panel(page, panel_selector)
        print(f"Loaded {total_loaded} listing links.")

        # Collect all listing links
        links = page.locator(f'{panel_selector} a[href*="google.com/maps/place"]')
        count = min(links.count(), max_results)
        print(f"Scraping details for {count} listings...")

        for i in range(count):
            # Re-query links each iteration because DOM changes after navigation
            links = page.locator(f'{panel_selector} a[href*="google.com/maps/place"]')
            if i >= links.count():
                break

            link = links.nth(i)
            print(f"  [{i + 1}/{count}] Scraping...", end="")

            data = scrape_listing_details(page, link)
            if data["name"]:
                results.append(data)
                print(f" {data['name']}")
            else:
                print(" (skipped, no name found)")

            # Go back to the results list
            page.go_back(wait_until="domcontentloaded", timeout=10000)
            time.sleep(1.5)

            # Re-wait for the feed
            try:
                page.wait_for_selector(panel_selector, timeout=10000)
            except PlaywrightTimeout:
                print("Lost results panel, stopping.", file=sys.stderr)
                break

        browser.close()

    return results


def save_csv(data, filepath):
    """Save results to a CSV file."""
    if not data:
        print("No data to save.")
        return

    fieldnames = ["name", "address", "phone", "website", "rating", "reviews", "category", "url"]
    with open(filepath, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(data)

    print(f"Saved {len(data)} results to {filepath}")


def save_json(data, filepath):
    """Save results to a JSON file."""
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

    print(f"Saved {len(data)} results to {filepath}")


def main():
    parser = argparse.ArgumentParser(
        description="Scrape business listings from Google Maps."
    )
    parser.add_argument(
        "query",
        help='Search query, e.g. "restaurants in New York"',
    )
    parser.add_argument(
        "--max",
        type=int,
        default=20,
        dest="max_results",
        help="Maximum number of results to scrape (default: 20)",
    )
    parser.add_argument(
        "--output",
        "-o",
        default="results.csv",
        help="Output file path (supports .csv and .json, default: results.csv)",
    )
    parser.add_argument(
        "--headed",
        action="store_true",
        help="Run browser in headed mode (visible window)",
    )

    args = parser.parse_args()

    data = scrape_google_maps(
        query=args.query,
        max_results=args.max_results,
        headless=not args.headed,
    )

    if not data:
        print("No results scraped.")
        sys.exit(1)

    if args.output.endswith(".json"):
        save_json(data, args.output)
    else:
        save_csv(data, args.output)


if __name__ == "__main__":
    main()
