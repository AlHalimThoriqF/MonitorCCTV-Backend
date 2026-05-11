import requests
import json

BASE_URL = "http://localhost:8000/api"

def test_monitoring():
    # Login as admin
    login_resp = requests.post(f"{BASE_URL}/login", json={
        "username": "admin",
        "password": "password" # Adjust to actual password
    })
    
    if login_resp.status_code != 200:
        print("Login failed")
        # Try without login if security is disabled or different
        resp = requests.get(f"{BASE_URL}/monitoring/lecturers")
    else:
        token = login_resp.json().get("access_token")
        headers = {"Authorization": f"Bearer {token}"}
        resp = requests.get(f"{BASE_URL}/monitoring/lecturers", headers=headers)
        
    print(f"Status: {resp.status_code}")
    if resp.status_code == 200:
        data = resp.json()
        print(f"Total: {data.get('total')}")
        for item in data.get('data', []):
            print(f"- {item.get('full_name')} ({item.get('username')})")
            print(f"  Prodi: {item.get('study_programs')}")
            print(f"  Latest: {item.get('latest_attendance')}")
            print(f"  Session: {item.get('current_session')}")

if __name__ == "__main__":
    test_monitoring()
