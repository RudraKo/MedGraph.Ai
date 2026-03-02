# 🎯 Quick Start Guide - Merged MedGraph-AI

Welcome to the merged and enhanced MedGraph-AI project!

## 📋 What Just Happened?

Your two MedGraph-AI folders have been successfully merged:

- ✅ **MedGraph-AI** (main) + **MedGraph-AI-punar** → **MedGraph-AI** (merged)
- ✅ All features preserved from both versions
- ✅ No conflicts - everything merged cleanly
- ✅ Alternative implementations saved for flexibility

**Read the full details:** [MERGE_SUMMARY.md](./MERGE_SUMMARY.md)

---

## 🚀 Getting Started

### Option 1: Production Architecture (Recommended for Real Deployment)

This uses the layered, domain-driven architecture in `backend/app/`.

```bash
# 1. Setup Backend
cd backend
pip install -r requirements.txt
uvicorn main:app --reload --port 8000

# 2. Setup Frontend (in new terminal)
cd frontend
npm install
npm run dev

# 3. Setup Auth Server (in new terminal)
cd auth
npm install
npx ts-node-dev --respawn server.ts
```

### Option 2: Rapid Prototyping (Great for Hackathons/Demos)

This uses the simpler router pattern in `backend/alternative_routers/`.

See `backend/alternative_routers/README.md` for setup instructions.

---

## 📚 Key Documents to Read

1. **[MERGE_SUMMARY.md](./MERGE_SUMMARY.md)** - What was merged and why
2. **[README.md](./README.md)** - Full project documentation (1700+ lines)
3. **[docs/MEDIGRAPH_V2_ARCHITECTURE.md](./docs/MEDIGRAPH_V2_ARCHITECTURE.md)** - V2 roadmap and execution plan (NEW!)
4. **[docs/ARCHITECTURE.md](./docs/ARCHITECTURE.md)** - System architecture
5. **[ENGINEERING_ROADMAP.md](./ENGINEERING_ROADMAP.md)** - Development roadmap

---

## 🏗️ Architecture Choices

### When to Use Main Architecture (`backend/app/`)

✅ Production deployments  
✅ Scalable systems  
✅ Complex business logic  
✅ Team projects with multiple developers  
✅ Long-term maintenance

**Features:**

- Domain-Driven Design
- Dependency injection
- Service layers
- Infrastructure abstraction
- Background job processing (Celery)
- Redis caching
- PostgreSQL + MongoDB

### When to Use Alternative Architecture (`backend/alternative_*`)

✅ Hackathons  
✅ Quick prototypes  
✅ Learning projects  
✅ Demos  
✅ Simple APIs

**Features:**

- Flat router structure
- Direct MongoDB access
- Simple JWT auth
- Minimal dependencies
- Fast setup

---

## 🔧 Configuration

Create a `.env` file in the root and backend directories:

```env
# MongoDB
MONGO_URI=mongodb+srv://your-connection-string

# JWT
JWT_SECRET=your-super-secret-key-change-in-production

# OCR
TESSERACT_CMD=/usr/bin/tesseract
OCR_LANGUAGE=eng
OCR_REQUIRED_FOR_READINESS=false

# Redis (if using)
REDIS_URL=redis://localhost:6379

# PostgreSQL (if using)
DATABASE_URL=postgresql://user:password@localhost/medgraph
```

---

## 🧪 Testing

```bash
cd backend
pytest tests/
```

---

## 📦 What's New After Merge?

### 🆕 Added Files

- `docs/MEDIGRAPH_V2_ARCHITECTURE.md` - Comprehensive V2 roadmap
- `backend/alternative_utils/` - Simple auth and DB utilities
- `backend/alternative_routers/` - Flat router architecture
- `MERGE_SUMMARY.md` - Detailed merge documentation
- `QUICKSTART.md` - This file!

### ⚡ Enhanced Files

- `.gitignore` - Better coverage
- `backend/requirements.txt` - All dependencies from both versions

### 📖 Documentation Structure

```
docs/
├── MEDIGRAPH_V2_ARCHITECTURE.md  (NEW!)
├── ARCHITECTURE.md
├── api_spec.md
├── auth_flow.md
├── deployment.md
├── ml_logic.md
└── security_policy.md
```

---

## 🎓 Learning Paths

### For Beginners

1. Start with `backend/alternative_routers/` examples
2. Read `backend/alternative_utils/README.md`
3. Build a simple endpoint using the flat structure
4. Graduate to the layered architecture

### For Advanced Developers

1. Review the main `backend/app/` structure
2. Study the service layer patterns
3. Implement new features following DDD principles
4. Read `docs/MEDIGRAPH_V2_ARCHITECTURE.md` for V2 features

---

## 🔍 Project Structure Overview

```
MedGraph-AI/
├── backend/
│   ├── app/                     # Main production architecture
│   │   ├── api/v1/             # Versioned API endpoints
│   │   ├── core/               # Security, config
│   │   ├── domain/             # Domain models
│   │   ├── infrastructure/     # DB, cache, external
│   │   ├── services/           # Business logic
│   │   └── workers/            # Background jobs
│   ├── alternative_utils/      # Simple utilities (NEW!)
│   ├── alternative_routers/    # Flat router pattern (NEW!)
│   └── requirements.txt        # All dependencies
│
├── frontend/
│   └── src/
│       ├── components/         # React components
│       ├── pages/              # Page components
│       ├── api/                # API client
│       ├── hooks/              # Custom hooks
│       ├── context/            # React context
│       └── store/              # State management
│
├── auth/                       # Standalone auth service
│
├── docs/
│   └── MEDIGRAPH_V2_ARCHITECTURE.md  # V2 Roadmap (NEW!)
│
├── MERGE_SUMMARY.md           # Detailed merge info (NEW!)
└── QUICKSTART.md              # This guide (NEW!)
```

---

## 🚨 Important Files

| File                                    | Purpose                             |
| --------------------------------------- | ----------------------------------- |
| `MERGE_SUMMARY.md`                      | Complete details of what was merged |
| `QUICKSTART.md`                         | This quick start guide              |
| `README.md`                             | Full project documentation          |
| `docs/MEDIGRAPH_V2_ARCHITECTURE.md`     | V2 roadmap with 30-step plan        |
| `backend/alternative_utils/README.md`   | When to use simple utilities        |
| `backend/alternative_routers/README.md` | When to use flat architecture       |

---

## 💡 Pro Tips

1. **Starting fresh?** Use the alternative implementations for rapid development
2. **Building for production?** Use the main `app/` architecture
3. **Confused about which to use?** Read the README files in both alternative folders
4. **Want to understand the vision?** Read `docs/MEDIGRAPH_V2_ARCHITECTURE.md`
5. **Need API docs?** Check `docs/api_spec.md`

---

## 🤝 Contributing

See [CONTRIBUTING.md](./CONTRIBUTING.md) for guidelines.

---

## 📞 Need Help?

- Review the comprehensive [README.md](./README.md)
- Check [MERGE_SUMMARY.md](./MERGE_SUMMARY.md) for merge details
- Read the architecture docs in `docs/`
- Look at example implementations in `backend/alternative_routers/`

---

## ✅ Verification Checklist

After setup, verify everything works:

- [ ] Backend starts: `uvicorn main:app --reload`
- [ ] Frontend starts: `npm run dev`
- [ ] Auth server starts: `npx ts-node-dev --respawn server.ts`
- [ ] Can access: http://localhost:8000/health
- [ ] Can access: http://localhost:5173
- [ ] MongoDB connection works
- [ ] OCR service initializes (check `/health/ocr`)

---

**Merged on:** March 2, 2026  
**Status:** ✅ Ready to use  
**Both architectures:** ✅ Available and documented
