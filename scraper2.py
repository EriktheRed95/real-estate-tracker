"""Redfin market scraper.

Visits each configured market's listings page on Redfin, walks the first N pages,
and writes a date-stamped CSV snapshot with:

    Date, Market, Address, City, Price, Beds, Baths, Sqft, PricePerSqft, Url

The output filename is `snapshot_YYYY-MM-DD.csv` so daily runs accumulate
instead of overwriting each other. The companion dashboard.py and analyze.py
read every snapshot_*.csv and merge them.

If Redfin changes their CSS class names, update SELECTORS at the top of this
file. Numeric fields (beds/baths/sqft) are extracted with regex against the
card's full text — they're robust to class renames as long as the visible
labels stay "3 beds", "2 baths", "1,234 sq ft".
"""
import csv
import re
import time
from datetime import datetime

from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager

# --- CONFIG ---------------------------------------------------------------

MARKETS = [
    {"name": "LA County",     "url": "https://www.redfin.com/county/327/CA/Los-Angeles-County"},
    {"name": "Oklahoma City", "url": "https://www.redfin.com/city/13654/OK/Oklahoma-City"},
    {"name": "Moore, OK",     "url": "https://www.redfin.com/city/11993/OK/Moore"},
    {"name": "Norman, OK",    "url": "https://www.redfin.com/city/12836/OK/Norman"},
    {"name": "Edmond, OK",    "url": "https://www.redfin.com/city/5781/OK/Edmond"},
]

PAGES_PER_MARKET = 2  # Bump for fuller coverage; each page is ~40 listings.

# One place to edit if Redfin renames their CSS classes.
SELECTORS = {
    "card":    "bp-Homecard__Content",
    "address": "bp-Homecard__Address",
    "price":   "bp-Homecard__Price--value",
}

# Numeric fields are regex-extracted from the card's full text — more robust
# than chasing per-stat class names that Redfin renames more often.
BEDS_RE  = re.compile(r"(\d+(?:\.\d+)?)\s*beds?", re.IGNORECASE)
BATHS_RE = re.compile(r"(\d+(?:\.\d+)?)\s*baths?", re.IGNORECASE)
SQFT_RE  = re.compile(r"([\d,]+)\s*sq\s*\.?\s*ft", re.IGNORECASE)

OUTPUT_FILE = f"snapshot_{datetime.now().strftime('%Y-%m-%d')}.csv"
HEADER = ["Date", "Market", "Address", "City", "Price",
          "Beds", "Baths", "Sqft", "PricePerSqft", "Url"]


# --- HELPERS --------------------------------------------------------------

def _parse_money(text):
    """'$1,234,567' -> 1234567; '—' -> ''."""
    if not text:
        return ""
    cleaned = re.sub(r"[^\d.]", "", text)
    try:
        return int(float(cleaned)) if cleaned else ""
    except ValueError:
        return ""


def _regex_field(text, pattern, cast=int):
    m = pattern.search(text)
    if not m:
        return ""
    raw = m.group(1).replace(",", "")
    try:
        return cast(float(raw))
    except (ValueError, TypeError):
        return ""


def _parse_city(address_text):
    """Redfin addresses come in two lines: street, then 'City, ST ZIP'.
    Return just the city, or '' if we can't tell."""
    parts = address_text.split("\n")
    if len(parts) < 2:
        return ""
    return parts[1].split(",")[0].strip()


def _safe_attr(card, by, value, attr=None):
    """Return element text (or an attribute) or '' if the lookup fails."""
    try:
        el = card.find_element(by, value)
        return el.get_attribute(attr) if attr else el.text
    except Exception:
        return ""


def extract_listing(card, market_name):
    """Pull all fields off one home card. Defensive: any missing field is ''
    rather than an exception that drops the whole row."""
    full_text = card.text or ""

    # In-market sanity check: skip cards that clearly don't belong (Redfin
    # sometimes pads pages with out-of-area listings).
    if market_name == "LA County" and "CA" not in full_text:
        return None
    if "Modoc" in full_text:  # Modoc County kept polluting LA results historically.
        return None

    address = _safe_attr(card, By.CLASS_NAME, SELECTORS["address"])
    price_raw = _safe_attr(card, By.CLASS_NAME, SELECTORS["price"])
    url = _safe_attr(card, By.TAG_NAME, "a", attr="href")

    if not address or not price_raw:
        return None  # Not a real listing card (probably an ad).

    price = _parse_money(price_raw)
    beds = _regex_field(full_text, BEDS_RE)
    baths = _regex_field(full_text, BATHS_RE, cast=float)
    sqft = _regex_field(full_text, SQFT_RE)
    city = _parse_city(address)

    ppsf = ""
    if isinstance(price, int) and isinstance(sqft, int) and sqft > 0:
        ppsf = round(price / sqft)

    return {
        "Address": address.replace("\n", " "),  # Keep CSV one-row-per-listing
        "City": city,
        "Price": price,
        "Beds": beds,
        "Baths": baths,
        "Sqft": sqft,
        "PricePerSqft": ppsf,
        "Url": url,
    }


# --- MAIN -----------------------------------------------------------------

def main():
    options = Options()
    options.add_experimental_option("detach", True)
    options.add_experimental_option("excludeSwitches", ["enable-automation"])
    options.add_argument("--start-maximized")
    options.add_argument(
        "--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    )

    driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=options)

    today = datetime.now().strftime("%Y-%m-%d")
    print(f"📁 Writing to {OUTPUT_FILE}")

    with open(OUTPUT_FILE, mode="w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=HEADER)
        writer.writeheader()

        for market in MARKETS:
            print(f"\n🚀 ENTERING MARKET: {market['name']}")
            driver.get(market["url"])

            for current_page in range(1, PAGES_PER_MARKET + 1):
                print(f"📄 {market['name']} — page {current_page}…")
                time.sleep(8)  # Let lazy-loaded cards render.

                try:
                    wait = WebDriverWait(driver, 15)
                    cards = wait.until(EC.presence_of_all_elements_located(
                        (By.CLASS_NAME, SELECTORS["card"])
                    ))
                except Exception as e:
                    print(f"  ! No cards found on page {current_page} "
                          f"({e.__class__.__name__}). Moving to next market.")
                    break

                saved = 0
                for card in cards:
                    try:
                        listing = extract_listing(card, market["name"])
                        if listing is None:
                            continue
                        row = {"Date": today, "Market": market["name"], **listing}
                        writer.writerow(row)
                        saved += 1
                    except Exception as e:
                        print(f"  ! Skipped a card: {e.__class__.__name__}")
                        continue

                print(f"✅ Saved {saved} verified listings.")
                if saved == 0:
                    print("  ! 0 listings parsed — Redfin may have changed their markup. "
                          "Check the SELECTORS dict at the top of this file.")

                # --- NEXT PAGE ---
                driver.execute_script("window.scrollTo(0, document.body.scrollHeight * 0.9);")
                time.sleep(2)
                try:
                    next_btn = wait.until(EC.element_to_be_clickable(
                        (By.CSS_SELECTOR, 'button[title="Next Page"], [data-rf-test-id="next-page"]')
                    ))
                    driver.execute_script("arguments[0].click();", next_btn)
                    time.sleep(3)
                except Exception as e:
                    print(f"  ! No next-page button reachable "
                          f"({e.__class__.__name__}). Moving on.")
                    break

    print(f"\n✨ Done — data saved to {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
