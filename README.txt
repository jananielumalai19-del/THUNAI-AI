THUNAI AI - Updated Four-Module Prototype
==========================================

Modules
-------
1. THUNAI Protect: rule-based message/link/email checker and optional screenshot OCR.
2. THUNAI Assist: AI chatbot (requires an OpenAI API key).
3. THUNAI Read: PDF, DOCX and TXT extraction plus AI explanation (requires an OpenAI API key).
4. THUNAI Emergency: area-based search for hospitals, police stations and fire stations using OpenStreetMap data. India emergency number: 112.

IMPORTANT
---------
- This is an educational prototype, not a certified security or emergency system.
- In an immediate emergency in India, call 112. Do not wait for the app.
- Map listings can be incomplete or outdated. Confirm details before travelling.
- The emergency search uses the area you type; it does not continuously track your location.
- Do not upload sensitive/private documents or enter OTPs, passwords or bank details.
- AI answers may be inaccurate and should be checked.

Setup on Windows
----------------
1. Keep your original THUNAI_AI_Submission folder unchanged.
2. Copy grandparent.png into this folder if you want the original background image.
3. Open Command Prompt in this folder.
4. Install packages:
   python -m pip install -r requirements.txt
5. Start the app:
   python -m streamlit run app.py

OpenAI API setup (Assist and Read)
----------------------------------
The AI modules need an OpenAI API key and API usage may incur charges.
Never share the key in chat, screenshots, GitHub or public files.

Recommended local setup:
1. In this project folder, create a folder named .streamlit
2. Inside it, create a file named secrets.toml
3. Put this line in secrets.toml:
   OPENAI_API_KEY = "paste-your-own-key-here"
4. Save the file. Do not upload secrets.toml to GitHub or share it.
5. Restart Streamlit.

You can alternatively set an environment variable named OPENAI_API_KEY.
The default model is gpt-4.1-mini. To change it, set THUNAI_OPENAI_MODEL.

Screenshot OCR note
-------------------
Pillow and pytesseract are Python packages. Screenshot text extraction also requires
the Tesseract OCR application to be installed separately on Windows. If OCR is not
installed, use the manual paste-text option in THUNAI Protect.

Emergency search note
---------------------
This feature requires an internet connection and uses Nominatim and Overpass
(OpenStreetMap) public services. Their data and availability are not guaranteed.
