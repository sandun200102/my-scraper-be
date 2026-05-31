from flask import Flask, request, jsonify
from flask_cors import CORS
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
import os
import time

app = Flask(__name__)
CORS(app)

def get_driver():
    chrome_options = Options()
    chrome_options.add_argument('--headless')
    chrome_options.add_argument('--no-sandbox')
    chrome_options.add_argument('--disable-dev-shm-usage')
    chrome_options.add_argument('--disable-gpu')
    chrome_options.add_argument('--window-size=1920,1080')
    chrome_options.add_argument('--disable-setuid-sandbox')
    chrome_options.add_argument('--single-process')
    chrome_options.add_argument('--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36')
    chrome_options.binary_location = "/usr/bin/chromium"

    service = Service(executable_path="/usr/bin/chromedriver")

    try:
        driver = webdriver.Chrome(service=service, options=chrome_options)
        return driver, None
    except Exception as e:
        return None, str(e)

def scrape_grades(username, password):
    driver, error = get_driver()
    if not driver:
        return {"error": f"Chrome failed to start: {error}"}

    try:
        driver.get('https://sciims.pdn.ac.lk/Account/Login')
        wait = WebDriverWait(driver, 20)

        user_input = wait.until(EC.presence_of_element_located((By.NAME, "UserID")))
        pass_input = driver.find_element(By.NAME, "Password")

        user_input.clear()
        user_input.send_keys(username)
        pass_input.clear()
        pass_input.send_keys(password)

        driver.find_element(By.CSS_SELECTOR, "button[type='submit']").click()
        time.sleep(3)

        if "/Account/Login" in driver.current_url:
            return {"error": "Login failed — wrong credentials or site rejected login"}

        driver.get('https://sciims.pdn.ac.lk/Student/AllGrades')
        wait.until(EC.presence_of_element_located((By.TAG_NAME, "table")))

        rows = driver.find_elements(By.XPATH, "//table//tr")
        results = []
        for row in rows:
            cols = row.find_elements(By.TAG_NAME, "td")
            if len(cols) >= 8:
                results.append({
                    "code":     cols[0].text.strip(),
                    "name":     cols[1].text.strip(),
                    "grade":    cols[5].text.strip(),
                    "credits":  cols[6].text.strip(),
                    "selected": cols[7].text.strip(),
                })

        return results

    except Exception as e:
        return {"error": f"Scraping failed: {str(e)}"}
    finally:
        driver.quit()


@app.route("/get_grades", methods=["POST"])
def get_grades():
    data = request.json
    if not data or "username" not in data or "password" not in data:
        return jsonify({"error": "Credentials missing"}), 400

    result = scrape_grades(data["username"], data["password"])

    if isinstance(result, dict) and "error" in result:
        return jsonify(result), 500

    return jsonify(result)


@app.route("/debug_chrome")
def debug_chrome():
    import subprocess
    results = {}
    for path in ["/usr/bin/chromium", "/usr/bin/chromium-browser", "/usr/bin/google-chrome", "/usr/local/bin/chromedriver", "/usr/bin/chromedriver"]:
        results[path] = os.path.exists(path)
    try:
        out = subprocess.check_output(["which", "chromium"], stderr=subprocess.STDOUT).decode().strip()
        results["which_chromium"] = out
    except:
        results["which_chromium"] = "not found"

    driver, error = get_driver()
    if driver:
        results["chrome_start"] = "success"
        driver.quit()
    else:
        results["chrome_start"] = f"failed: {error}"

    return jsonify(results)


@app.route("/")
def health_check():
    return "GPA Scraper is live on Railway"


if __name__ == "__main__":
    app.run()
