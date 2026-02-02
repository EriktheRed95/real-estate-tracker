from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from webdriver_manager.chrome import ChromeDriverManager
from selenium.webdriver.common.by import By
import time

# --- SETUP: Configure the Browser ---
options = Options()
# This keeps the browser open after the script finishes so you can see the results
options.add_experimental_option("detach", True) 
# This helps avoid some simple "I am a robot" detection checks
options.add_experimental_option("excludeSwitches", ["enable-automation"])

print("🚀 Launching Chrome Browser...")
driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=options)

# --- TARGET: Los Angeles ---
url = "https://www.redfin.com/city/11203/CA/Los-Angeles"

try:
    print(f"🌍 Navigating to: {url}")
    driver.get(url)

    # Wait for the page to load (5 seconds)
    time.sleep(5)

    # --- SCRAPING: Find the Houses ---
    # Redfin uses specific "Classes" for their house cards.
    # Note: Websites change these names sometimes. If this finds 0 homes, we update the name!
    print("🔍 Searching for home listings...")
    
    # This looks for the "container" that holds house info
    homes = driver.find_elements(By.CLASS_NAME, "bp-Homecard__Content")

    print(f"✅ Found {len(homes)} homes on the first page!\n")

    print("--- TOP 5 LISTINGS ---")
    count = 0
    for home in homes:
        if count >= 5: break # Stop after 5
        try:
            # Extract text from specific parts of the card
            address = home.find_element(By.CLASS_NAME, "bp-Homecard__Address").text
            price = home.find_element(By.CLASS_NAME, "bp-Homecard__Price--value").text
            
            print(f"🏡 {address} | 💰 {price}")
            count += 1
        except:
            # Sometimes an ad looks like a house, so we skip it if it errors
            continue

except Exception as e:
    print(f"❌ Something went wrong: {e}")

# driver.quit() # Uncomment this if you want the browser to close automatically