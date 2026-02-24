from flask import Flask, request, jsonify
from flask_cors import CORS
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
import time

app = Flask(__name__)
# Enable CORS so your Flutter APK can connect to the Vercel domain
CORS(app)

def get_driver():
    chrome_options = Options()
    
    # Mandatory settings for Serverless/Vercel environments
    chrome_options.add_argument('--headless')
    chrome_options.add_argument('--no-sandbox')
    chrome_options.add_argument('--disable-dev-shm-usage')
    chrome_options.add_argument('--disable-gpu')
    
    # Vercel does not allow writing to most folders; use /tmp if needed
    chrome_options.add_argument('--user-data-dir=/tmp/user-data')
    chrome_options.add_argument('--data-path=/tmp/data-path')
    chrome_options.add_argument('--homedir=/tmp')
    chrome_options.add_argument('--disk-cache-dir=/tmp/cache-dir')

    # Note: On Vercel, standard ChromeDriverManager often fails due to size.
    # We attempt a standard initialization; if it fails, the environment 
    # likely lacks the necessary binary.
    try:
        from webdriver_manager.chrome import ChromeDriverManager
        driver = webdriver.Chrome(
            service=Service(ChromeDriverManager().install()), 
            options=chrome_options
        )
        return driver
    except Exception as e:
        print(f"Driver Init Error: {e}")
        return None

def scrape_grades(username, password):
    driver = get_driver()
    if not driver:
        return None

    try:
        driver.get('https://sciims.pdn.ac.lk/Account/Login')
        wait = WebDriverWait(driver, 15) # Reduced timeout for serverless

        # 1. Login Logic
        username_field = wait.until(EC.presence_of_element_located((
            By.CSS_SELECTOR, "input[name*='Username'], input[id*='Username']"
        )))
        password_field = driver.find_element(By.CSS_SELECTOR, "input[type='password']")

        username_field.send_keys(username)
        password_field.send_keys(password)
        
        submit_button = driver.find_element(By.CSS_SELECTOR, "button[type='submit']")
        submit_button.click()

        # 2. Navigate to Grades
        # Serverless functions are slow; we wait briefly for the session to settle
        time.sleep(2) 
        driver.get('https://sciims.pdn.ac.lk/Student/AllGrades')

        # 3. Data Extraction
        wait.until(EC.presence_of_element_located((By.TAG_NAME, "table")))
        rows = driver.find_elements(By.XPATH, "//table//tr")
        results = []

        for row in rows:
            cols = row.find_elements(By.TAG_NAME, "td")
            if len(cols) >= 8:
                results.append({
                    "code": cols[0].text.strip(),
                    "name": cols[1].text.strip(),
                    "grade": cols[5].text.strip(),
                    "credits": cols[6].text.strip(),
                    "selected": cols[7].text.strip(),   
                })
        
        return results

    except Exception as e:
        print(f"Scraping Error: {e}")
        return None
    finally:
        driver.quit()

@app.route('/get_grades', methods=['POST'])
def get_grades():
    data = request.json
    if not data or 'username' not in data or 'password' not in data:
        return jsonify({"error": "Missing credentials"}), 400

    grades = scrape_grades(data['username'], data['password'])
    
    if grades is None:
        return jsonify({"error": "Failed to fetch data. Vercel may be timing out."}), 401
    
    return jsonify(grades)

@app.route('/')
def home():
    return "SCIIMS Scraper API on Vercel"

# Required for Vercel to treat this as a serverless function
app.debug = False