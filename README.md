# Smart Metro Mobility & Adaptive Passenger Flow Prediction (PWA v2.0)

A full-stack **Progressive Web App (PWA) + FastAPI + Scikit-learn + Hybrid Gemini AI** urban mobility platform featuring CSV-driven hourly passenger flow forecasting, route/fare calculation, indoor station navigation & facilities finder, multilingual AI travel assistant (EN/TE/HI + Voice), Lost & Found portal, Travel Expense Tracker, and public feedback system.

## Data & Model Transparency (Viva Defense Guide)
- **Why CSV-Driven AFC Simulation?** Public metro operators (such as L&T Hyderabad Metro Rail) do not expose live Automated Fare Collection (AFC) turnstile APIs for public student projects.
- **Included Baseline Dataset (`data/metro_ridership.csv`):** Ships with 1,600 realistic, reproducible hourly passenger records modeled on bimodal weekday rush curves (08:30–10:30 AM & 05:30–08:00 PM), weekend shifts, weather multipliers, and special-event surges across 8 major Hyderabad Metro hubs.
- **Real Hold-Out ML Metrics:** On startup, `PassengerFlowEngine` trains an 80/20 split `RandomForestRegressor` using cyclical time encodings (`sin/cos` hour) and displays live **Hold-Out R², MAE, and RMSE** directly on the dashboard.
- **Zero-Code Dataset Swap:** Upload any Kaggle or open-data metro ridership CSV (`station_id,hour,day_of_week,weather,is_event,passengers`) in the UI (**Live Retrain**) or replace `data/metro_ridership.csv`.

## Hybrid AI Travel Assistant (Gemini 2.5 Flash + Offline Fallback)
- **Live Gemini Mode:** Copy `.env.example` to `.env` and add a free [Google AI Studio](https://aistudio.google.com/apikey) key—or click **⚙️ AI Mode** in the top-right navbar at runtime. Gemini responses are automatically grounded with computed route fares, interchange rules, and station facilities in **English, తెలుగు, or हिन्दी**.
- **100% Offline Fallback:** Without an API key, the assistant seamlessly runs an intent-aware local engine handling greetings, AI status checks, exact two-station fare/interchange queries, station facilities, train timings, and crowd advice.

## Quick Start (Windows 11)
1. Extract the ZIP (or clone the repo) and double-click **`run_windows.bat`**.
2. Open **`http://127.0.0.1:8000`** in Chrome or Edge.

## Running Automated Red-Hat Edge-Case Tests
```powershell
python test_metro_edge_cases.py
```
