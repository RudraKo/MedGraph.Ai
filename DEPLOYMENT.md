# Deployment Guide - MedGraph.AI

Four services must run together.

| Service | Stack | Port | Purpose |
|---|---|---|---|
| Auth server | Node.js / TypeScript | 3000 | Google OAuth, JWT issuance |
| Python API | FastAPI | 8000 | ML inference, OCR, interactions |
| Alerts service | Node.js / Express | 8001 | Alert & notification microservice |
| Frontend | Vite / React | 5173 | UI |

---

## 1. Prerequisites

- Node.js >= 18, Python >= 3.10, npm / pip

---

## 2. Environment Setup

```bash
cp .env.example .env
```

Required variables in `.env`:

```env
GOOGLE_CLIENT_ID=your-client-id.apps.googleusercontent.com
GOOGLE_CLIENT_SECRET=your-client-secret
GOOGLE_REDIRECT_URI=http://localhost:3000/oauth2callback
PORT=3000

# Must be IDENTICAL across auth server, Python API, and alerts service
JWT_SECRET=replace-with-a-strong-random-secret

MONGO_URI=mongodb+srv://...
DATABASE_URL=sqlite:///./medgraph.db
ALERTS_PORT=8001

# Email — optional, alerts appear in-app without SMTP
SMTP_HOST=
SMTP_PORT=587
SMTP_USER=
SMTP_PASS=
```

---

## 3. Install Dependencies

```bash
npm install                               # root auth server
cd backend && pip install -r requirements.txt && cd ..
cd backend/alerts-service && npm install && cd ../..
cd frontend && npm install && cd ..
```

---

## 4. Start All Services

**Terminal 1 - Auth server (port 3000)**
```bash
npx tsx server.ts
```

**Terminal 2 - Python API (port 8000)**
```bash
cd backend
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

**Terminal 3 - Alerts service (port 8001)**
```bash
cd backend/alerts-service
npm start        # or: npm run dev
```

**Terminal 4 - Frontend (port 5173)**
```bash
cd frontend
npm run dev
```

Open: **http://localhost:5173**

---

## 5. ML Models

`.pkl` files are excluded from git (too large for GitHub). Retrain after cloning:

```bash
cd backend
python train_from_mongodb.py
python train_drug_recognition_mongodb.py
```

Requires `MONGO_URI` in `.env`.

---

## 6. Health Checks

```
GET http://localhost:8000/health
GET http://localhost:8000/health/ready
GET http://localhost:8001/health
```

---

## 7. Production Notes

- **JWT_SECRET**: the default fallback (`medgraph-dev-secret-change-in-production`) must never be used outside local dev.
- **Database**: swap SQLite for PostgreSQL `DATABASE_URL` in production.
- **ML Models**: store `.pkl` files in S3/GCS and load from URL on startup.
