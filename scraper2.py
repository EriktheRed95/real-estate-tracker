import csv
import time
from datetime import datetime
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from webdriver_manager.chrome import ChromeDriverManager
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

# --- 1. SETUP ---
options = Options()
options.add_experimental_option("detach", True)
options.add_experimental_option("excludeSwitches", ["enable-automation"])
options.add_argument("--start-maximized")
options.add_argument("--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")

driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=options)

markets = [
    {"name": "LA County", "url": "https://www.redfin.com/county/327/CA/Los-Angeles-County"},
    {"name": "Oklahoma City", "url": "https://www.redfin.com/city/13654/OK/Oklahoma-City"},
    {"name": "Moore, OK", "url": "https://www.redfin.com/city/11993/OK/Moore"},
    {"name": "Norman, OK", "url": "https://www.redfin.com/city/12836/OK/Norman"},
    {"name": "Edmond, OK", "url": "https://www.redfin.com/city/5781/OK/Edmond"}
]

filename = "metro_market_report.csv"
with open(filename, mode='w', newline='', encoding='utf-8') as f:
    writer = csv.writer(f)
    writer.writerow(["Date", "Market", "Address", "Price"])

# --- 2. THE ENGINE ---
for market in markets:
    print(f"\n🚀 ENTERING MARKET: {market['name']}")
    driver.get(market['url'])
    
    for current_page in range(1, 3): # Doing 2 pages for testing speed
        print(f"📄 Processing {market['name']} - Page {current_page}...")
        time.sleep(8) 

        try:
            wait = WebDriverWait(driver, 15)
            homes = wait.until(EC.presence_of_all_elements_located((By.CLASS_NAME, "bp-Homecard__Content")))
            
            with open(filename, mode='a', newline='', encoding='utf-8') as f:
                writer = csv.writer(f)
                today = datetime.now().strftime("%Y-%m-%d")
                
                count = 0
                for home in homes:
                    try:
                        # Grab the full text of the card to check for "Modoc"
                        full_card_text = home.text
                        
                        # --- THE STRONGER SHIELD ---
                        # If we see "Modoc" anywhere in the card, we kill it immediately
                        if "Modoc" in full_card_text:
                            continue
                            
                        # If we are in LA, but the card doesn't mention Los Angeles or CA, skip it
                        if market['name'] == "LA County" and "CA" not in full_card_text:
                            continue

                        # Extract specifics for the CSV
                        price = home.find_element(By.CLASS_NAME, "bp-Homecard__Price--value").text
                        address = home.find_element(By.CLASS_NAME, "bp-Homecard__Address").text

                        writer.writerow([today, market['name'], address, price])
                        count += 1
                    except Exception as e:
                        # Likely an ad card masquerading as a listing — skip but log.
                        print(f"  ! Skipped a card: {e.__class__.__name__}")
                        continue

            print(f"✅ Saved {count} verified listings for {market['name']}.")
            if count == 0:
                print("  ! 0 listings parsed — Redfin may have changed their markup. "
                      "Check the SELECTORS at the top of the file.")

            # --- NEXT PAGE ---
            driver.execute_script("window.scrollTo(0, document.body.scrollHeight * 0.9);")
            time.sleep(2)

            try:
                next_btn = wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, 'button[title="Next Page"], [data-rf-test-id="next-page"]')))
                driver.execute_script("arguments[0].click();", next_btn)
                time.sleep(3)
            except Exception as e:
                print(f"  ! No next-page button reachable ({e.__class__.__name__}). Moving on.")
                break

        except Exception as e:
            print(f"🛑 Finished {market['name']} ({e.__class__.__name__}: {e}).")
            break

print(f"\n✨ SUCCESS: Data saved to: {filename}")