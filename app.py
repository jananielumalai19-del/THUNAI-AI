from __future__ import annotations

import base64
import io
import os
import re
import sqlite3
import json
from urllib.request import Request, urlopen
from pathlib import Path
from datetime import datetime
from urllib.parse import urlparse

import streamlit as st

APP_DIR = Path(__file__).parent
DB_PATH = APP_DIR / "thunai_progress.db"
IMAGE_CANDIDATES = [APP_DIR / "grandparent.png", APP_DIR / "grandparent" / "grandparent.png"]

st.set_page_config(
    page_title="THUNAI AI | Digital Independence",
    page_icon="🤝",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# ----------------------------- LANGUAGE CONTENT -----------------------------
TEXT = {
    "English": {
        "tagline": "Learn by Doing • Stay Safe • Get Support",
        "welcome": "Your Digital Companion for Independent Living",
        "intro": "A friendly place to understand digital information and get help.",
        "start": "Get Started",
        "choose": "Choose a THUNAI space",
        "protect": "THUNAI Protect",
        "assist": "THUNAI Assist",
        "read": "THUNAI Read",
        "emergency": "THUNAI Emergency",
        "protect_desc": "Check suspicious messages, links, emails and screenshots.",
        "assist_desc": "Ask questions and get AI-powered explanations in Tamil or English.",
        "read_desc": "Upload a document and understand its contents in simple language.",
        "emergency_desc": "Find nearby emergency services and official contact options.",
        "back": "← Back to Home",
        "language": "Language",
        "footer": "THUNAI AI is an information and learning aid. It does not replace professional advice or emergency services.",
    },
    "தமிழ்": {
        "tagline": "செய்து கற்றுக்கொள்ளுங்கள் • பாதுகாப்பாக இருங்கள் • உதவி பெறுங்கள்",
        "welcome": "சுயமாக டிஜிட்டல் உலகைப் பயன்படுத்த உதவும் உங்கள் துணை",
        "intro": "டிஜிட்டல் தகவல்களைப் புரிந்துகொள்ளவும் உதவி பெறவும் ஒரு எளிய இடம்.",
        "start": "தொடங்குங்கள்",
        "choose": "THUNAI பகுதியைத் தேர்ந்தெடுக்கவும்",
        "protect": "THUNAI Protect",
        "assist": "THUNAI Assist",
        "read": "THUNAI Read",
        "emergency": "THUNAI Emergency",
        "protect_desc": "சந்தேகமான செய்திகள், இணைப்புகள், மின்னஞ்சல்கள் மற்றும் படங்களைச் சரிபார்க்கவும்.",
        "assist_desc": "தமிழ் அல்லது ஆங்கிலத்தில் கேள்விகள் கேட்டு AI உதவி பெறுங்கள்.",
        "read_desc": "ஆவணத்தைப் பதிவேற்றி அதன் உள்ளடக்கத்தை எளிய மொழியில் புரிந்துகொள்ளுங்கள்.",
        "emergency_desc": "அருகிலுள்ள அவசர உதவி மையங்களையும் தொடர்பு விவரங்களையும் தேடுங்கள்.",
        "back": "← முகப்புக்குத் திரும்பு",
        "language": "மொழி",
        "footer": "THUNAI AI தகவல் மற்றும் கற்றல் உதவிக்கானது. இது நிபுணர் ஆலோசனைக்கோ அவசர சேவைகளுக்கோ மாற்றாகாது.",
    },
}

# ----------------------------- DATABASE -----------------------------
def init_db():
    with sqlite3.connect(DB_PATH) as con:
        con.execute("""CREATE TABLE IF NOT EXISTS profile (
            id INTEGER PRIMARY KEY CHECK (id=1),
            name TEXT DEFAULT '',
            language TEXT DEFAULT 'English'
        )""")
        con.execute("INSERT OR IGNORE INTO profile (id, name, language) VALUES (1, '', 'English')")

def get_profile():
    with sqlite3.connect(DB_PATH) as con:
        row = con.execute("SELECT name, language FROM profile WHERE id=1").fetchone()
    return row or ("", "English")

def save_language(language):
    with sqlite3.connect(DB_PATH) as con:
        con.execute("UPDATE profile SET language=? WHERE id=1", (language,))

init_db()
saved_name, saved_language = get_profile()

if "language" not in st.session_state:
    st.session_state.language = saved_language if saved_language in TEXT else "English"
if "page" not in st.session_state:
    st.session_state.page = "welcome"
if "chat_history" not in st.session_state:
    st.session_state.chat_history = []

def t(key):
    return TEXT[st.session_state.language].get(key, key)

def go(page):
    st.session_state.page = page
    st.rerun()

# ----------------------------- THUNAI PROTECT ENGINE -----------------------------
SCAM_PATTERNS = {
    "Urgent pressure / account threat": [
        r"urgent", r"immediately", r"within\s*\d+\s*hours?",
        r"account.*blocked", r"suspend(ed|ion)?"
    ],
    "OTP or verification-code request": [
        r"\botp\b", r"one.?time password", r"verification code", r"share.*code"
    ],
    "Bank / KYC / identity request": [
        r"\bkyc\b", r"bank account", r"update.*pan",
        r"update.*aadhaar", r"account.*verify"
    ],
    "Unexpected prize or reward": [
        r"won.*prize", r"lottery", r"lucky winner", r"claim.*reward", r"free gift"
    ],
    "Parcel or delivery problem": [
        r"parcel.*(hold|delay|failed)", r"delivery.*(failed|pending)", r"customs fee"
    ],
    "Unexpected payment request": [
        r"pay.*fee", r"processing fee", r"send.*money", r"payment.*pending"
    ],
    "Job offer or registration-fee claim": [
        r"work from home", r"job offer", r"earn.*daily", r"registration fee"
    ],
    "Threatening or fear-based language": [
        r"police case", r"legal action", r"arrest", r"your sim.*blocked"
    ],
}

def analyse_threat(text_value: str):
    raw = (text_value or "").strip()
    lower = raw.lower()
    if not raw:
        return {"risk": "No text", "reasons": [], "urls": [], "suspicious_urls": [],
                "next": "Enter sample text to analyse."}

    reasons = []
    for label, patterns in SCAM_PATTERNS.items():
        if any(re.search(pattern, lower) for pattern in patterns):
            reasons.append(label)

    urls = re.findall(r"(?:https?://|www\.)[^\s<>\]\[()]+", raw, flags=re.I)
    suspicious_urls = []
    for item in urls:
        candidate = item.rstrip(".,!?;:")
        parsed = urlparse(candidate if candidate.startswith(("http://", "https://")) else "http://" + candidate)
        host = (parsed.hostname or "").lower()
        flags = []
        if parsed.scheme == "http":
            flags.append("uses HTTP rather than HTTPS")
        if re.search(r"\d{5,}", host):
            flags.append("contains an unusual long number in the domain")
        if host.startswith("xn--"):
            flags.append("uses an encoded international domain")
        if host.count(".") >= 3:
            flags.append("has multiple subdomain levels")
        if any(word in host for word in ["verify", "claim", "gift", "prize", "kyc", "secure-login"]):
            flags.append("contains an account-related keyword")
        if flags:
            suspicious_urls.append((candidate, flags))
            reasons.extend([f"Link warning: {flag}" for flag in flags])

    if suspicious_urls:
        reasons.append("One or more links have unusual features.")

    if len(reasons) >= 2:
        risk = "High Risk"
        next_step = ("Do not tap the link, reply, pay, or share OTP/password/bank details. "
                     "Verify through the organisation's official app or a phone number you already trust.")
    elif reasons or urls:
        risk = "Suspicious"
        next_step = ("Pause. Do not use an unexpected link. Open the official app or type a known website "
                     "address yourself and verify independently.")
    else:
        risk = "Low Risk"
        next_step = ("No common warning pattern was detected. This does not prove the message is genuine. "
                     "Verify unexpected requests independently.")

    if not reasons:
        reasons = ["No listed warning pattern matched the text."]
    return {"risk": risk, "reasons": reasons, "urls": urls,
            "suspicious_urls": suspicious_urls, "next": next_step}

# ----------------------------- STYLE -----------------------------
def image_as_base64(path):
    return base64.b64encode(path.read_bytes()).decode("utf-8")

def inject_style():
    image_path = next((p for p in IMAGE_CANDIDATES if p.exists()), None)
    if image_path:
        encoded = image_as_base64(image_path)
        bg = f"linear-gradient(115deg, rgba(8,24,65,.94), rgba(30,44,100,.76), rgba(20,20,55,.62)), url('data:image/png;base64,{encoded}')"
    else:
        bg = "linear-gradient(135deg, #101e52, #554b91 55%, #e5b85c)"
    st.markdown(f"""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=Noto+Sans+Tamil:wght@400;500;600;700&display=swap');
    html, body, [class*="css"] {{ font-family: Inter, 'Noto Sans Tamil', sans-serif; }}
    .stApp {{ background-image:{bg}; background-size:cover; background-position:center;
              background-attachment:fixed; color:white; }}
    [data-testid="stHeader"] {{ background:rgba(0,0,0,0); }}
    [data-testid="stAppViewContainer"] {{ background:transparent; }}
    .block-container {{ padding-top:1.5rem; padding-bottom:2rem; max-width:1180px; }}
    h1,h2,h3,p,label,li {{ color:#fff !important; }}
    .hero {{ padding:2.2rem 2.4rem; border:1px solid rgba(255,255,255,.24);
             border-radius:28px; background:rgba(9,20,55,.52);
             box-shadow:0 18px 50px rgba(0,0,0,.18); backdrop-filter:blur(8px); }}
    .eyebrow {{ color:#ffdf83; font-weight:800; letter-spacing:2px; font-size:.78rem; }}
    .hero h1 {{ font-size:clamp(2.5rem,6vw,4.8rem); line-height:1.02; margin:.4rem 0; }}
    .hero p {{ font-size:1.08rem; color:#edf1ff !important; }}
    .glass {{ background:rgba(13,25,65,.72); border:1px solid rgba(255,255,255,.20);
              border-radius:22px; padding:1.15rem 1.25rem; min-height:145px;
              box-shadow:0 10px 28px rgba(0,0,0,.12); backdrop-filter:blur(8px); }}
    .glass h3 {{ margin:.1rem 0 .55rem; color:#ffe08a !important; }}
    .glass p {{ color:#f0f2ff !important; margin:0; }}
    .section {{ background:rgba(10,22,58,.76); border:1px solid rgba(255,255,255,.2);
                border-radius:22px; padding:1.35rem; backdrop-filter:blur(8px); }}
    .stButton>button {{ border-radius:14px; border:1px solid rgba(255,255,255,.28);
       background:linear-gradient(135deg,#ffdf83,#f5bd50); color:#17234b;
       font-weight:750; min-height:2.8rem; width:100%; }}
    .stButton>button:hover {{ border-color:#fff; color:#101b42; }}
    div[data-testid="stRadio"] label, div[data-testid="stTextInput"] label,
    div[data-testid="stTextArea"] label, div[data-testid="stFileUploader"] label,
    div[data-testid="stSelectbox"] label {{ color:#fff !important; }}
    footer {{ visibility:hidden; }}
    </style>
    """, unsafe_allow_html=True)

inject_style()

# ----------------------------- HEADER -----------------------------
left, right = st.columns([5, 1])
with left:
    st.markdown('<div class="eyebrow">THUNAI AI • DIGITAL INDEPENDENCE</div>', unsafe_allow_html=True)
with right:
    selected_language = st.selectbox(
        t("language"), list(TEXT.keys()),
        index=list(TEXT.keys()).index(st.session_state.language),
        label_visibility="collapsed", key="top_language"
    )
    if selected_language != st.session_state.language:
        st.session_state.language = selected_language
        save_language(selected_language)
        st.rerun()

# ----------------------------- WELCOME -----------------------------
if st.session_state.page == "welcome":
    st.markdown(f"""
    <div class="hero">
      <div class="eyebrow">LEARN • STAY SAFE • GET SUPPORT</div>
      <h1>THUNAI AI</h1>
      <h2>{t('welcome')}</h2>
      <p>{t('intro')}</p>
      <p><b>{t('tagline')}</b></p>
    </div>
    """, unsafe_allow_html=True)
    st.write("")
    c1, c2, c3 = st.columns([1, 2, 1])
    with c2:
        if st.button(t("start"), use_container_width=True):
            go("home")

# ----------------------------- HOME: EXACTLY FOUR MODULES -----------------------------
elif st.session_state.page == "home":
    st.markdown(f'<div class="hero"><div class="eyebrow">WELCOME</div><h1>THUNAI AI</h1><p>{t("choose")}</p></div>', unsafe_allow_html=True)
    st.write("")
    modules = [
        ("protect", "🛡️", "protect_desc", "protect"),
        ("assist", "🤖", "assist_desc", "assist"),
        ("read", "📄", "read_desc", "read"),
        ("emergency", "🚨", "emergency_desc", "emergency"),
    ]
    for start in range(0, 4, 2):
        cols = st.columns(2, gap="large")
        for col, item in zip(cols, modules[start:start + 2]):
            key, emoji, desc, page = item
            with col:
                st.markdown(f'<div class="glass"><h3>{emoji} {t(key)}</h3><p>{t(desc)}</p></div>', unsafe_allow_html=True)
                if st.button(t("start") + " →", key=f"open_{page}", use_container_width=True):
                    go(page)

# ----------------------------- THUNAI PROTECT -----------------------------
elif st.session_state.page == "protect":
    st.markdown('<div class="hero"><div class="eyebrow">DIGITAL SAFETY CHECK</div><h1>🛡️ THUNAI Protect</h1><p>Check suspicious messages, links, emails and screenshots before taking action.</p></div>', unsafe_allow_html=True)
    st.warning("Prototype notice: this is a rule-based checker, not a certified security scanner. It can miss scams or flag genuine messages. Never enter real OTPs, passwords, bank details or personal information.")
    mode = st.radio("Choose what you want to check", ["Message / WhatsApp", "Email", "Link", "Screenshot"], horizontal=True)
    extracted = ""
    if mode == "Screenshot":
        upload = st.file_uploader("Upload a screenshot (PNG/JPG)", type=["png", "jpg", "jpeg"], key="protect_screenshot")
        if upload is not None:
            st.image(upload, caption="Uploaded screenshot", use_container_width=True)
            try:
                from PIL import Image
                import pytesseract
                extracted = pytesseract.image_to_string(Image.open(io.BytesIO(upload.getvalue())))
                if extracted.strip():
                    st.text_area("Text extracted from screenshot", value=extracted, height=130, disabled=True)
                else:
                    st.info("No readable text found. Paste the text below instead.")
            except Exception:
                st.info("Screenshot text reading needs Pillow, pytesseract and Tesseract OCR. You can paste the screenshot text below.")
    if mode == "Link":
        text_to_check = st.text_input("Paste the URL to inspect", placeholder="https://example.com")
    else:
        text_to_check = st.text_area("Paste sample message or email text", value=extracted, height=160,
                                     placeholder="Do not include real personal or financial information.")
    if st.button("Analyse now", key="run_protect"):
        st.session_state.protect_result = analyse_threat(text_to_check)
    result = st.session_state.get("protect_result")
    if result:
        st.markdown('<div class="section">', unsafe_allow_html=True)
        st.subheader("THUNAI Protect — Analysis result")
        if result["risk"] == "High Risk":
            st.error("🔴 HIGH RISK — Strong warning signs detected")
        elif result["risk"] == "Suspicious":
            st.warning("🟠 SUSPICIOUS — Please verify before acting")
        elif result["risk"] == "Low Risk":
            st.success("🟢 LOW RISK — No common warning pattern detected")
        else:
            st.info(result["risk"])
        st.markdown("**Why this result?**")
        for reason in result.get("reasons", []):
            st.markdown(f"- {reason}")
        if result.get("urls"):
            st.markdown("**Links found in the text:**")
            for url in result["urls"]:
                st.code(url)
        st.markdown("**Safe next step**")
        st.write(result["next"])
        st.markdown('</div>', unsafe_allow_html=True)
    st.caption("A Low Risk result is not a guarantee that a message or website is safe.")
    if st.button(t("back"), key="protect_back"):
        st.session_state.pop("protect_result", None)
        go("home")

# ----------------------------- SHARED AI HELPERS -----------------------------
def get_openai_client():
    """Read the API key from Streamlit secrets or an environment variable."""
    try:
        api_key = st.secrets.get("OPENAI_API_KEY", "")
    except Exception:
        api_key = ""
    api_key = api_key or os.getenv("OPENAI_API_KEY", "")
    if not api_key:
        return None
    try:
        from openai import OpenAI
        return OpenAI(api_key=api_key)
    except ImportError:
        st.error("OpenAI package is missing. Run: python -m pip install openai")
        return None

def offline_demo_answer(prompt, system_message):
    """Clearly labelled local demo response; this is not a generative AI model."""
    if "THUNAI Read" in system_message:
        document_part = prompt.split("DOCUMENT TEXT:", 1)[-1]
        if "\n\nUSER REQUEST:" in document_part:
            document_part = document_part.split("\n\nUSER REQUEST:", 1)[0]
        paragraphs = [p.strip() for p in document_part.splitlines() if p.strip()]
        preview = " ".join(paragraphs)
        if not preview:
            return "Offline demo: No readable document text was available to summarise."
        sentences = re.split(r"(?<=[.!?])\\s+", preview)
        selected = " ".join(sentences[:5]).strip()
        if len(selected) > 1800:
            selected = selected[:1800].rsplit(" ", 1)[0] + "…"
        return (
            "**Offline document overview (demo mode)**\\n\\n"
            "This is a basic text-based overview generated locally. It is not an AI explanation. "
            "Please compare it with the original document.\\n\\n"
            "**Text found in the document:**\\n" + selected +
            "\\n\\n**Note:** For detailed explanations, questions about specific sections, "
            "or reliable interpretation, connect a real AI service."
        )

    question = prompt.lower()
    if any(term in question for term in ["otp", "password", "scam", "fraud", "phishing"]):
        guidance = (
            "Never share an OTP, password, PIN or banking details. Avoid unexpected links, "
            "and verify requests using the organisation's official app or a trusted phone number."
        )
    elif any(term in question for term in ["emergency", "danger", "police", "ambulance", "fire"]):
        guidance = (
            "If someone is in immediate danger in India, call 112. Do not wait for an online response."
        )
    elif any(term in question for term in ["ai", "artificial intelligence"]):
        guidance = (
            "Artificial intelligence (AI) refers to computer systems designed to perform tasks "
            "such as recognising patterns, processing language and making predictions."
        )
    else:
        guidance = (
            "This prototype is running without an AI connection, so it cannot generate an "
            "open-ended answer yet. You can still try the THUNAI Protect and THUNAI Read "
            "demo features. A real AI service is needed for conversational answers."
        )
    return (
        "**Offline demo response**\\n\\n" + guidance +
        "\\n\\n*Demo mode: this response is rule-based, not generated by an AI model.*"
    )


def ask_ai(prompt, system_message):
    client = get_openai_client()
    if client is None:
        return offline_demo_answer(prompt, system_message)
    model = os.getenv("THUNAI_OPENAI_MODEL", "gpt-4.1-mini")
    response = client.responses.create(
        model=model,
        instructions=system_message,
        input=prompt,
    )
    return response.output_text


def ask_ollama(prompt, system_message):
    model = "llama3.2:3b"

    payload = {
        "model": model,
        "stream": False,
        "options": {
            "num_predict": 300
        },
        "messages": [
            {"role": "system", "content": system_message},
            {"role": "user", "content": prompt}
        ]
    }

    request = Request(
        "http://127.0.0.1:11434/api/chat",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST"
    )

    with urlopen(request, timeout=180) as response:
        result = json.loads(response.read().decode("utf-8"))

    return result.get("message", {}).get("content", "").strip()

# ----------------------------- THUNAI ASSIST -----------------------------
if st.session_state.page == "assist":
    st.markdown('<div class="hero"><div class="eyebrow">AI CONVERSATION</div><h1>🤖 THUNAI Assist</h1><p>Ask general questions in Tamil or English and receive helpful explanations.</p></div>', unsafe_allow_html=True)
    st.info("AI answers can be incorrect. Do not share passwords, OTPs, financial details, private documents or other sensitive information.")
    for message in st.session_state.chat_history:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])
    question = st.chat_input("Type your question in Tamil or English...")
    if question:
        st.session_state.chat_history.append({"role": "user", "content": question})
        with st.chat_message("user"):
            st.markdown(question)
        with st.chat_message("assistant"):
            with st.spinner("THUNAI is preparing an answer..."):
                try:
                    conversation = "\n".join(
                        f'{m["role"]}: {m["content"]}'
                        for m in st.session_state.chat_history[-10:]
                    )
                    answer = ask_ollama(
                        conversation,
                        "You are THUNAI Assist, a helpful and careful assistant. Reply in the language used by the user (Tamil or English). Use simple language and clear steps. Do not claim certainty when unsure. For emergencies, tell the user to contact local emergency services."
                    )
                    if answer:
                        st.markdown(answer)
                        st.session_state.chat_history.append({"role": "assistant", "content": answer})
                    else:
                        st.info("Offline demo mode is active. Responses are limited and rule-based; connect an AI service for open-ended answers.")
                except Exception as exc:
                    st.error(f"AI request failed: {exc}")
    if st.button("Clear chat"):
        st.session_state.chat_history = []
        st.rerun()
    if st.button(t("back"), key="assist_back"):
        go("home")

# ----------------------------- THUNAI READ -----------------------------
elif st.session_state.page == "read":
    st.markdown('<div class="hero"><div class="eyebrow">DOCUMENT UNDERSTANDING</div><h1>📄 THUNAI Read</h1><p>Upload a document and ask THUNAI to explain it in simple language.</p></div>', unsafe_allow_html=True)
    st.info("Upload only documents you are allowed to share. Avoid identity documents, bank statements, passwords or private medical records.")
    file = st.file_uploader("Choose a document", type=["pdf", "docx", "txt"], key="read_upload")
    document_text = ""
    if file is not None:
        try:
            raw = file.getvalue()
            if file.name.lower().endswith(".txt"):
                document_text = raw.decode("utf-8", errors="replace")
            elif file.name.lower().endswith(".pdf"):
                from pypdf import PdfReader
                reader = PdfReader(io.BytesIO(raw))
                document_text = "\n".join(page.extract_text() or "" for page in reader.pages)
            elif file.name.lower().endswith(".docx"):
                from docx import Document
                doc = Document(io.BytesIO(raw))
                document_text = "\n".join(p.text for p in doc.paragraphs)
            if document_text.strip():
                st.success(f"Loaded: {file.name}")
                st.text_area("Extracted document text (preview)", document_text[:6000], height=180, disabled=True)
            else:
                st.warning("No readable text was found. A scanned PDF may need OCR before it can be explained.")
        except Exception as exc:
            st.error(f"Could not read this document: {exc}")
    read_question = st.text_area("What would you like explained?", placeholder="Example: Explain this document in simple Tamil.", height=90)
    if st.button("Explain document", key="explain_document"):
        if not document_text.strip():
            st.warning("Please upload a readable document first.")
        elif not read_question.strip():
            st.warning("Please type what you want to understand.")
        else:
            # Limit text sent to the AI service to keep requests manageable.
            with st.spinner("Reading and explaining..."):
                try:
                    explanation = ask_ai(
                        "DOCUMENT TEXT:\n" + document_text[:18000] + "\n\nUSER REQUEST:\n" + read_question,
                        "You are THUNAI Read. Explain the supplied document accurately in simple Tamil or English, matching the user's request. Use headings and short bullet points. Distinguish what the document says from your own explanation. If text is missing or unclear, say so. Do not invent details."
                    )
                    if explanation:
                        st.markdown('<div class="section">', unsafe_allow_html=True)
                        st.subheader("THUNAI Read — Explanation")
                        st.markdown(explanation)
                        st.markdown('</div>', unsafe_allow_html=True)
                    else:
                        st.info("Offline demo mode is active. This is a basic text overview, not a full AI explanation.")
                except Exception as exc:
                    st.error(f"Could not explain the document: {exc}")
    if st.button(t("back"), key="read_back"):
        go("home")

# ----------------------------- THUNAI EMERGENCY -----------------------------
elif st.session_state.page == "emergency":
    st.markdown('<div class="hero"><div class="eyebrow">LOCAL HELP AND EMERGENCY INFORMATION</div><h1>🚨 THUNAI Emergency</h1><p>Search for nearby hospitals, police stations and fire stations.</p></div>', unsafe_allow_html=True)
    st.error("If someone is in immediate danger in India, call 112 now. Do not wait for this app or an online search.")
    st.markdown("**India emergency number: 112**")
    st.markdown("[Open the official ERSS 112 website](https://112.gov.in/)")
    place = st.text_input("Enter your area, town or PIN code", placeholder="Example: Ambattur, Chennai")
    service = st.selectbox("Choose a service", ["Hospitals", "Police stations", "Fire stations"])
    if st.button("Find services", key="find_emergency"):
        if not place.strip():
            st.warning("Enter an area or town to search.")
        else:
            try:
                import requests
                query_term = {
                    "Hospitals": "hospital",
                    "Police stations": "police station",
                    "Fire stations": "fire station",
                }[service]
                with st.spinner("Searching OpenStreetMap for nearby listings..."):
                    geo_response = requests.get(
                        "https://nominatim.openstreetmap.org/search",
                        params={"q": place, "format": "jsonv2", "limit": 1},
                        headers={"User-Agent": "THUNAI-AI-Educational-Prototype/1.0"},
                        timeout=20,
                    )
                    geo_response.raise_for_status()
                    geo_data = geo_response.json()
                    if not geo_data:
                        st.warning("Area not found. Try a nearby town or PIN code.")
                    else:
                        lat = float(geo_data[0]["lat"])
                        lon = float(geo_data[0]["lon"])
                        st.write(f"Search area: {geo_data[0].get('display_name', place)}")
                        overpass_query = f"""
                        [out:json][timeout:25];
                        (
                          node["amenity"~"^(hospital|police|fire_station)$"](around:7000,{lat},{lon});
                          way["amenity"~"^(hospital|police|fire_station)$"](around:7000,{lat},{lon});
                          relation["amenity"~"^(hospital|police|fire_station)$"](around:7000,{lat},{lon});
                        );
                        out center tags;
                        """
                        overpass_response = requests.post(
                            "https://overpass-api.de/api/interpreter",
                            data=overpass_query,
                            headers={"User-Agent": "THUNAI-AI-Educational-Prototype/1.0"},
                            timeout=35,
                        )
                        overpass_response.raise_for_status()
                        elements = overpass_response.json().get("elements", [])
                        expected = {
                            "Hospitals": "hospital",
                            "Police stations": "police",
                            "Fire stations": "fire_station",
                        }[service]
                        matches = []
                        for item in elements:
                            tags = item.get("tags", {})
                            if tags.get("amenity") != expected:
                                continue
                            center = item.get("center", {})
                            item_lat = item.get("lat", center.get("lat"))
                            item_lon = item.get("lon", center.get("lon"))
                            if item_lat is None or item_lon is None:
                                continue
                            matches.append({
                                "name": tags.get("name", f"Unnamed {service[:-1].lower()}"),
                                "lat": float(item_lat),
                                "lon": float(item_lon),
                                "address": ", ".join(filter(None, [
                                    tags.get("addr:street"), tags.get("addr:city"),
                                    tags.get("addr:postcode")
                                ])),
                                "phone": tags.get("phone") or tags.get("contact:phone", ""),
                            })
                        if matches:
                            st.success(f"Found {len(matches)} listing(s). Verify details before travelling.")
                            st.map([{"latitude": x["lat"], "longitude": x["lon"]} for x in matches])
                            for item in matches[:20]:
                                st.markdown(f"**{item['name']}**")
                                if item["address"]:
                                    st.write(item["address"])
                                if item["phone"]:
                                    st.write(f"Phone: {item['phone']}")
                                maps_url = f"https://www.google.com/maps/search/?api=1&query={item['lat']},{item['lon']}"
                                st.markdown(f"[View on map]({maps_url})")
                                st.divider()
                        else:
                            st.warning("No matching listings were returned for this area. Try a wider nearby area or use the official emergency number.")
            except Exception as exc:
                st.error(f"Could not complete the online search: {exc}")
                st.caption("Online map data may be unavailable or incomplete. For urgent help in India, call 112.")
    st.caption("Listings come from OpenStreetMap contributors and may be incomplete, outdated or incorrectly labelled. Confirm by phone before travelling. This feature does not track your location in the background.")
    if st.button(t("back"), key="emergency_back"):
        go("home")

# ----------------------------- FOOTER -----------------------------
st.write("")
st.markdown(f'<p style="text-align:center;color:#e4e9ff !important;font-size:.9rem;">{t("footer")}</p>', unsafe_allow_html=True)
