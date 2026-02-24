from flask import Flask, request, jsonify
from flask_cors import CORS
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager
import time
import os

app = Flask(__name__)
# Enable CORS so your Flutter APK can communicate with this server
CORS(app)

def scrape_grades(username, password):
    chrome_options = Options()
    
    # --- PRODUCTION SETTINGS ---
    chrome_options.add_argument('--headless')  # Runs Chrome without a GUI (Required for servers)
    chrome_options.add_argument('--no-sandbox') # Disables the sandbox for Linux environments
    chrome_options.add_argument('--disable-dev-shm-usage') # Overcomes limited resource issues
    chrome_options.add_argument('--disable-gpu')
    
    # Initialize the driver
    # Note: On many cloud hosts, you may need to point to a specific binary path.
    # For local/testing, ChromeDriverManager works great.
    driver = webdriver.Chrome(
        service=Service(ChromeDriverManager().install()), 
        options=chrome_options
    )

    try:
        print(f"Attempting login for: {username}")
        driver.get('https://sciims.pdn.ac.lk/Account/Login')
        wait = WebDriverWait(driver, 20)

        # 1. Locate Username field
        username_field = wait.until(EC.presence_of_element_located((
            By.CSS_SELECTOR, "input[name*='Username'], input[id*='Username'], input[type='text']"
        )))
        
        # 2. Locate Password field
        password_field = driver.find_element(By.CSS_SELECTOR, "input[type='password']")

        # 3. Enter Credentials
        username_field.clear()
        username_field.send_keys(username)
        password_field.clear()
        password_field.send_keys(password)
        
        # 4. Click Submit
        submit_button = driver.find_element(By.CSS_SELECTOR, "button[type='submit'], input[type='submit']")
        submit_button.click()

        # 5. Wait for login redirect and navigate to Grades page
        time.sleep(3) 
        driver.get('https://sciims.pdn.ac.lk/Student/AllGrades')

        # 6. Wait for the grades table to load
        wait.until(EC.presence_of_element_located((By.TAG_NAME, "table")))
        
        # 7. Extract Data Rows
        rows = driver.find_elements(By.XPATH, "//table//tr")
        results = []

        for row in rows:
            cols = row.find_elements(By.TAG_NAME, "td")
            # Based on SCIIMS structure: 0=Code, 1=Name, 5=Grade, 6=Credits, 7=Selected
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
        return jsonify({"error": "Failed to fetch data. Please check your SCIIMS credentials."}), 401
    
    return jsonify(grades)

# Health check route for the server
@app.route('/')
def home():
    return "GPA Scraper Server is Running!"

if __name__ == '__main__':
    # Use environment variable for port (required by Render/Railway)
    port = int(os.environ.get("PORT", 5000))
    # host='0.0.0.0' allows external connections from your APK
    app.run(host='0.0.0.0', port=port)