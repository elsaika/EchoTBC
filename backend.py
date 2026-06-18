from fastapi import FastAPI, UploadFile, File, Form
import uvicorn
import tensorflow as tf
import numpy as np
import librosa
import joblib
import json
import os
import shutil

app = FastAPI(title="TB Screening Multimodal API")

# Load konfigurasi, urutan fitur, model, dan scaler asli dari Kaggle
with open("config.json", "r") as f:
    config = json.load(f)

with open("feature_order.json", "r") as f:
    feature_order = json.load(f)

model = tf.keras.models.load_model("models/best_multimodal_model.keras")
scaler = joblib.load("models/scaler.pkl")

def preprocess_audio(audio_path):
    sr_target = config["sample_rate"]
    duration = config["duration"]
    n_mels = config["n_mels"]      # Nilainya 128
    n_fft = config["n_fft"]
    hop_length = config["hop_length"]
    
    # 1. Load audio & Resample
    y, sr = librosa.load(audio_path, sr=sr_target)
    
    # 2. Pad / Truncate durasi audio agar konsisten
    target_length = int(sr_target * duration)
    if len(y) < target_length:
        y = np.pad(y, (0, target_length - len(y)), mode='constant')
    else:
        y = y[:target_length]
        
    # 3. Ekstraksi Fitur Log-Mel Spectrogram -> Output awal: (128, 63)
    mel_spec = librosa.feature.melspectrogram(y=y, sr=sr, n_mels=n_mels, n_fft=n_fft, hop_length=hop_length)
    log_mel = librosa.power_to_db(mel_spec, ref=np.max)
    
    # 4. Ekstraksi Fitur MFCC dipaksa n_mfcc=120 -> Output awal: (120, 63)
    mfcc = librosa.feature.mfcc(y=y, sr=sr, n_mfcc=120, n_fft=n_fft, hop_length=hop_length)
    
    # 5. PENYESUAIAN DIMENSI INDEPENDEN SESUAI ARSITEKTUR MODEL
    # Log-Mel: Transpose (128, 63) -> (63, 128) lalu pasang Batch & Channel -> Format Akhir: (1, 63, 128, 1)
    log_mel = log_mel.T
    log_mel = np.expand_dims(np.expand_dims(log_mel, axis=-1), axis=0)
    
    # MFCC: Transpose (120, 63) -> (63, 120) lalu CUKUP pasang Batch -> Format Akhir: (1, 63, 120)
    mfcc = mfcc.T
    mfcc = np.expand_dims(mfcc, axis=0)  # Tanpa axis=-1 karena model tidak meminta dimensi channel!
    
    return log_mel, mfcc

@app.post("/predict")
async def predict(
    file: UploadFile = File(...),
    age: int = Form(...),
    height: float = Form(...),  # Diterima dari web
    weight: float = Form(...),  # Diterima dari web
    reported_cough_dur: int = Form(...),
    sex: int = Form(...),
    weight_loss: int = Form(...),
    smoke_lweek: int = Form(...),
    fever: int = Form(...),
    night_sweats: int = Form(...)
):
    temp_audio = f"temp_{file.filename}"
    with open(temp_audio, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
        
    try:
        # A. Ekstraksi Audio dengan bentuk matriks independen yang presisi
        input_logmel, input_mfcc = preprocess_audio(temp_audio)
        
        # B. HITUNG BMI SECARA DINAMIS
        tinggi_meter = height / 100.0
        bmi_value = weight / (tinggi_meter ** 2)
        
        # C. Kumpulkan semua variabel ke dictionary
        data_klinis_mentah = {
            "age": age,
            "BMI": bmi_value,
            "reported_cough_dur": reported_cough_dur,
            "sex": sex,
            "weight_loss": weight_loss,
            "smoke_lweek": smoke_lweek,
            "fever": fever,
            "night_sweats": night_sweats
        }
        
        # D. Susun array berurutan mutlak mengikuti feature_order.json (8 Kolom)
        fitur_terurut = []
        for col in feature_order["features"]:
            fitur_terurut.append(data_klinis_mentah[col])
            
        # E. Lakukan Scaling Statistik dengan scaler.pkl asli dari Kaggle
        array_klinis = np.array([fitur_terurut], dtype=np.float32)
        input_klinis_scaled = scaler.transform(array_klinis)
        
        # F. Jalankan Prediksi ke Model Multimodal Keras [Audio1, Audio2, Klinis]
        prediksi_raw = model.predict([input_logmel, input_mfcc, input_klinis_scaled])
        probabilitas = float(prediksi_raw[0][0])
        
        kesimpulan = "Terindikasi Positif Tuberkulosis (TB)" if probabilitas >= 0.5 else "Terindikasi Negatif (Bukan TB)"
        
        return {
            "status": "success", 
            "prediction": kesimpulan, 
            "probability": probabilitas,
            "calculated_bmi": float(bmi_value)
        }
        
    except Exception as e:
        return {"status": "error", "message": str(e)}
    finally:
        if os.path.exists(temp_audio):
            os.remove(temp_audio)

if __name__ == "__main__":
    # Menggunakan port 8001 untuk menghindari bentrok port 8000 yang terkunci proses hantu
    uvicorn.run(app, host="127.0.0.1", port=8001)