import time
from pyngrok import ngrok
from app import app
from database import init_db
import threading

# Token ngrok akun Anda
NGROK_AUTHTOKEN = "grok token"

def run_flask():
    init_db()
    app.run(host='0.0.0.0', port=5000, debug=False, use_reloader=False)

if __name__ == '__main__':
    # Coba set authtoken jika belum tersimpan, abaikan jika sudah pernah di-set
    try:
        ngrok.set_auth_token(NGROK_AUTHTOKEN)
    except Exception:
        pass

    print("Memulai server Flask...")
    flask_thread = threading.Thread(target=run_flask, daemon=True)
    flask_thread.start()
    time.sleep(2)

    print("Membuka jalur tunnel ngrok...")
    try:
        # Membuka tunnel publik ke port 5000
        public_url = ngrok.connect(5000)
        print("\n" + "="*50)
        print(" BERHASIL! WEBSITE SUDAH ONLINE")
        print("="*50)
        print("Kirim link ini ke kawan kamu:")
        print(f"👉 {public_url}")
        print("="*50)
        print("Catatan: Biarkan terminal ini tetap terbuka agar web tetap aktif.\n")

        # Jaga proses tetap berjalan
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\nMenutup koneksi...")
        ngrok.kill()

