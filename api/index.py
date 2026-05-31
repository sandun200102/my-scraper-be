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

    # ── Step 1: GET the login page to grab the ASP.NET anti-forgery token ──
    try:
        login_page = session.get(f"{BASE_URL}/Account/Login", timeout=15)
        login_page.raise_for_status()
    except Exception as e:
        return {"error": f"Could not reach login page: {e}"}

    soup = BeautifulSoup(login_page.text, "html.parser")

    # ASP.NET MVC apps include a hidden __RequestVerificationToken field
    token_input = soup.find("input", {"name": "__RequestVerificationToken"})
    token = token_input["value"] if token_input else ""

    # Also grab any other hidden inputs (some ASP.NET apps need them)
    hidden_inputs = {}
    for inp in soup.find_all("input", {"type": "hidden"}):
        name = inp.get("name")
        value = inp.get("value", "")
        if name:
            hidden_inputs[name] = value

    # ── Step 2: POST credentials ──
    payload = {
        **hidden_inputs,           # include all hidden fields (tokens, etc.)
        "Username": username,      # adjust key if your form uses a different name
        "Password": password,
        "__RequestVerificationToken": token,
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

    # Detect login failure: still on /Account/Login or contains error text
    if "/Account/Login" in login_resp.url:
        return {"error": "Login failed — check username/password"}

    # ── Step 3: GET the grades page ──
    try:
        grades_page = session.get(f"{BASE_URL}/Student/AllGrades", timeout=15)
        grades_page.raise_for_status()
    except Exception as e:
        return {"error": f"Could not load grades page: {e}"}

    # ── Step 4: Parse the table ──
    grades_soup = BeautifulSoup(grades_page.text, "html.parser")
    table = grades_soup.find("table")

    if not table:
        return {"error": "No grade table found — login may have failed or page structure changed"}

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
    return "GPA Scraper is live on Vercel"


if __name__ == "__main__":
    app.run()
