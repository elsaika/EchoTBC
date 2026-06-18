import streamlit as st
import requests

st.set_page_config(page_title="Sistem Skrining TB", layout="centered")

st.title("🔬 Aplikasi Skrining TB Berbasis Kecerdasan Buatan")
st.write("Integrasi data klinis demografi dengan analisis karakteristik suara batuk secara *real-time*.")
st.divider()

st.subheader("1. Pengisian Variabel Klinis Pasien")
c1, c2 = st.columns(2)

with c1:
    age = st.number_input("Usia Pasien (Tahun)", min_value=1, max_value=110, value=25)
    height = st.number_input("Tinggi Badan (cm)", min_value=40.0, max_value=230.0, value=170.0)
    weight = st.number_input("Berat Badan (kg)", min_value=5.0, max_value=150.0, value=60.0)
    cough_dur = st.number_input("Durasi Batuk Berlanjut (Hari)", min_value=0, max_value=100, value=14)

with c2:
    sex_sel = st.selectbox("Jenis Kelamin", ["Laki-Laki", "Perempuan"])
    fever_sel = st.selectbox("Mengalami Gejala Demam?", ["Tidak", "Ya"])
    weight_loss_sel = st.selectbox("Mengalami Penurunan Berat Badan Drastis?", ["Tidak", "Ya"])
    smoke_sel = st.selectbox("Merokok dalam Seminggu Terakhir?", ["Tidak", "Ya"])
    sweats_sel = st.selectbox("Mengalami Keringat Malam Tanpa Aktivitas?", ["Tidak", "Ya"])

# Pemetaan biner (0/1)
sex = 1 if sex_sel == "Laki-Laki" else 0
fever = 1 if fever_sel == "Ya" else 0
weight_loss = 1 if weight_loss_sel == "Ya" else 0
smoke = 1 if smoke_sel == "Ya" else 0
night_sweats = 1 if sweats_sel == "Ya" else 0

st.divider()
st.subheader("2. Sampel Rekaman Audio Batuk")
audio_file = st.file_uploader("Unggah berkas audio batuk pasien (.wav)", type=["wav"])

if audio_file is not None:
    st.audio(audio_file, format="audio/wav")

st.divider()
if st.button("🚀 Hitung Estimasi Diagnosis Multimodal", type="primary"):
    if audio_file is None:
        st.error("Silakan unggah file audio batuk terlebih dahulu.")
    else:
        with st.spinner("Server sedang memproses ekstraksi parameter statistik & kalkulasi model..."):
            try:
                # Siapkan file dan data form untuk dilempar ke FastAPI
                files = {"file": (audio_file.name, audio_file.getvalue(), "audio/wav")}
                data = {
                    "age": age, "height": height, "weight": weight, "reported_cough_dur": cough_dur,
                    "sex": sex, "weight_loss": weight_loss, "smoke_lweek": smoke, "fever": fever, "night_sweats": night_sweats
                }
                
                res = requests.post("http://127.0.0.1:8001/predict", files=files, data=data)
                
                if res.status_code == 200:
                    hasil = res.json()
                    if hasil["status"] == "success":
                        st.success("Analisis Model Berhasil Diselesaikan!")
                        
                        # Tampilkan metrik utama hasil diagnosis dan BMI yang dihitung backend
                        st.metric("Hasil Klasifikasi AI", hasil["prediction"])
                        st.metric("BMI Pasien (Dihitung Otomatis)", f"{hasil['calculated_bmi']:.2f}")
                        st.metric("Confidence Score (Probabilitas)", f"{hasil['probability']:.2%}")
                        
                        st.progress(hasil["probability"])
                    else:
                        st.error(f"Gagal memproses data: {hasil['message']}")
                else:
                    st.error("Terjadi pemutusan komunikasi dengan server backend.")
            except requests.exceptions.ConnectionError:
                st.error("Gagal terhubung ke Backend. Jalankan perintah `python backend.py` terlebih dahulu di terminal.")