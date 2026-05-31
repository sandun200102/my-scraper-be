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
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.5",
        "Accept-Encoding": "gzip, deflate, br",
        "Connection": "keep-alive",
        "Upgrade-Insecure-Requests": "1",
    })

    # Step 1: GET login page (establishes session cookie)
    try:
        login_page = session.get(f"{BASE_URL}/Account/Login", timeout=15)
    except Exception as e:
        return {"error": f"Could not reach login page: {e}"}

    soup = BeautifulSoup(login_page.text, "html.parser")

    token_input = soup.find("input", {"name": "__RequestVerificationToken"})
    token = token_input["value"] if token_input else ""

    # Step 2: POST with Referer header (many ASP.NET apps require this)
    payload = {
        "UserID": username,
        "Password": password,
        "RememberMe": "false",
        "__RequestVerificationToken": token,
    }

    post_headers = {
        "Referer": f"{BASE_URL}/Account/Login",
        "Origin": BASE_URL,
        "Content-Type": "application/x-www-form-urlencoded",
    }

    try:
        login_resp = session.post(
            f"{BASE_URL}/Account/Login",
            data=payload,
            headers=post_headers,
            timeout=15,
            allow_redirects=True,
        )
    except Exception as e:
        return {"error": f"Login POST failed: {e}"}

    if "/Account/Login" in login_resp.url:
        # Try to find the actual error message shown on the page
        err_soup = BeautifulSoup(login_resp.text, "html.parser")
        validation = err_soup.find(class_="validation-summary-errors")
        field_errors = err_soup.find_all(class_="field-validation-error")
        return {
            "error": "Login failed",
            "debug": {
                "final_url": login_resp.url,
                "validation_error": validation.get_text(strip=True) if validation else None,
                "field_errors": [e.get_text(strip=True) for e in field_errors],
                "cookies": dict(session.cookies),
            }
        }

    # Step 3: GET grades page
    try:
        grades_page = session.get(f"{BASE_URL}/Student/AllGrades", timeout=15)
    except Exception as e:
        return {"error": f"Could not load grades page: {e}"}

    # Step 4: Parse table
    grades_soup = BeautifulSoup(grades_page.text, "html.parser")
    table = grades_soup.find("table")

    if not table:
        return {"error": "No grade table found", "body_snippet": grades_page.text[:500]}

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
