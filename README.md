# 🛰️ Land Verification & Property Valuation

A research prototype that screens a plot of land using aerial imagery, map data and uploaded documents.

**[Live demo](https://land-verification.onrender.com/)**

> **Important:** This is not a legal or cadastral verification. Some results are estimates or placeholder text. Do not use them to buy or sell land. Confirm everything with official records and a licensed surveyor.

## What It Explores
- Aerial imagery of a plot, analysed with a YOLOv8 service
- Nearby places and infrastructure from map data
- Reading uploaded land documents (OCR)
- Indicative price estimates and an AI-written report

## Research
The [`reviewer_audit_bundle`](reviewer_audit_bundle) folder holds material for our study of land-use classification across Andhra Pradesh.

## Tech Stack
React · TypeScript · Vite · Express · Leaflet · Supabase · Gemini · FastAPI · OpenCV · YOLOv8

## Run Locally
Needs Node.js and Python. Copy `.env.example` to `.env` and add your keys.

```bash
git clone https://github.com/chmounikaxyz-ui/land-verification.git
cd land-verification
npm install
npm run dev        # http://localhost:3005

# Optional ML service, in a second terminal
cd python_ml
pip install -r requirements.txt python-dotenv
python main.py     # port 8000
```
