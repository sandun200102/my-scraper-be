from flask import Flask, request, jsonify
from flask_cors import CORS
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
import time
import os

app = Flask(__name__)
# Enable CORS for your Flutter APK to connect
CORS(app)

def get_driver():
    chrome_options = Options()
    
    # Mandatory Serverless Settings
    chrome_options.add_argument('--headless')
    chrome_options.add_argument('--no-sandbox')
    chrome_options.add_argument('--disable-dev-shm-usage')
    chrome_options.add_argument('--disable-gpu')
    
    # Redirecting cache to /tmp as Vercel is read-only
    chrome_options.add_argument('--user-data-dir=/tmp/user-data')
    chrome_options.add_argument('--data-path=/tmp/data-path')
    chrome_options.add_argument('--homedir=/tmp')
    chrome_options.add_argument('--disk-cache-dir=/tmp/cache-dir')

    # Vercel's environment requires specific binary locations. 
    # If using a custom binary, specify it here.
    try:
        # Attempt to use the default installed chromium
        driver = webdriver.Chrome(options=chrome_options)
        return driver
    except Exception as e:
        print(f"Driver Error: {e}")
        return None

def scrape_grades(username, password):
    driver = get_driver()
    if not driver:
        return {"error": "Driver initialization failed"}

    try:
        driver.get('https://sciims.pdn.ac.lk/Account/Login')
        wait = WebDriverWait(driver, 15) # Shorter timeout for serverless

        # 1. Login Process
        user_input = wait.until(EC.presence_of_element_located((
            By.CSS_SELECTOR, "input[name*='Username']"
        )))
        pass_input = driver.find_element(By.CSS_SELECTOR, "input[type='password']")

        user_input.send_keys(username)
        pass_input.send_keys(password)
        
        driver.find_element(By.CSS_SELECTOR, "button[type='submit']").click()

        # 2. Redirect to Grades Page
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
        print(f"Scraping failed: {e}")
        return None
    finally:
        driver.quit()

@app.route('/get_grades', methods=['POST'])
def get_grades():
    data = request.json
    if not data or 'username' not in data or 'password' not in data:
        return jsonify({"error": "Credentials missing"}), 400

    grades = scrape_grades(data['username'], data['password'])
    
    if grades is None:
        return jsonify({"error": "Scraping failed. Vercel timeout likely."}), 500
    
    return jsonify(grades)

@app.route('/')
def health_check():
    return "GPA Scraper is live on Vercel"

# Required for Vercel to recognize the Flask app
if __name__ == "__main__":
    app.run()