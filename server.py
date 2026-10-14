#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Workout Records Web Server
提供重訓記錄視覺化介面、輸入表單、資料儲存與一鍵推送到 GitHub 功能。
"""

import os
import sys
import json
import subprocess
import webbrowser
from http.server import HTTPServer, SimpleHTTPRequestHandler
from urllib.parse import urlparse

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MD_FILE = os.path.join(BASE_DIR, "workout_records.md")
JSON_FILE = os.path.join(BASE_DIR, "records.json")

HEADER_TEXT = """# 個人重訓與歷史訓練紀錄總表（標準化整合版）

此紀錄表已將歷史與近期訓練用詞全面標準化，並細分主要肌群、細分部位、器材類型、組數與頂峰重量，方便查詢與追蹤漸進式超負荷。

| 日期 | 主要肌群 | 細分部位 | 標準化動作名稱 | 原始記錄名稱 | 器材類型 | 組數 | 各組重量 (kg) | 頂峰重量 (kg) | 各組次數 | 備註 |
| :--- | :--- | :--- | :--- | :--- | :--- | :---: | :--- | :---: | :--- | :--- |
"""

def parse_markdown_records():
    if not os.path.exists(MD_FILE):
        return []
    with open(MD_FILE, "r", encoding="utf-8") as f:
        lines = f.readlines()
    records = []
    idx = 1
    for line in lines:
        line = line.strip()
        if not line or not line.startswith("|"):
            continue
        parts = [p.strip() for p in line.split("|")[1:-1]]
        if len(parts) >= 11 and parts[0] != "日期" and not parts[0].startswith(":"):
            records.append({
                "id": idx,
                "date": parts[0],
                "majorGroup": parts[1],
                "subGroup": parts[2],
                "exerciseName": parts[3],
                "origName": parts[4],
                "equipment": parts[5],
                "sets": parts[6],
                "weights": parts[7],
                "peakWeight": parts[8],
                "reps": parts[9],
                "notes": parts[10]
            })
            idx += 1
    return records

def save_markdown_records(records):
    # Sort records descending by date
    records = sorted(records, key=lambda x: x.get("date", ""), reverse=True)
    
    # Update records.json
    with open(JSON_FILE, "w", encoding="utf-8") as f:
        json.dump(records, f, ensure_ascii=False, indent=2)
        
    # Write markdown
    with open(MD_FILE, "w", encoding="utf-8") as f:
        f.write(HEADER_TEXT)
        for r in records:
            f.write(
                f"| {r.get('date', '')} | {r.get('majorGroup', '')} | {r.get('subGroup', '')} | "
                f"{r.get('exerciseName', '')} | {r.get('origName', '')} | {r.get('equipment', '')} | "
                f"{r.get('sets', '')} | {r.get('weights', '')} | {r.get('peakWeight', '')} | "
                f"{r.get('reps', '')} | {r.get('notes', '')} |\n"
            )

class WorkoutRequestHandler(SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        super().end_headers()

    def do_OPTIONS(self):
        self.send_response(200)
        self.end_headers()

    def do_GET(self):
        parsed_path = urlparse(self.path).path
        if parsed_path == "/api/records":
            records = parse_markdown_records()
            data = json.dumps({"status": "success", "records": records}, ensure_ascii=False).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return
        elif parsed_path == "/api/status":
            try:
                res = subprocess.run(["git", "status", "-s"], capture_output=True, text=True, cwd=BASE_DIR)
                data = json.dumps({"status": "success", "git_status": res.stdout}).encode("utf-8")
            except Exception as e:
                data = json.dumps({"status": "error", "message": str(e)}).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.end_headers()
            self.wfile.write(data)
            return
        # Fall back to static files (index.html, records.json, etc.)
        super().do_GET()

    def do_POST(self):
        parsed_path = urlparse(self.path).path
        content_length = int(self.headers.get("Content-Length", 0))
        post_data = self.rfile.read(content_length)

        if parsed_path == "/api/save":
            try:
                req_json = json.loads(post_data.decode("utf-8"))
                records = req_json.get("records", [])
                save_markdown_records(records)
                resp = {"status": "success", "message": f"成功儲存 {len(records)} 筆紀錄至 workout_records.md！"}
            except Exception as e:
                resp = {"status": "error", "message": str(e)}
            
            data = json.dumps(resp, ensure_ascii=False).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.end_headers()
            self.wfile.write(data)
            return

        elif parsed_path == "/api/push":
            try:
                req_json = json.loads(post_data.decode("utf-8"))
                records = req_json.get("records", [])
                commit_msg = req_json.get("commit_message", "Update workout records from visual web UI")
                
                # Save markdown first
                save_markdown_records(records)

                # Run git add & commit & push
                add_cmd = subprocess.run(["git", "add", "."], capture_output=True, text=True, cwd=BASE_DIR)
                commit_cmd = subprocess.run(["git", "commit", "-m", commit_msg], capture_output=True, text=True, cwd=BASE_DIR)
                push_cmd = subprocess.run(["git", "push", "origin", "main"], capture_output=True, text=True, cwd=BASE_DIR)

                if push_cmd.returncode == 0:
                    resp = {
                        "status": "success",
                        "message": "成功更新並推送到 GitHub (bedroom0204/workout-records)！",
                        "output": push_cmd.stderr or push_cmd.stdout
                    }
                else:
                    resp = {
                        "status": "error",
                        "message": "Git Push 失敗：" + (push_cmd.stderr or push_cmd.stdout)
                    }
            except Exception as e:
                resp = {"status": "error", "message": str(e)}

            data = json.dumps(resp, ensure_ascii=False).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.end_headers()
            self.wfile.write(data)
            return

        self.send_response(404)
        self.end_headers()

def run(port=5000):
    os.chdir(BASE_DIR)
    server_address = ("127.0.0.1", port)
    try:
        httpd = HTTPServer(server_address, WorkoutRequestHandler)
    except OSError:
        server_address = ("127.0.0.1", port + 1)
        httpd = HTTPServer(server_address, WorkoutRequestHandler)
    
    actual_port = server_address[1]
    url = f"http://127.0.0.1:{actual_port}"
    print(f"Workout Web App running at: {url}")
    print("Press Ctrl+C to stop.")
    
    # Auto open in browser if executed directly
    if "--no-browser" not in sys.argv:
        webbrowser.open(url)
        
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down server.")
        httpd.server_close()

if __name__ == "__main__":
    port = 5000
    if len(sys.argv) > 1 and sys.argv[1].isdigit():
        port = int(sys.argv[1])
    run(port)
