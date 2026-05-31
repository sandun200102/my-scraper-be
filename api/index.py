from flask import Flask, request, jsonify
from flask_cors import CORS
import requests
from bs4 import BeautifulSoup

app = Flask(__name__)
CORS(app)

BASE_URL = "https://sciims.pdn.ac.lk"

def scrape_grades(username, password):
    session = requests.Session()
    session.headers.update({
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
    })

    # Step 1: GET login page
    try:
        login_page = session.get(f"{BASE_URL}/Account/Login", timeout=15)
    except Exception as e:
        return {"error": f"Could not reach login page: {e}"}

    # Debug: return what the site actually says
    if login_page.status_code != 200:
        return {
            "error": f"Login page returned {login_page.status_code}",
            "body": login_page.text[:500]
        }

    soup = BeautifulSoup(login_page.text, "html.parser")

    hidden_inputs = {}
    for inp in soup.find_all("input", {"type": "hidden"}):
        name = inp.get("name")
        value = inp.get("value", "")
        if name:
            hidden_inputs[name] = value

    # Step 2: POST credentials
    payload = {
        **hidden_inputs,
        "Username": username,
        "Password": password,
    }

    try:
        login_resp = session.post(
            f"{BASE_URL}/Account/Login",
            data=payload,
            timeout=15,
            allow_redirects=True,
        )
    except Exception as e:
        return {"error": f"Login POST failed: {e}"}

    # Debug info
    debug = {
        "final_url": login_resp.url,
        "status_code": login_resp.status_code,
        "hidden_fields_found": list(hidden_inputs.keys()),
    }

    if "/Account/Login" in login_resp.url:
        # Check if the site returned an error message
        err_soup = BeautifulSoup(login_resp.text, "html.parser")
        error_el = err_soup.find(class_=lambda c: c and "error" in c.lower()) if err_soup else None
        debug["page_error"] = error_el.get_text(strip=True) if error_el else "No error element found"
        debug["body_snippet"] = login_resp.text[:800]
        return {"error": "Login failed", "debug": debug}

    # Step 3: GET grades page
    try:
        grades_page = session.get(f"{BASE_URL}/Student/AllGrades", timeout=15)
    except Exception as e:
        return {"error": f"Could not load grades page: {e}"}

    # Step 4: Parse table
    grades_soup = BeautifulSoup(grades_page.text, "html.parser")
    table = grades_soup.find("table")

    if not table:
        return {"error": "No grade table found", "debug": debug, "body_snippet": grades_page.text[:800]}

    results = []
    for row in table.find_all("tr"):
        cols = row.find_all("td")
        if len(cols) >= 8:
            results.append({
                "code":     cols[0].get_text(strip=True),
                "name":     cols[1].get_text(strip=True),
                "grade":    cols[5].get_text(strip=True),
                "credits":  cols[6].get_text(strip=True),
                "selected": cols[7].get_text(strip=True),
            })

    return results


@app.route("/get_grades", methods=["POST"])
def get_grades():
    data = request.json
    if not data or "username" not in data or "password" not in data:
        return jsonify({"error": "Credentials missing"}), 400

    result = scrape_grades(data["username"], data["password"])

    if isinstance(result, dict) and "error" in result:
        return jsonify(result), 500

    return jsonify(result)


@app.route("/")
def health_check():
    return "GPA Scraper is live on Railway"


if __name__ == "__main__":
    app.run()
