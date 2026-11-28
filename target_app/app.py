import sqlite3
import requests
from fastapi import FastAPI, Query

app = FastAPI()

def fetch_profile(url: str):
    # Fixed S4830: Enable server certificate validation
    return requests.get(url, verify=True).text

@app.get("/user")
def get_user(name: str = Query(...)):
    # Fixed S3649: Use parameterized queries to prevent SQL injection
    conn = sqlite3.connect("users.db")
    cursor = conn.cursor()
    query = "SELECT * FROM users WHERE name = ?"
    cursor.execute(query, (name,))
    rows = cursor.fetchall()
    conn.close()
    return {"users": rows}
