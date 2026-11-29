# 🎬 VDO Downloader

ดาวน์โหลดวีดีโอคุณภาพสูงจาก YouTube, Facebook, Instagram, TikTok, Reels, Shorts, Stories และ X (Twitter) เพียงวาง URL

---

## ✨ คุณสมบัติ

- 🔗 วาง URL แล้วกด "วิเคราะห์" — ระบบดึงข้อมูลวีดีโอและ thumbnail อัตโนมัติ
- 📺 เลือกคุณภาพได้: 4K / 1080p / 720p / 480p / 360p / เฉพาะเสียง
- 🎬 เลือก format: MP4, WebM, MP3, M4A
- ⚡ ดาวน์โหลดแบบ real-time ผ่าน WebSocket (เห็น progress สด)
- 🔒 ไฟล์ถูกลบอัตโนมัติหลัง 1 ชั่วโมง
- 📱 Responsive รองรับมือถือและ Desktop

## 🌐 แพลตฟอร์มที่รองรับ

| แพลตฟอร์ม | ประเภทเนื้อหา |
|-----------|--------------|
| YouTube | วีดีโอ, Shorts |
| Facebook | วีดีโอ, Reels |
| Instagram | Posts, Reels, Stories |
| TikTok | วีดีโอ |
| X (Twitter) | วีดีโอ |
| และอื่นๆ 1000+ เว็บไซต์ | ผ่าน yt-dlp |

## 🚀 วิธีรัน

### ต้องการ
- Python 3.9+
- ffmpeg (`brew install ffmpeg`)

### รันด้วย Script

```bash
bash start.sh
```

เปิดเบราว์เซอร์ที่ [http://localhost:8000](http://localhost:8000)

### รันด้วยตนเอง

```bash
# สร้าง virtual environment
python3 -m venv .venv
source .venv/bin/activate

# ติดตั้ง dependencies
pip install -r requirements.txt

# รันเซิร์ฟเวอร์
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

## 📁 โครงสร้างโปรเจกต์

```
VDO Downloader/
├── main.py              ← FastAPI backend
├── requirements.txt     ← Python dependencies
├── start.sh             ← Script รัน app
├── downloads/           ← ไฟล์ที่ดาวน์โหลด (สร้างอัตโนมัติ)
└── static/
    ├── index.html       ← UI หลัก
    ├── style.css        ← Styles
    └── app.js           ← Frontend logic
```

## 🔌 API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/` | เปิดหน้า Web UI |
| `POST` | `/api/info` | ดึงข้อมูลวีดีโอ |
| `POST` | `/api/download/start` | เริ่มดาวน์โหลด (returns job_id) |
| `GET` | `/api/download/status/{job_id}` | ตรวจสอบสถานะ (polling) |
| `WS` | `/ws/{job_id}` | Real-time progress |
| `GET` | `/download/{job_id}` | ดาวน์โหลดไฟล์ |

## ⚠️ ข้อกำหนด

ใช้สำหรับการดาวน์โหลดเนื้อหาที่มีลิขสิทธิ์เป็นของตนเองหรือได้รับอนุญาตเท่านั้น
