# Aktifkan venv
if (Test-Path "venv") {
    .\venv\Scripts\Activate.ps1
}

# Jalankan backend (Ganti main:app sesuai setup Anda)
# Biasanya uvicorn main:app --reload --port 8000
Write-Host "Starting Backend..."
python main.py
