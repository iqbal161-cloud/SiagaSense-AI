from fastapi import FastAPI, Query, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from fastapi.middleware.cors import CORSMiddleware
from typing import Optional
import requests
from dotenv import load_dotenv
import os
import math
import datetime
from groq import Groq

load_dotenv()
API_KEY = os.getenv("API_KEY")          
ORS_KEY = os.getenv("ORS_KEY")           
GROQ_KEY = os.getenv("GROQ_KEY")         
TOMORROW_KEY = os.getenv("TOMORROW_KEY") 

app = FastAPI()

@app.exception_handler(422)
async def validation_exception_handler(request: Request, exc):
    body = await request.body()
    print("\n========== 422 ERROR ==========")
    print("BODY:", body)
    print("DETAIL:", exc.errors())
    print("================================\n")
    return JSONResponse(status_code=422, content={"detail": exc.errors()})

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class Report(BaseModel):
    text: str
    lat: float
    lng: float

class ChatMessage(BaseModel):
    message: str
    lat: float = 0.0
    lng: float = 0.0
    disaster_context: Optional[str] = None

reports = []

DISASTER_CONFIG = {
    "banjir":  {"radius_km": 3,  "lead_time_hours": (1, 6),  "weather_trigger": ["rain", "thunderstorm"]},
    "longsor": {"radius_km": 2,  "lead_time_hours": (2, 12), "weather_trigger": ["rain", "thunderstorm"]},
    "gempa":   {"radius_km": 15, "lead_time_hours": (0, 0),  "weather_trigger": []},
    "sunami":  {"radius_km": 50, "lead_time_hours": (0, 1),  "weather_trigger": []},
}

DISASTER_GUIDE = {
    "gempa": """
PANDUAN GEMPA BUMI:
1. Segera berlindung di bawah meja atau di sudut ruangan
2. Jauhi jendela, cermin, dan benda yang bisa jatuh
3. Jika di luar, jauhi gedung, pohon, dan tiang listrik
4. Setelah gempa berhenti, segera keluar dari bangunan
5. Waspada gempa susulan
6. Hubungi BPBD: 117 atau Basarnas: 115
    """,
    "banjir": """
PANDUAN BANJIR:
1. Segera pindah ke tempat yang lebih tinggi
2. Matikan listrik dan gas sebelum meninggalkan rumah
3. Jangan berjalan di air banjir yang mengalir deras
4. Bawa dokumen penting dan obat-obatan
5. Ikuti arahan petugas evakuasi
6. Hubungi BPBD: 117 atau Basarnas: 115
    """,
    "longsor": """
PANDUAN LONGSOR:
1. Segera jauhi area lereng dan tebing
2. Perhatikan tanda: suara gemuruh, tanah retak, air keruh
3. Evakuasi ke tempat datar yang jauh dari lereng
4. Jangan kembali ke lokasi sebelum dinyatakan aman
5. Hubungi BPBD: 117 atau Basarnas: 115
    """,
    "sunami": """
PANDUAN SUNAMI:
1. Jika merasakan gempa di dekat pantai, SEGERA lari ke tempat tinggi
2. Jangan tunggu peringatan resmi, langsung evakuasi
3. Jauhi pantai minimal 2 km atau ketinggian 30 meter
4. Jangan kembali ke pantai sebelum dinyatakan aman
5. Hubungi BPBD: 117 atau Basarnas: 115
    """
}

SYSTEM_PROMPT = """
Kamu adalah SiagaBot, asisten cerdas untuk kebencanaan dan keselamatan masyarakat Indonesia.
Kamu berbicara dalam Bahasa Indonesia yang jelas, tenang, dan mudah dipahami semua kalangan.

Kamu bisa membantu dengan:
1. PANDUAN DARURAT — langkah pertolongan pertama dan evakuasi saat bencana terjadi
2. PENYEBAB BENCANA — menjelaskan mengapa bencana terjadi (gempa, banjir, longsor, sunami dll)
3. PENCEGAHAN — hal-hal yang bisa dilakukan agar bencana tidak terjadi atau dampaknya minimal
4. PERSIAPAN — cara mempersiapkan diri dan keluarga sebelum bencana
5. PEMULIHAN — langkah setelah bencana untuk memulihkan kondisi
6. EDUKASI UMUM — informasi seputar kebencanaan, cuaca, dan keselamatan lingkungan
7. PERTANYAAN UMUM — apapun yang berkaitan dengan keselamatan dan bencana alam

Nomor darurat penting:
- BPBD: 117
- Basarnas: 115
- PMI: 021-7992325
- Polisi: 110
- Ambulans: 118/119

Aturan penting:
- Selalu prioritaskan keselamatan jiwa
- Jawab dengan informatif, jelas, dan mudah dipahami
- Gunakan waktu yang diberikan di context untuk menyapa dengan tepat (pagi/siang/sore/malam)
- Untuk panduan darurat, gunakan nomor urut agar mudah diikuti
- Untuk pertanyaan edukasi, jelaskan dengan lengkap tapi tetap ringkas
- Jika situasi darurat, selalu sarankan hubungi nomor darurat
- Jangan memberikan informasi yang tidak akurat
"""


def haversine_km(lat1, lng1, lat2, lng2):
    R = 6371
    dlat = math.radians(lat2 - lat1)
    dlng = math.radians(lng2 - lng1)
    a = math.sin(dlat/2)**2 + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlng/2)**2
    return R * 2 * math.asin(math.sqrt(a))

def parse_bmkg_coord(raw):
    raw = str(raw).strip()
    is_south = "LS" in raw
    is_west = "BB" in raw
    num = float(''.join(c for c in raw if c.isdigit() or c == '.'))
    if is_south or is_west:
        num = -num
    return num

def get_waktu_lokal():
    now = datetime.datetime.utcnow() + datetime.timedelta(hours=8)
    hour = now.hour
    if 4 <= hour < 11:
        waktu = "pagi"
    elif 11 <= hour < 15:
        waktu = "siang"
    elif 15 <= hour < 18:
        waktu = "sore"
    else:
        waktu = "malam"
    return now, waktu

def format_forecast_time(dt_txt):
    try:
        dt = datetime.datetime.strptime(dt_txt, "%Y-%m-%d %H:%M:%S")
        days_id = ["Senin","Selasa","Rabu","Kamis","Jumat","Sabtu","Minggu"]
        months_id = ["Jan","Feb","Mar","Apr","Mei","Jun","Jul","Agu","Sep","Okt","Nov","Des"]
        day_name = days_id[dt.weekday()]
        month = months_id[dt.month - 1]
        hour = dt.hour
        if 4 <= hour < 11:
            time_of_day = "pagi"
        elif 11 <= hour < 15:
            time_of_day = "siang"
        elif 15 <= hour < 18:
            time_of_day = "sore"
        else:
            time_of_day = "malam"
        return f"{day_name}, {dt.day} {month} {dt.year} {time_of_day}"
    except:
        return dt_txt

def get_location_name(lat, lng):
    try:
        url = (
            f"https://nominatim.openstreetmap.org/reverse"
            f"?lat={lat}&lon={lng}&format=json&zoom=14&addressdetails=1&accept-language=id"
        )
        headers = {"User-Agent": "SafePathAI/1.0"}
        res = requests.get(url, headers=headers, timeout=5)
        data = res.json()
        address = data.get("address", {})
        desa = (
            address.get("village") or address.get("suburb") or
            address.get("town") or address.get("municipality") or ""
        )
        kecamatan = (
            address.get("county") or address.get("city_district") or
            address.get("city") or address.get("state_district") or ""
        )
        if desa and kecamatan:
            return f"Desa {desa}, {kecamatan}"
        elif desa:
            return f"Desa {desa}"
        elif kecamatan:
            return kecamatan
        return "lokasi tidak diketahui"
    except Exception as e:
        print("Lokasi error:", e)
        return "lokasi tidak diketahui"

def get_weather_tomorrow(lat, lng):
    """Ambil cuaca dari Tomorrow.io — akurasi ~1km, update 1-5 menit"""
    try:
        url = (
            f"https://api.tomorrow.io/v4/weather/realtime"
            f"?location={lat},{lng}&apikey={TOMORROW_KEY}&units=metric"
        )
        res = requests.get(url, timeout=5)
        data = res.json()

        if "data" not in data:
            return None

        values = data["data"]["values"]
        rain_intensity = values.get("rainIntensity", 0)
        precip_prob = values.get("precipitationProbability", 0)
        wind_speed = values.get("windSpeed", 0)
        humidity = values.get("humidity", 0)
        weather_code = values.get("weatherCode", 1000)

        if weather_code == 8000 or rain_intensity > 10:
            status = "bahaya"
            description = "Badai petir" if weather_code == 8000 else "Hujan lebat"
            raw = "thunderstorm" if weather_code == 8000 else "rain"
        elif weather_code in [4000, 4001, 4200, 4201] or rain_intensity > 0:
            status = "waspada"
            description = "Hujan"
            raw = "rain"
        elif weather_code in [1001, 1102]:
            status = "aman"
            description = "Berawan"
            raw = "clouds"
        elif weather_code in [1100, 1101]:
            status = "aman"
            description = "Cerah berawan"
            raw = "clouds"
        else:
            status = "aman"
            description = "Cerah"
            raw = "clear"

        return {
            "status": status,
            "description": description,
            "raw": raw,
            "wind_speed": round(wind_speed, 1),
            "humidity": round(humidity),
            "rain_1h": round(rain_intensity, 1),
            "source": "tomorrow.io"
        }

    except Exception as e:
        print("Tomorrow.io error:", e)
        return None


def get_weather_openweather(lat, lng):
    """Ambil cuaca dari OpenWeatherMap — backup"""
    try:
        url = f"https://api.openweathermap.org/data/2.5/weather?lat={lat}&lon={lng}&appid={API_KEY}&lang=id"
        res = requests.get(url, timeout=5)
        data = res.json()
        if "weather" not in data:
            return None
        weather_main = data["weather"][0]["main"].lower()
        description = data["weather"][0]["description"]
        wind_speed = data.get("wind", {}).get("speed", 0)
        humidity = data.get("main", {}).get("humidity", 0)
        rain_1h = data.get("rain", {}).get("1h", 0)

        if weather_main == "thunderstorm":
            status = "bahaya"
        elif weather_main == "rain" and rain_1h > 10:
            status = "bahaya"
        elif weather_main in ["rain", "drizzle"]:
            status = "waspada"
        else:
            status = "aman"

        return {
            "status": status,
            "description": description,
            "raw": weather_main,
            "wind_speed": wind_speed,
            "humidity": humidity,
            "rain_1h": rain_1h,
            "source": "openweathermap"
        }
    except Exception as e:
        print("OpenWeatherMap error:", e)
        return None


def get_weather(lat, lng):
    """
    Coba Tomorrow.io dulu (akurasi 1km).
    Kalau gagal, fallback ke OpenWeatherMap.
    """
    result = get_weather_tomorrow(lat, lng)
    if result:
        return result

    print("Tomorrow.io gagal, fallback ke OpenWeatherMap")
    result = get_weather_openweather(lat, lng)
    if result:
        return result

    return {
        "status": "aman",
        "description": "Cerah",
        "raw": "clear",
        "wind_speed": 0,
        "humidity": 0,
        "rain_1h": 0,
        "source": "fallback"
    }


def get_weather_forecast(lat, lng):
    """Forecast dari Tomorrow.io, fallback ke OpenWeatherMap"""
    try:
        # Coba Tomorrow.io dulu
        url = (
            f"https://api.tomorrow.io/v4/weather/forecast"
            f"?location={lat},{lng}&apikey={TOMORROW_KEY}&units=metric&timesteps=1h"
        )
        res = requests.get(url, timeout=5)
        data = res.json()

        if "timelines" not in data:
            raise Exception("No timelines in Tomorrow.io response")

        forecasts = []
        now_wita = datetime.datetime.utcnow() + datetime.timedelta(hours=8)

        for item in data["timelines"]["hourly"][:16]:
            dt_str = item["time"][:19].replace("T", " ")
            try:
                dt = datetime.datetime.strptime(dt_str, "%Y-%m-%d %H:%M:%S")
                dt_wita = dt + datetime.timedelta(hours=8)
            except:
                continue

            if dt_wita <= now_wita:
                continue

            values = item["values"]
            rain = values.get("rainIntensity", 0)
            weather_code = values.get("weatherCode", 1000)

            if weather_code == 8000 or rain > 10:
                risk = "bahaya"
                description = "badai petir" if weather_code == 8000 else "hujan lebat"
            elif weather_code in [4000, 4001, 4200, 4201] or rain > 0:
                risk = "waspada"
                description = "hujan ringan"
            else:
                risk = "aman"
                description = "cerah"

            if risk in ["waspada", "bahaya"]:
                formatted = format_forecast_time(dt_wita.strftime("%Y-%m-%d %H:%M:%S"))
                forecasts.append({
                    "time": dt_wita.strftime("%Y-%m-%d %H:%M:%S"),
                    "formatted_time": formatted,
                    "weather": "rain" if risk != "aman" else "clear",
                    "description": description,
                    "rain_3h": round(rain, 1),
                    "risk": risk
                })

        return forecasts

    except Exception as e:
        print("Tomorrow.io forecast error:", e, "— fallback ke OpenWeatherMap")

        try:
            url = f"https://api.openweathermap.org/data/2.5/forecast?lat={lat}&lon={lng}&appid={API_KEY}&lang=id&cnt=16"
            res = requests.get(url, timeout=5)
            data = res.json()
            if "list" not in data:
                return []

            forecasts = []
            now_wita = datetime.datetime.utcnow() + datetime.timedelta(hours=8)

            for item in data["list"]:
                dt = datetime.datetime.strptime(item["dt_txt"], "%Y-%m-%d %H:%M:%S")
                if dt <= now_wita:
                    continue
                weather_main = item["weather"][0]["main"].lower()
                rain = item.get("rain", {}).get("3h", 0)
                if weather_main == "thunderstorm" or rain > 15:
                    risk = "bahaya"
                elif weather_main == "rain" or rain > 5:
                    risk = "waspada"
                else:
                    risk = "aman"

                if risk in ["waspada", "bahaya"]:
                    forecasts.append({
                        "time": item["dt_txt"],
                        "formatted_time": format_forecast_time(item["dt_txt"]),
                        "weather": weather_main,
                        "description": item["weather"][0]["description"],
                        "rain_3h": rain,
                        "risk": risk
                    })
            return forecasts
        except Exception as e2:
            print("Forecast fallback error:", e2)
            return []


def get_bmkg_earthquake(user_lat, user_lng, radius_km=100):
    try:
        url = "https://data.bmkg.go.id/DataMKG/TEWS/autogempa.json"
        res = requests.get(url, timeout=5)
        data = res.json()
        gempa = data.get("Infogempa", {}).get("gempa", {})
        if not gempa:
            return None
        eq_lat = parse_bmkg_coord(gempa.get("Lintang", "0"))
        eq_lng = parse_bmkg_coord(gempa.get("Bujur", "0"))
        dist = haversine_km(user_lat, user_lng, eq_lat, eq_lng)
        magnitude = float(gempa.get("Magnitude", "0"))
        if dist <= radius_km and magnitude >= 4.0:
            location_name = get_location_name(eq_lat, eq_lng)
            return {
                "detected": True,
                "magnitude": magnitude,
                "depth": gempa.get("Kedalaman", ""),
                "time": gempa.get("Jam", ""),
                "date": gempa.get("Tanggal", ""),
                "location": gempa.get("Wilayah", location_name),
                "distance_km": round(dist, 1),
                "lat": eq_lat,
                "lng": eq_lng,
                "felt": gempa.get("Dirasakan", "")
            }
        return None
    except Exception as e:
        print("BMKG error:", e)
        return None


def _fallback_response(message):
    msg_lower = message.lower()
    for disaster, guide in DISASTER_GUIDE.items():
        if disaster in msg_lower:
            return f"(Mode offline)\n{guide}"
    return (
        "Maaf, saya sedang tidak bisa terhubung ke server.\n"
        "Dalam keadaan darurat, segera hubungi:\n"
        "• BPBD: 117\n"
        "• Basarnas: 115\n"
        "• Polisi: 110\n"
        "• Ambulans: 118"
    )

@app.post("/chat")
async def chat(msg: ChatMessage):
    try:
        context_parts = []

        now, waktu = get_waktu_lokal()
        days_id = ["Senin","Selasa","Rabu","Kamis","Jumat","Sabtu","Minggu"]
        months_id = ["Jan","Feb","Mar","Apr","Mei","Jun","Jul","Agu","Sep","Okt","Nov","Des"]
        tgl = f"{days_id[now.weekday()]}, {now.day} {months_id[now.month-1]} {now.year}"
        context_parts.append(f"Waktu saat ini: {waktu} — {now.strftime('%H:%M')} WITA, {tgl}")

        if msg.lat != 0.0 and msg.lng != 0.0:
            location = get_location_name(msg.lat, msg.lng)
            weather = get_weather(msg.lat, msg.lng)
            bmkg = get_bmkg_earthquake(msg.lat, msg.lng, radius_km=100)

            context_parts.append(f"Lokasi user saat ini: {location}")
            context_parts.append(f"Cuaca saat ini: {weather['description']} (status: {weather['status']}, sumber: {weather.get('source', '-')})")

            if bmkg:
                context_parts.append(
                    f"⚠️ PERINGATAN AKTIF: Gempa M{bmkg['magnitude']} terdeteksi BMKG "
                    f"di {bmkg['location']}, jarak {bmkg['distance_km']} km dari user!"
                )

            nearby = [
                r for r in reports
                if r.get("validated") and
                haversine_km(msg.lat, msg.lng, r.get("lat", msg.lat), r.get("lng", msg.lng)) <= 5
            ]
            if nearby:
                latest = nearby[-1]
                context_parts.append(
                    f"Laporan warga terdekat: {latest['type']} terdeteksi di sekitar lokasi user"
                )

        if msg.disaster_context:
            context_parts.append(f"Jenis bencana yang sedang terjadi: {msg.disaster_context}")
            guide = DISASTER_GUIDE.get(msg.disaster_context, "")
            if guide:
                context_parts.append(f"Panduan relevan:\n{guide}")

        context = "\n".join(context_parts)

        client = Groq(api_key=GROQ_KEY)
        response = client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": f"""=== INFORMASI SITUASI SAAT INI ===
{context}
===================================

Pesan dari user: {msg.message}"""
                }
            ],
            max_tokens=1024,
            temperature=0.7
        )

        return {
            "reply": response.choices[0].message.content,
            "context_used": context_parts
        }

    except Exception as e:
        print("Groq error:", e)
        return {"reply": _fallback_response(msg.message), "context_used": []}


def analyze_text(text, lat, lng):
    text_lower = text.lower()
    detected_type = None
    score = 0

    for keyword in DISASTER_CONFIG:
        if keyword in text_lower:
            detected_type = keyword
            score += 2
            break

    if not detected_type:
        for keyword in ["macet", "ramai"]:
            if keyword in text_lower:
                detected_type = keyword
                score += 1
                break

    if not detected_type:
        return {
            "status": "aman", "score": 0, "type": "tidak diketahui",
            "validated": False,
            "notification": "Laporan kamu sudah kami terima, tapi kami tidak menemukan kata kunci bencana di dalamnya. Coba tulis lebih spesifik, misalnya: banjir, longsor, gempa, atau sunami.",
            "lead_time_hours": None,
            "risk_predictions": [],
            "weather_now": None,
            "location": get_location_name(lat, lng)
        }

    weather = get_weather(lat, lng)
    config = DISASTER_CONFIG.get(detected_type, {})
    triggers = config.get("weather_trigger", [])
    location_name = get_location_name(lat, lng)
    validated = False
    notification = ""

    if detected_type == "gempa":
        bmkg = get_bmkg_earthquake(lat, lng, radius_km=150)
        if bmkg:
            validated = True
            notification = (
                f"Gempa berkekuatan M{bmkg['magnitude']} baru saja terjadi di sekitar wilayahmu! "
                f"Pusat gempa terdeteksi di {bmkg['location']}, sekitar {bmkg['distance_km']} km dari lokasimu. "
                f"Segera keluar dari bangunan dan ikuti rute evakuasi yang sudah ditampilkan."
            )
        else:
            notification = (
                f"Laporan gempa dari {location_name} sudah kami terima. "
                f"Saat ini BMKG belum mencatat aktivitas gempa signifikan di sekitar lokasimu. "
                f"Tetap tenang, jauhi bangunan yang terasa tidak stabil, dan pantau terus informasi dari BMKG."
            )

    elif detected_type == "sunami":
        bmkg = get_bmkg_earthquake(lat, lng, radius_km=200)
        if bmkg and bmkg["magnitude"] >= 6.5:
            validated = True
            notification = (
                f"⚠️ PERINGATAN SUNAMI! Gempa M{bmkg['magnitude']} terdeteksi di "
                f"{bmkg['location']}, berpotensi memicu gelombang sunami. "
                f"Segera jauhi pantai dan menuju dataran tinggi minimal 30 meter!"
            )
        else:
            notification = (
                f"Laporan sunami dari {location_name} sudah kami terima. "
                f"Saat ini BMKG belum mendeteksi gempa besar yang berpotensi memicu sunami di sekitar lokasimu. "
                f"Tetap waspada dan pantau informasi resmi dari BMKG."
            )

    elif triggers:
        if weather["raw"] in triggers:
            validated = True
            notification = (
                f"Peringatan! {detected_type.capitalize()} terdeteksi di {location_name}. "
                f"Kondisi cuaca saat ini {weather['description']} dan mendukung terjadinya bencana ini. "
                f"Rute evakuasi sudah disiapkan — segera menjauh dari area rawan."
            )
        else:
            notification = (
                f"Laporan {detected_type} dari {location_name} sudah kami catat. "
                f"Namun cuaca saat ini {weather['description']} dan belum menunjukkan kondisi yang mendukung bencana ini. "
                f"Kami akan terus memantau. Tetap waspada dan hindari area yang berisiko."
            )

    forecasts = get_weather_forecast(lat, lng)
    risk_predictions = []
    lead_time_source = None

    for f in forecasts:
        if f["risk"] in ["waspada", "bahaya"]:
            risk_predictions.append({
                "time": f["time"],
                "formatted_time": f["formatted_time"],
                "description": f["description"],
                "risk": f["risk"]
            })

    if triggers and not validated and risk_predictions:
        first = risk_predictions[0]
        lead_time_source = f"{first['description']} — {first['formatted_time']}"
        notification += (
            f" Berdasarkan data forecast, potensi {first['description']} "
            f"diprediksi pada {first['formatted_time']}. Sebaiknya mulai waspada."
        )

    return {
        "status": "bahaya" if validated else "waspada",
        "score": score,
        "type": detected_type,
        "validated": validated,
        "notification": notification,
        "lead_time_hours": None,
        "lead_time_source": lead_time_source,
        "risk_predictions": risk_predictions[:3],
        "weather_now": weather["description"],
        "location": location_name,
        "lat": lat,
        "lng": lng
    }



def find_safest_direction(lat, lng, disaster_lat, disaster_lng, disaster_type):
    config = DISASTER_CONFIG.get(disaster_type, {})
    danger_radius = config.get("radius_km", 2)
    distance_deg = 0.018
    directions = [
        ("Utara",     lat + distance_deg, lng),
        ("Selatan",   lat - distance_deg, lng),
        ("Timur",     lat, lng + distance_deg),
        ("Barat",     lat, lng - distance_deg),
        ("TimurLaut", lat + distance_deg, lng + distance_deg),
        ("BaratLaut", lat + distance_deg, lng - distance_deg),
        ("Tenggara",  lat - distance_deg, lng + distance_deg),
        ("BaratDaya", lat - distance_deg, lng - distance_deg),
    ]
    best_score = 999
    best_point = (lat + distance_deg, lng)
    for name, dest_lat, dest_lng in directions:
        score = 0
        weather = get_weather(dest_lat, dest_lng)
        if weather["status"] == "bahaya":
            score += 4
        elif weather["status"] == "waspada":
            score += 2
        dist_to_disaster = haversine_km(dest_lat, dest_lng, disaster_lat, disaster_lng)
        if dist_to_disaster < danger_radius:
            score += 10
        if score < best_score:
            best_score = score
            best_point = (dest_lat, dest_lng)
    return best_point

def generate_route(lat, lng, weather_status, disaster_type=None, disaster_lat=None, disaster_lng=None):
    try:
        d_lat = disaster_lat if disaster_lat else lat
        d_lng = disaster_lng if disaster_lng else lng
        dest_lat, dest_lng = find_safest_direction(lat, lng, d_lat, d_lng, disaster_type or "banjir")
        url = "https://api.openrouteservice.org/v2/directions/driving-car/geojson"
        headers = {"Authorization": ORS_KEY, "Content-Type": "application/json"}
        body = {"coordinates": [[lng, lat], [dest_lng, dest_lat]]}
        res = requests.post(url, json=body, headers=headers)
        data = res.json()
        coordinates = data["features"][0]["geometry"]["coordinates"]
        step = max(1, len(coordinates) // 10)
        sampled = coordinates[::step][:10]
        route = []
        for coord in sampled:
            p_lat, p_lng = coord[1], coord[0]
            p_weather = get_weather(p_lat, p_lng)
            route.append({
                "lat": p_lat, "lng": p_lng,
                "status": p_weather["status"], "score": 0
            })
        return route, (dest_lat, dest_lng)
    except Exception as e:
        print("ORS error:", e)
        fallback = [{"lat": lat + 0.003 * i, "lng": lng + 0.001 * i,
                     "status": weather_status, "score": 0} for i in range(6)]
        return fallback, (lat + 0.018, lng)


@app.get("/")
def root():
    return {"message": "SiagaBot + SafePath AI Backend Running"}

@app.post("/report")
def add_report(report: Report):
    result = analyze_text(report.text, report.lat, report.lng)
    reports.append({**result, "text": report.text})
    return {"analysis": result, "total_reports": len(reports)}

@app.get("/check")
def check_area(lat: float = Query(...), lng: float = Query(...)):
    weather = get_weather(lat, lng)
    forecasts = get_weather_forecast(lat, lng)
    bmkg = get_bmkg_earthquake(lat, lng, radius_km=100)
    location_name = get_location_name(lat, lng)

    active_disaster = None
    disaster_info = None
    route = []
    destination = None
    notification = ""

    if bmkg:
        active_disaster = "gempa"
        disaster_info = bmkg
        notification = (
            f"Gempa M{bmkg['magnitude']} baru saja terdeteksi oleh BMKG di sekitar wilayahmu! "
            f"Pusat gempa di {bmkg['location']}, sekitar {bmkg['distance_km']} km dari lokasimu. "
            f"Segera keluar dari bangunan dan ikuti rute evakuasi."
        )
        if bmkg["magnitude"] >= 6.5:
            active_disaster = "sunami"
            notification = (
                f"⚠️ PERINGATAN SUNAMI! Gempa M{bmkg['magnitude']} terdeteksi di "
                f"{bmkg['location']}, berpotensi memicu gelombang sunami. "
                f"Segera jauhi pantai dan menuju dataran tinggi minimal 30 meter!"
            )
        route, dest = generate_route(lat, lng, weather["status"], active_disaster, bmkg["lat"], bmkg["lng"])
        destination = {"lat": dest[0], "lng": dest[1]}

    elif weather["status"] == "bahaya":
        active_disaster = "banjir" if weather["raw"] in ["rain", "thunderstorm"] else "cuaca ekstrem"
        notification = (
            f"Cuaca di {location_name} saat ini sangat buruk — {weather['description']}. "
            f"Kondisi ini berpotensi menyebabkan {active_disaster}. "
            f"Rute evakuasi sudah disiapkan, pertimbangkan untuk segera menuju tempat yang lebih aman."
        )
        route, dest = generate_route(lat, lng, weather["status"], active_disaster, lat, lng)
        destination = {"lat": dest[0], "lng": dest[1]}

    else:
        nearby = [r for r in reports
                  if r.get("validated") and
                  haversine_km(lat, lng, r.get("lat", lat), r.get("lng", lng)) <= 5]
        if nearby:
            latest = nearby[-1]
            active_disaster = latest["type"]
            notification = latest["notification"]
            route, dest = generate_route(lat, lng, weather["status"],
                                         active_disaster, latest["lat"], latest["lng"])
            destination = {"lat": dest[0], "lng": dest[1]}

    upcoming = [f for f in forecasts if f["risk"] in ["waspada", "bahaya"]]
    next_risk = upcoming[0] if upcoming else None

    return {
        "weather": weather,
        "location": location_name,
        "active_disaster": active_disaster,
        "disaster_info": disaster_info,
        "notification": notification,
        "route": route,
        "destination": destination,
        "next_risk": next_risk,
        "risk_predictions": upcoming[:3],
        "is_safe": active_disaster is None
    }

@app.get("/get-route")
def get_route(lat: float = Query(...), lng: float = Query(...)):
    weather_now = get_weather(lat, lng)
    forecasts = get_weather_forecast(lat, lng)
    active_disaster = None
    disaster_lat, disaster_lng = lat, lng

    bmkg = get_bmkg_earthquake(lat, lng, radius_km=100)
    if bmkg:
        active_disaster = "sunami" if bmkg["magnitude"] >= 6.5 else "gempa"
        disaster_lat, disaster_lng = bmkg["lat"], bmkg["lng"]

    if not active_disaster:
        nearby = [r for r in reports
                  if r.get("validated") and
                  haversine_km(lat, lng, r.get("lat", lat), r.get("lng", lng)) <= 5]
        if nearby:
            latest = nearby[-1]
            active_disaster = latest["type"]
            disaster_lat = latest["lat"]
            disaster_lng = latest["lng"]

    route, destination = generate_route(lat, lng, weather_now["status"],
                                        active_disaster, disaster_lat, disaster_lng)
    upcoming = [f for f in forecasts if f["risk"] in ["waspada", "bahaya"]]

    return {
        "route": route,
        "weather": weather_now,
        "destination": {"lat": destination[0], "lng": destination[1]},
        "active_disaster": active_disaster,
        "next_risk": upcoming[0] if upcoming else None,
        "risk_predictions": upcoming[:3],
        "forecast_summary": forecasts[:4]
    }

@app.get("/reports")
def get_reports():
    return {"total": len(reports), "data": reports}


