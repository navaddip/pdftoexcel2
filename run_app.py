"""One-click launcher for Electoral Roll PDF-to-Excel Web Studio."""

import os
import sys
import threading
import time
import webbrowser
import uvicorn

def open_browser():
    time.sleep(1.2)
    webbrowser.open("http://127.0.0.1:8000")

if __name__ == "__main__":
    print("=" * 60)
    print(" Starting Electoral Roll PDF to Excel Studio...")
    print(" Web Interface: http://127.0.0.1:8000")
    print("=" * 60)
    
    threading.Thread(target=open_browser, daemon=True).start()
    uvicorn.run("server:app", host="127.0.0.1", port=8000, reload=False)
