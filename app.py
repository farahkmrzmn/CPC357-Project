import streamlit as st
import paho.mqtt.client as mqtt
import json
import time
import ssl
import os
import requests
import pandas as pd

# --- 1. CONFIGURATION ---
MQTT_HOST = "b87bc43ddf5d40cd9f2433827e40623a.s1.eu.hivemq.cloud"
MQTT_PORT = 8883
MQTT_USER = "projectpi"
MQTT_PASS = "Projectpi123"
MQTT_DATA_TOPIC = "busstop/data"
MQTT_CTRL_TOPIC = "busstop/control"
DATA_FILE = "live_data.json"

TELEGRAM_TOKEN = "8426472983:AAHejHmQZxDAvaMCFPdFc-H2-alsMxmOZnQ"
TELEGRAM_CHAT_ID = "7728823004"

# --- 2. SESSION STATE FOR TRENDS ---
if "co_history" not in st.session_state:
    st.session_state.co_history = []

# --- 3. MQTT BACKGROUND THREAD (RELIABLE VERSION) ---
def on_connect(client, userdata, flags, rc, properties=None):
    if rc == 0:
        client.subscribe(MQTT_DATA_TOPIC)
        print("✅ Background Listener Connected")

def on_message(client, userdata, msg):
    try:
        payload = json.loads(msg.payload.decode())
        payload["time"] = time.strftime("%H:%M:%S")
        # Critical: Write to physical file so Streamlit main loop can read it
        with open(DATA_FILE, "w") as f:
            json.dump(payload, f)
    except:
        pass

@st.cache_resource
def start_listener():
    client = mqtt.Client(callback_api_version=mqtt.CallbackAPIVersion.VERSION2)
    client.tls_set(cert_reqs=ssl.CERT_REQUIRED, tls_version=ssl.PROTOCOL_TLSv1_2)
    client.username_pw_set(MQTT_USER, MQTT_PASS)
    client.on_connect = on_connect
    client.on_message = on_message
    client.connect_async(MQTT_HOST, MQTT_PORT, 60)
    client.loop_start()
    return client

# Global client for publishing
mqtt_client = start_listener()

# --- 4. TELEGRAM ALERT FUNCTION ---
def send_telegram_alert(message):
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage?chat_id={TELEGRAM_CHAT_ID}&text={message}"
    try:
        requests.get(url)
    except Exception as e:
        print(f"Telegram Error: {e}")

# --- 5. PAGE STYLING (PROFESSIONAL VISIBILITY) ---
st.set_page_config(page_title="USM Smart City Hub", layout="wide", page_icon="🚏")

st.markdown("""
    <style>
    .main { background-color: #0e1117; }
    [data-testid="stMetric"] {
        background-color: #ffffff !important;
        padding: 20px !important;
        border-radius: 12px !important;
        border: 2px solid #e0e0e0 !important;
        box-shadow: 0 4px 6px rgba(0,0,0,0.1) !important;
    }
    [data-testid="stMetricLabel"] { color: #31333f !important; font-weight: bold !important; }
    [data-testid="stMetricValue"] { color: #000000 !important; font-size: 32px !important; }
    </style>
    """, unsafe_allow_html=True)

# --- 6. DATA LOADING ---
if not os.path.exists(DATA_FILE):
    with open(DATA_FILE, "w") as f:
        json.dump({"smoke": 0, "motion": 0, "emergency": 0, "time": "N/A"}, f)

try:
    with open(DATA_FILE, "r") as f:
        data = json.load(f)
    # Update trend history list
    st.session_state.co_history.append(data.get("smoke", 0))
    if len(st.session_state.co_history) > 30: st.session_state.co_history.pop(0)
except:
    data = {"smoke": 0, "motion": 0, "emergency": 0, "time": "Error"}

# --- 7. DASHBOARD UI ---
st.title("🚏 Smart Bus Stop Safety Hub")
st.caption(f"USM CPC357 IoT Project | Sustainable City Initiative | Sync: {data['time']}")

# Top Metric Row
m1, m2, m3 = st.columns(3)

with m1:
    co_val = data.get("smoke", 0)
    st.metric("💨 Carbon Monoxide (CO)", f"{co_val} ppm", "SDG 11.6 Air Quality")
	#change the threshold for the smoke air quality
    if co_val > 1200:
        st.error("🚨 SMOKING DETECTED")
        mqtt_client.publish(MQTT_CTRL_TOPIC, "smoke_warning")
        if "smoke_alert_sent" not in st.session_state:
            send_telegram_alert(f"🚬 ALERT: High CO detected ({co_val} ppm). Visual deterrent active.")
            st.session_state.smoke_alert_sent = True
        
        # Second Stage Escalation
        if "smoke_start" not in st.session_state: st.session_state.smoke_start = time.time()
        if time.time() - st.session_state.smoke_start > 60 and "authority_alert" not in st.session_state:
            send_telegram_alert("🚨 URGENT: Persistent smoking violation at Bus Station 1.")
            st.session_state.authority_alert = True
    else:
        mqtt_client.publish(MQTT_CTRL_TOPIC, "normal")
        st.session_state.pop("smoke_alert_sent", None)
        st.session_state.pop("smoke_start", None)
        st.session_state.pop("authority_alert", None)

with m2:
    motion = data.get("motion", 0)
    st.metric("🏃 Night Safety", "ACTIVITY DETECTED" if motion == 1 else "STATION EMPTY", "SDG 11.7 Safe Spaces")

with m3:
    emergency = data.get("emergency", 0)
    st.metric("🆘 Emergency Link", "EMERGENCY ACTIVE" if emergency == 1 else "SYSTEM READY")
    if emergency == 1:
        st.error("🚨 SOS TRIGGERED")
        if "emergency_sent" not in st.session_state:
            send_telegram_alert("🚨 SOS: Emergency Button pressed! Immediate assistance required at Bus Stop 1.")
            st.session_state.emergency_sent = True
        st.button("HELP ON THE WAY", type="primary", use_container_width=True)
    else:
        st.session_state.pop("emergency_sent", None)
        st.success("Communication Link Stable")

# Analytics Row
st.divider()
c1, c2 = st.columns([2, 1])

with c1:
    st.subheader("📈 Real-time CO Concentration Trend")
    if len(st.session_state.co_history) > 1:
        chart_data = pd.DataFrame(st.session_state.co_history, columns=["CO Level"])
        st.line_chart(chart_data, color="#ff4b4b")
    else:
        st.info("Syncing historical data...")

with c2:
    st.subheader("🌍 Sustainable Impact")
    st.markdown("- **SDG 11.6:** Monitoring air quality to protect public health.")
    st.markdown("- **SDG 11.7:** Universal access to safe, inclusive public spaces.")
    if co_val > 2000:
        st.warning("Action: RED Deterrence LED active on-site hardware.")
    else:
        st.success("Environment within safe urban limits.")

# Fast Rerun logic
time.sleep(1)
st.rerun()
