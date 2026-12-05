import requests
from requests.exceptions import Timeout, RequestException

# Ganti sesuai dengan alamat server Node.js kamu
API_URL = "https://tmu.bambangdjaja.com/triggerAlarmNotification"

# Data yang akan dikirim ke endpoint
payload = {
    "companyKey": "dX57JFcKr3ZZFTMQ2Mo3", # baca dari folder tmu-app-client-deploy baca file .env ada variable COMPANY_KEY
    "raspiSerialNo": "10000000669be71d",  #baca dari folder tmu-app-client-deploy baca file .serialno
    "time_start": "2025-10-22 08:05:00", # sesuai data insert di failure_log
    "failure_type": "Extreme Low",  # sesuai data insert di failure_log
    "parameter": "Power Factor", # sesuai data insert di failure_log
    "parameterValue": 0.6, # sesuai data insert di failure_log
    "duration": 0, # sesuai data insert di failure_log
    "event_type": "trip" # Nilainya "alarm" atau "trip"
}

try:
    # Mengirim POST request ke endpoint Node.js
    response = requests.post(API_URL, json=payload, timeout=5)
    
    # Mengecek apakah HTTP status code >= 400
    response.raise_for_status()
    
    # Jika sukses, tampilkan hasil
    print("Success:", response.json())

except Timeout:
    print("Server tidak merespons dalam 5 detik.")
except RequestException as e:
    print("Gagal mengirim request:", e)

