import subprocess
import time
import re
from app import app
from database import init_db
import threading

def run_flask():
    init_db()
    app.run(host='0.0.0.0', port=5000, debug=False, use_reloader=False)

if __name__ == '__main__':
    print("Memulai server web lokal...")
    t = threading.Thread(target=run_flask, daemon=True)
    t.start()
    time.sleep(2)
    print("Aplikasi web aktif di http://127.0.0.1:5000")
    print("\nUntuk membagikan ke kawan, pilih salah satu:")
    print("1. Jika 1 Wi-Fi / Hotspot: buka http://10.233.32.171:5000")
    print("2. Jika beda jaringan (Internet): gunakan Render.com atau ngrok")
    
    # Jaga agar tetap berjalan
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\nServer dihentikan.")
