import { useState, useEffect, useCallback, useRef } from "react";
import axios from "axios";
import Swal from "sweetalert2";
import { MapContainer, TileLayer, Polyline, CircleMarker, Marker, Popup, useMap } from "react-leaflet";
import "leaflet/dist/leaflet.css";
import L from "leaflet";

const userIcon = L.divIcon({
  className: "",
  html: `<div style="width:16px;height:16px;background:#3b82f6;border:3px solid white;border-radius:50%;box-shadow:0 0 0 4px #3b82f680;"></div>`,
  iconSize: [16, 16], iconAnchor: [8, 8]
});

const disasterIcon = L.divIcon({
  className: "disaster-marker",
  html: `<div style="width:20px;height:20px;background:#ef4444;border:3px solid white;border-radius:50%;box-shadow:0 0 0 4px #ef444460;"></div>`,
  iconSize: [20, 20], iconAnchor: [10, 10]
});

function RecenterMap({ position }) {
  const map = useMap();
  useEffect(() => { map.setView(position, 13); }, [position]);
  return null;
}

function App() {
  const [route, setRoute] = useState([]);
  const [text, setText] = useState("");
  const [position, setPosition] = useState([-8.65, 115.22]);
  const [weather, setWeather] = useState(null);
  const [activeDisaster, setActiveDisaster] = useState(null);
  const [disasterInfo, setDisasterInfo] = useState(null);
  const [nextRisk, setNextRisk] = useState(null);
  const [riskPredictions, setRiskPredictions] = useState([]);
  const [notification, setNotification] = useState(null);
  const [locationName, setLocationName] = useState("");
  const [loading, setLoading] = useState(false);

  const [messages, setMessages] = useState([{
    role: "bot",
    text: "Halo! Saya SiagaBot 🤖\n\nSaya bisa membantu kamu dengan:\n• 📖 Panduan keselamatan saat bencana\n• 🔍 Penyebab terjadinya bencana\n• 🛡️ Cara pencegahan dan persiapan\n• 💊 Pertolongan pertama korban bencana\n\nUntuk mencari jalur evakuasi, gunakan form 'Kirim Laporan' di sebelah kiri.\n\nAda yang ingin kamu tanyakan?"
  }]);
  const [chatInput, setChatInput] = useState("");
  const [chatLoading, setChatLoading] = useState(false);
  const [isListening, setIsListening] = useState(false);
  const messagesEndRef = useRef(null);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  useEffect(() => {
    if (!notification) return;
    const timer = setTimeout(() => setNotification(null), 60000);
    return () => clearTimeout(timer);
  }, [notification]);

  const checkArea = useCallback(async (lat, lng) => {
    try {
      setLoading(true);
      const res = await axios.get("http://127.0.0.1:8000/check", { params: { lat, lng } });
      const d = res.data;
      setWeather(d.weather);
      setLocationName(d.location);
      setActiveDisaster(d.active_disaster);
      setDisasterInfo(d.disaster_info);
      setNextRisk(d.next_risk);
      setRiskPredictions(d.risk_predictions || []);

      if (!d.is_safe) {
        setRoute(d.route);
        setNotification({ type: "danger", message: d.notification });
        Swal.fire({
          title: "🚨 Peringatan Darurat!",
          html: `
            <div style="text-align:left;font-size:14px">
              <div style="background:#450a0a;border-radius:10px;padding:12px 16px;margin-bottom:12px;border-left:4px solid #ef4444;font-size:13px;line-height:1.7;color:#fca5a5">${d.notification}</div>
              <div style="display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-bottom:8px">
                <div style="background:#1e293b;padding:10px 14px;border-radius:8px">
                  <div style="color:#64748b;font-size:11px;margin-bottom:2px">LOKASI KAMU</div>
                  <div style="color:white;font-weight:600">📍 ${d.location}</div>
                </div>
                <div style="background:#1e293b;padding:10px 14px;border-radius:8px">
                  <div style="color:#64748b;font-size:11px;margin-bottom:2px">ANCAMAN</div>
                  <div style="color:#ef4444;font-weight:600">⚡ ${d.active_disaster?.toUpperCase()}</div>
                </div>
                <div style="background:#1e293b;padding:10px 14px;border-radius:8px">
                  <div style="color:#64748b;font-size:11px;margin-bottom:2px">CUACA WILAYAH</div>
                  <div style="color:white;font-weight:600">🌤️ ${d.weather?.description || '-'}</div>
                </div>
                <div style="background:#1e293b;padding:10px 14px;border-radius:8px">
                  <div style="color:#64748b;font-size:11px;margin-bottom:2px">STATUS</div>
                  <div style="color:#ef4444;font-weight:600">🔴 BAHAYA</div>
                </div>
              </div>
              <div style="background:#052e16;border-radius:8px;padding:10px 14px;border-left:4px solid #22c55e;font-size:13px;color:#86efac">
                🗺️ Rute evakuasi sudah ditampilkan di peta — segera ikuti jalur hijau
              </div>
            </div>`,
          background: "#0f172a", color: "#fff",
          confirmButtonText: "Lihat Rute Evakuasi →",
          confirmButtonColor: "#ef4444",
          timer: 60000, timerProgressBar: true
        });
      } else if (d.next_risk) {
        setNotification({
          type: "warning",
          message: `Heads up! Diprediksi akan ada ${d.next_risk.description} pada ${d.next_risk.formatted_time || d.next_risk.time} — tetap pantau kondisi cuaca.`
        });
      }
    } catch (err) {
      console.log("Check error:", err);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        const lat = pos.coords.latitude;
        const lng = pos.coords.longitude;
        setPosition([lat, lng]);
        checkArea(lat, lng);
      },
      () => {
        console.log("Gagal ambil lokasi, pakai default Bali");
        checkArea(-8.65, 115.22);
      }
    );
  }, [checkArea]);

  const sendReport = async () => {
    if (!text.trim()) {
      Swal.fire({ title: "Isi laporan dulu!", icon: "warning" });
      return;
    }
    Swal.fire({ title: "Memproses laporan...", allowOutsideClick: false, didOpen: () => Swal.showLoading() });

    try {
      const res = await axios.post("http://127.0.0.1:8000/report", {
        text, lat: position[0], lng: position[1]
      });
      const data = res.data.analysis;

      if (data.validated) {
        setActiveDisaster(data.type);
        setNotification({ type: "danger", message: data.notification });
        const routeRes = await axios.get("http://127.0.0.1:8000/get-route", {
          params: { lat: position[0], lng: position[1] }
        });
        setRoute(routeRes.data.route);
        setWeather(routeRes.data.weather);
        setRiskPredictions(routeRes.data.risk_predictions || []);
      } else {
        setNotification({ type: "info", message: data.notification });
        setRiskPredictions(data.risk_predictions || []);
      }

      Swal.fire({
        title: data.validated ? "🚨 Bencana Terdeteksi!" : "📋 Laporan Diterima",
        html: `
          <div style="text-align:left;font-size:14px">
            <div style="background:${data.validated ? '#450a0a' : '#0f2850'};border-radius:10px;padding:12px 16px;margin-bottom:12px;border-left:4px solid ${data.validated ? '#ef4444' : '#3b82f6'};font-size:13px;line-height:1.7;color:#e2e8f0">${data.notification}</div>
            <div style="display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-bottom:8px">
              <div style="background:#1e293b;padding:10px 14px;border-radius:8px">
                <div style="color:#64748b;font-size:11px;margin-bottom:2px">LOKASI</div>
                <div style="color:white;font-weight:600">📍 ${data.location}</div>
              </div>
              <div style="background:#1e293b;padding:10px 14px;border-radius:8px">
                <div style="color:#64748b;font-size:11px;margin-bottom:2px">JENIS BENCANA</div>
                <div style="color:white;font-weight:600">⚡ ${data.type}</div>
              </div>
              <div style="background:#1e293b;padding:10px 14px;border-radius:8px">
                <div style="color:#64748b;font-size:11px;margin-bottom:2px">CUACA WILAYAH</div>
                <div style="color:white;font-weight:600">🌤️ ${data.weather_now || '-'}</div>
              </div>
              <div style="background:#1e293b;padding:10px 14px;border-radius:8px">
                <div style="color:#64748b;font-size:11px;margin-bottom:2px">STATUS LAPORAN</div>
                <div style="color:${data.validated ? '#ef4444' : '#22c55e'};font-weight:600">${data.validated ? '🔴 Tervalidasi' : '🟢 Dipantau'}</div>
              </div>
            </div>
            ${data.validated ? `<div style="background:#052e16;border-radius:8px;padding:10px 14px;border-left:4px solid #22c55e;font-size:13px;color:#86efac">🗺️ Rute evakuasi otomatis telah disiapkan — cek peta di bawah</div>` : ''}
          </div>`,
        background: "#0f172a", color: "#fff",
        confirmButtonText: data.validated ? "Lihat Rute Evakuasi →" : "Mengerti",
        confirmButtonColor: data.validated ? "#ef4444" : "#3b82f6",
        timer: data.validated ? null : 8000,
        timerProgressBar: !data.validated
      });

      setText("");
    } catch (err) {
      Swal.fire({ title: "Error!", text: "Gagal mengirim laporan", icon: "error" });
    }
  };

  const sendChat = async (inputText) => {
    const userMsg = inputText || chatInput;
    if (!userMsg.trim()) return;
    setMessages(prev => [...prev, { role: "user", text: userMsg }]);
    setChatInput("");
    setChatLoading(true);
    try {
      const res = await axios.post("http://127.0.0.1:8000/chat", {
        message: userMsg,
        lat: position[0],
        lng: position[1],
        disaster_context: activeDisaster || null
      });
      setMessages(prev => [...prev, { role: "bot", text: res.data.reply }]);
    } catch (err) {
      setMessages(prev => [...prev, {
        role: "bot",
        text: "Maaf, saya tidak bisa terhubung saat ini.\nDalam darurat hubungi:\n• BPBD: 117\n• Basarnas: 115\n• Polisi: 110"
      }]);
    } finally {
      setChatLoading(false);
    }
  };

  const startListening = () => {
    if (window.location.protocol !== 'https:' && window.location.hostname !== 'localhost'){
      Swal.fire({
        title: "Fitur suara memerlukan HTTPS",
        text: "Untuk menggunakan fitur suara, aplikasi harus dijalankan di HTTPS.",
        icon: "info"
      });
      return;
    }
    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SpeechRecognition) {
      Swal.fire({
        title: "Browser tidak mendukung fitur suara",
        text: "Gunakan Chrome atau Edge untuk fitur suara.",
        icon: "warning"
      });
      return;
    }
    navigator.mediaDevices.getUserMedia({ audio: true })
      .then(() => {
        const recognition = new SpeechRecognition();
        recognition.lang = "id-ID";
        recognition.continuous = false;
        recognition.interimResults = false;
        recognition.onstart = () => setIsListening(true);
        recognition.onend = () => setIsListening(false);
        recognition.onresult = (event) => {
          const transcript = event.results[0][0].transcript;
          sendChat(transcript);
        };
        recognition.onerror = (event) => {
          setIsListening(false);
          if (event.error === 'not-allowed') {
            Swal.fire({
              title: "Izin mikrofon ditolak",
              text: "Klik ikon kunci di address bar browser → izinkan akses mikrofon → refresh halaman.",
              icon: "warning"
            });
          } else {
            Swal.fire({ title: "Gagal menangkap suara", text: event.error, icon: "error" });
          }
        };
        recognition.start();
      })
      .catch(() => {
        Swal.fire({
          title: "Izin mikrofon diperlukan",
          html: `
            <p>Untuk menggunakan fitur suara:</p>
            <ol style="text-align:left">
              <li>Klik ikon 🔒 di address bar browser</li>
              <li>Cari "Mikrofon"</li>
              <li>Pilih "Izinkan"</li>
              <li>Refresh halaman</li>
            </ol>
          `,
          icon: "info"
        });
      });
  };

  const positions = route.map((p) => [p.lat, p.lng]);
  const weatherColor = weather?.status === "aman" ? "#22c55e"
    : weather?.status === "bahaya" ? "#ef4444" : "#f97316";

  const weatherLabel = () => {
    if (!weather) return "";
    const map = { "aman": "Cerah", "waspada": "Mendung", "bahaya": "Berbahaya" };
    return map[weather.status] || weather.status;
  };

  const firstPrediction = riskPredictions.length > 0 ? riskPredictions[0] : null;

  return (
    <div style={{ padding: 20, background: "#0f172a", minHeight: "100vh", color: "white" }}>
      <style>{`
        .disaster-marker div { animation: pulse-red 1.5s infinite; }
        @keyframes pulse-red {
          0%   { box-shadow: 0 0 0 0 #ef444480; }
          70%  { box-shadow: 0 0 0 12px #ef444400; }
          100% { box-shadow: 0 0 0 0 #ef444400; }
        }
        .chat-messages::-webkit-scrollbar { width: 4px; }
        .chat-messages::-webkit-scrollbar-track { background: transparent; }
        .chat-messages::-webkit-scrollbar-thumb { background: #334155; border-radius: 4px; }
      `}</style>

      {/* Header */}
      <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", marginBottom: "16px" }}>
        <h1 style={{ margin: 0, fontSize: "22px" }}>🛡️ SiagaSense AI</h1>
        {activeDisaster && (
          <div style={{ padding: "6px 14px", background: "#450a0a", borderRadius: "20px", fontSize: "13px", color: "#fca5a5", border: "1px solid #ef4444" }}>
            🔴 {activeDisaster.toUpperCase()} AKTIF
          </div>
        )}
      </div>

      {}
      <div style={{ display: "flex", gap: "10px", flexWrap: "wrap", marginBottom: "12px" }}>
        {locationName && (
          <div style={{ padding: "7px 12px", background: "#1e293b", borderRadius: "8px", fontSize: "13px" }}>
            📍 <b>{locationName}</b>
          </div>
        )}
        {weather && (
          <div style={{ padding: "7px 12px", background: "#1e293b", borderRadius: "8px", fontSize: "13px" }}>
            🌤️ <b style={{ color: weatherColor }}>{weatherLabel()}</b>
            <span style={{ color: "#475569", fontSize: "11px", marginLeft: "5px" }}>(wilayah sekitar)</span>
            {weather.rain_1h > 0 && (
              <span style={{ marginLeft: 8, color: "#94a3b8" }}>🌧️ {weather.rain_1h}mm/jam</span>
            )}
          </div>
        )}
        {firstPrediction && (
          <div style={{
            padding: "7px 12px",
            background: firstPrediction.risk === "bahaya" ? "#450a0a" : "#431407",
            borderRadius: "8px", fontSize: "13px",
            display: "flex", alignItems: "center", gap: "6px"
          }}>
            {firstPrediction.risk === "bahaya" ? "🔴" : "🟠"}
            <span style={{ color: firstPrediction.risk === "bahaya" ? "#fca5a5" : "#fdba74" }}>
              {firstPrediction.description}
            </span>
            <span style={{ color: "#64748b", fontSize: "11px" }}>
              — {firstPrediction.formatted_time}
            </span>
          </div>
        )}
        {loading && (
          <div style={{ padding: "7px 12px", background: "#1e293b", borderRadius: "8px", color: "#94a3b8", fontSize: "13px" }}>
            ⏳ Memantau kondisi wilayah...
          </div>
        )}
      </div>

      {}
      {notification && (
        <div style={{
          padding: "12px 16px", borderRadius: "8px", marginBottom: "12px",
          borderLeft: `4px solid ${notification.type === "danger" ? "#ef4444" : notification.type === "warning" ? "#f97316" : "#3b82f6"}`,
          background: notification.type === "danger" ? "#450a0a" : notification.type === "warning" ? "#431407" : "#0f2850",
          display: "flex", justifyContent: "space-between", alignItems: "flex-start",
          fontSize: "14px", lineHeight: "1.6"
        }}>
          <span>
            {notification.type === "danger" && "⚠️ "}
            {notification.type === "warning" && "🕐 "}
            {notification.type === "info" && "ℹ️ "}
            {notification.message}
          </span>
          <button onClick={() => setNotification(null)}
            style={{ background: "none", border: "none", color: "#94a3b8", cursor: "pointer", marginLeft: "16px", fontSize: "16px" }}>✕</button>
        </div>
      )}

      {}
      {disasterInfo && (activeDisaster === "gempa" || activeDisaster === "sunami") && (
        <div style={{ padding: "12px 16px", background: "#450a0a", borderRadius: "8px", marginBottom: "12px", borderLeft: "4px solid #ef4444", fontSize: "13px" }}>
          🌍 <b>Data {activeDisaster === "sunami" ? "Sunami" : "Gempa"} BMKG</b> &nbsp;|&nbsp;
          M<b>{disasterInfo.magnitude}</b> &nbsp;|&nbsp;
          {disasterInfo.location} &nbsp;|&nbsp;
          ~<b>{disasterInfo.distance_km} km</b> dari kamu &nbsp;|&nbsp;
          {disasterInfo.date} {disasterInfo.time}
          {disasterInfo.felt && <span> &nbsp;|&nbsp; Dirasakan: {disasterInfo.felt}</span>}
        </div>
      )}

      {}
      <div style={{ display: "grid", gridTemplateColumns: "1fr 400px", gap: "16px", alignItems: "start" }}>

        {}
        <div>
          <h3 style={{ marginBottom: "10px", fontSize: "15px" }}>Kirim Laporan Kondisi</h3>
          <div style={{ display: "flex", gap: "8px", marginBottom: "12px" }}>
            <input
              value={text}
              onChange={(e) => setText(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && sendReport()}
              placeholder="contoh: ada banjir, gempa, longsor, sunami"
              style={{ flex: 1, padding: "10px 12px", borderRadius: "8px", border: "1px solid #334155", background: "#1e293b", color: "white", fontSize: "14px", outline: "none" }}
            />
            <button onClick={sendReport} style={{ padding: "10px 20px", borderRadius: "8px", border: "none", background: "#3b82f6", color: "white", cursor: "pointer", fontSize: "14px", fontWeight: "600" }}>
              Kirim
            </button>
          </div>

          {route.length > 0 && activeDisaster && (
            <div style={{ padding: "10px 14px", background: "#052e16", borderRadius: "8px", marginBottom: "10px", borderLeft: "4px solid #22c55e", fontSize: "13px" }}>
              🗺️ Rute evakuasi aktif — menjauhi zona <b>{activeDisaster}</b>
            </div>
          )}

          <MapContainer center={position} zoom={15} style={{ height: "460px", borderRadius: "12px" }}>
            <RecenterMap position={position} />
            <TileLayer attribution="&copy; OpenStreetMap" url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png" />
            <Marker position={position} icon={userIcon}>
              <Popup><b>📍 Lokasi kamu</b><br />{locationName}</Popup>
            </Marker>
            {positions.length > 0 && <Polyline positions={positions} color="lime" weight={3} dashArray="8 4" />}
            {route.map((point, index) => (
              <CircleMarker key={index} center={[point.lat, point.lng]} radius={7}
                pathOptions={{ color: point.status === "aman" ? "#22c55e" : point.status === "bahaya" ? "#ef4444" : "#f97316", fillOpacity: 0.8 }}
              />
            ))}
            {disasterInfo && activeDisaster && (
              <Marker position={[disasterInfo.lat, disasterInfo.lng]} icon={disasterIcon}>
                <Popup>
                  <b>⚠️ Pusat {activeDisaster.charAt(0).toUpperCase() + activeDisaster.slice(1)}</b><br />
                  📍 {disasterInfo.location}<br />
                  M<b>{disasterInfo.magnitude}</b> | ~{disasterInfo.distance_km} km<br />
                  {disasterInfo.date} {disasterInfo.time}
                </Popup>
              </Marker>
            )}
          </MapContainer>

          <div style={{ marginTop: "10px", display: "flex", gap: "14px", color: "#64748b", fontSize: "12px" }}>
            <span>🔵 Lokasi kamu</span>
            <span>🟢 Jalur aman</span>
            <span>🟠 Jalur waspada</span>
            <span>🔴 Jalur bahaya</span>
            {disasterInfo && <span>🔴 Pusat bencana</span>}
          </div>
        </div>

        {}
        <div style={{ background: "#0f172a", borderRadius: "16px", border: "1px solid #1e293b", display: "flex", flexDirection: "column", height: "560px" }}>

          {}
          <div style={{ padding: "14px 16px", background: activeDisaster ? "#450a0a" : "#1e293b", borderRadius: "16px 16px 0 0", borderBottom: "1px solid #334155", display: "flex", alignItems: "center", gap: "10px" }}>
            <span style={{ fontSize: "24px" }}>🤖</span>
            <div>
              <div style={{ fontWeight: "600", fontSize: "15px" }}>SiagaBot</div>
              <div style={{ fontSize: "11px", color: "#64748b" }}>
                {activeDisaster ? `⚠️ Mode darurat — ${activeDisaster}` : "Asisten panduan bencana AI"}
              </div>
            </div>
            <div style={{ marginLeft: "auto", width: "8px", height: "8px", background: "#22c55e", borderRadius: "50%" }} />
          </div>

          {}
          <div className="chat-messages" style={{ flex: 1, overflowY: "auto", padding: "12px", display: "flex", flexDirection: "column", gap: "8px" }}>
            {messages.map((msg, i) => (
              <div key={i} style={{ display: "flex", justifyContent: msg.role === "user" ? "flex-end" : "flex-start" }}>
                {msg.role === "bot" && (
                  <div style={{ width: "28px", height: "28px", background: "#1e293b", borderRadius: "50%", display: "flex", alignItems: "center", justifyContent: "center", marginRight: "6px", flexShrink: 0, fontSize: "14px" }}>🤖</div>
                )}
                <div style={{
                  maxWidth: "82%", padding: "10px 13px",
                  borderRadius: msg.role === "user" ? "16px 16px 4px 16px" : "16px 16px 16px 4px",
                  background: msg.role === "user" ? "#3b82f6" : "#1e293b",
                  color: "white", fontSize: "13px", lineHeight: "1.6", whiteSpace: "pre-wrap"
                }}>
                  {msg.text}
                </div>
              </div>
            ))}
            {chatLoading && (
              <div style={{ display: "flex", justifyContent: "flex-start", alignItems: "center", gap: "6px" }}>
                <div style={{ width: "28px", height: "28px", background: "#1e293b", borderRadius: "50%", display: "flex", alignItems: "center", justifyContent: "center", fontSize: "14px" }}>🤖</div>
                <div style={{ padding: "10px 14px", background: "#1e293b", borderRadius: "16px 16px 16px 4px", color: "#64748b", fontSize: "13px" }}>
                  ⏳ Sedang memproses...
                </div>
              </div>
            )}
            <div ref={messagesEndRef} />
          </div>

          {}
          <div style={{ padding: "8px 10px", borderTop: "1px solid #1e293b", display: "flex", gap: "5px", flexWrap: "wrap" }}>
            {[
              { label: "🌍 gempa", key: "gempa" },
              { label: "🌊 banjir", key: "banjir" },
              { label: "⛰️ longsor", key: "longsor" },
              { label: "🌊 sunami", key: "sunami" }
            ].map(d => (
              <button key={d.key} onClick={() => sendChat(`panduan ${d.key}`)}
                style={{ padding: "4px 10px", borderRadius: "20px", border: "1px solid #334155", background: "transparent", color: "#94a3b8", fontSize: "11px", cursor: "pointer" }}>
                {d.label}
              </button>
            ))}
          </div>

          {}
          <div style={{ padding: "10px 12px", borderTop: "1px solid #1e293b", display: "flex", gap: "6px", alignItems: "center" }}>
            <input
              value={chatInput}
              onChange={(e) => setChatInput(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && sendChat()}
              placeholder="Tanya panduan bencana..."
              style={{ flex: 1, padding: "9px 12px", borderRadius: "8px", border: "1px solid #334155", background: "#1e293b", color: "white", fontSize: "13px", outline: "none" }}
            />
            <button onClick={startListening} style={{
              width: "36px", height: "36px", borderRadius: "8px", border: "none",
              background: isListening ? "#ef4444" : "#334155",
              color: "white", cursor: "pointer", fontSize: "15px",
              animation: isListening ? "pulse-red 1s infinite" : "none"
            }}>🎤</button>
            <button onClick={() => sendChat()} style={{ width: "36px", height: "36px", borderRadius: "8px", border: "none", background: "#3b82f6", color: "white", cursor: "pointer", fontSize: "15px" }}>➤</button>
          </div>
        </div>
      </div>
    </div>
  );
}

export default App;