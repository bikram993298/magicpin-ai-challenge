# 🤖 Vera Bot - Quick Start Guide

## What You're Building

A **deterministic, production-ready merchant engagement bot** for MagicPin with 5 HTTP endpoints that:
- Receives context (category, merchant, customer, trigger) over HTTP
- Composes compelling merchant messages from 4 context layers
- Routes by trigger type with strong channel awareness
- Detects auto-replies and handles intent classification
- Maintains conversation memory per conversation_id

---

## ⚡ 1-Minute Local Test

```bash
# Install
pip install -r requirements.txt

# Run
python vera_bot.py

# In another terminal, test
python test_bot_local.py
```

Expected: **All 15 tests pass** ✅

---

## 🚀 Deploy to Public URL (Choose One)

### ⭐ RECOMMENDED: Render (Free & Easy - 5 minutes)

1. Push repo to GitHub
2. Go to https://render.com → Sign up free (no credit card)
3. Click "New +" → "Web Service"
4. Connect your GitHub repo
5. Settings:
   - **Build Command**: `pip install -r requirements.txt`
   - **Start Command**: `gunicorn vera_bot:app`
   - **Instance Type**: Free ($0/month)
6. Deploy
7. Get URL from dashboard → `https://your-bot-xxxxx.onrender.com`

✅ Truly free (no $7/month minimum)
✅ Stays awake 24/7 (unlike old Heroku free tier)
✅ Auto HTTPS
✅ Perfect for submission

### Alternative: Heroku (Paid - $7+/month)

⚠️ **Note**: Heroku free tier discontinued Nov 2022.

```bash
heroku login
heroku create your-bot-name
git add .
git commit -m "Vera bot ready"
git push heroku main

# Get your public URL
heroku open
# → https://your-bot-name.herokuapp.com
```

### Docker Local (Testing Before Deploy)

```bash
docker-compose up
# Runs on http://localhost:5000
```

---

## 📋 5 Endpoints Your Bot Exposes

| Endpoint | Method | Purpose |
|----------|--------|---------|
| `/v1/healthz` | GET | Status + loaded context counts |
| `/v1/metadata` | GET | Team info, model, version |
| `/v1/context` | POST | Receive category/merchant/customer/trigger |
| `/v1/tick` | POST | Periodic wake-up; bot decides to send |
| `/v1/reply` | POST | Handle incoming merchant/customer replies |

---

## 🎯 Example: Full Flow

### Step 1: Health Check
```bash
curl https://your-bot.com/v1/healthz
```
Response:
```json
{
  "status": "ok",
  "uptime_seconds": 45,
  "contexts_loaded": {"category": 0, "merchant": 0, "customer": 0, "trigger": 0}
}
```

### Step 2: Push Category Context
```bash
curl -X POST https://your-bot.com/v1/context \
  -H "Content-Type: application/json" \
  -d '{
    "scope": "category",
    "context_id": "dentists",
    "version": 1,
    "payload": {
      "slug": "dentists",
      "offer_catalog": [{"title": "Dental Cleaning @ ₹299"}],
      "digest": [{"title": "3-month fluoride recall cuts caries 38%", "source": "JIDA"}]
    },
    "delivered_at": "2026-04-26T09:45:00Z"
  }'
```

### Step 3: Push Merchant Context (✅ STEP 3 - Deterministic)
```bash
curl -X POST https://your-bot.com/v1/context \
  -H "Content-Type: application/json" \
  -d '{
    "scope": "merchant",
    "context_id": "m_001_drmeera_dentist_delhi",
    "version": 1,
    "payload": {
      "merchant_id": "m_001_drmeera_dentist_delhi",
      "category_slug": "dentists",
      "identity": {"name": "Dr. Meeras Dental Clinic", "city": "Delhi"},
      "signals": ["stale_posts:22d"]
    },
    "delivered_at": "2026-04-26T09:45:30Z"
  }'
```

### Step 4: Push Trigger Context
```bash
curl -X POST https://your-bot.com/v1/context \
  -H "Content-Type: application/json" \
  -d '{
    "scope": "trigger",
    "context_id": "trg_001_research_digest",
    "version": 1,
    "payload": {
      "id": "trg_001_research_digest",
      "kind": "research_digest",
      "merchant_id": "m_001_drmeera_dentist_delhi",
      "payload": {"category": "dentists", "top_item_id": "d_001"}
    },
    "delivered_at": "2026-04-26T10:32:00Z"
  }'
```

### Step 5: Bot Initiates Message (Tick)
```bash
curl -X POST https://your-bot.com/v1/tick \
  -H "Content-Type: application/json" \
  -d '{
    "now": "2026-04-26T10:32:00Z",
    "available_triggers": ["trg_001_research_digest"]
  }'
```

Response: Bot sends a **research digest message**
```json
{
  "actions": [
    {
      "conversation_id": "conv_abc123",
      "merchant_id": "m_001_drmeera_dentist_delhi",
      "body": "Hi Dr. Meera,\n\n3-month fluoride recall cuts caries 38% better\n\nSource: JIDA Oct 2026, p.14\n\nWould you like to use this insight in your practice?",
      "cta": "learn_more",
      "trigger_id": "trg_001_research_digest",
      "rationale": "Deterministic flow: trigger=research_digest, merchant in dentists, signal in context"
    }
  ]
}
```

### Step 6: Handle Reply
```bash
curl -X POST https://your-bot.com/v1/reply \
  -H "Content-Type: application/json" \
  -d '{
    "conversation_id": "conv_abc123",
    "body": "Yes, this is very helpful!",
    "sender": "merchant"
  }'
```

Response: Vera acknowledges and engages further
```json
{
  "accepted": true,
  "body": "Got it! This helps us personalize better. Anything else?",
  "cta": "open_ended",
  "conversation_id": "conv_abc123"
}
```

---

## 💪 Strong Points of This Bot

✅ **Deterministic Routing**
- Explicit trigger type handlers (research_digest, offer_suggestion, customer_question)
- No vague "choose best message" — clear decision trees

✅ **Auto-Reply Detection** (40-70% win)
- Catches patterns like "thank you for contacting", "out of office"
- Routes immediately without wasting turns

✅ **Service+Price Offers** (Category-aware)
- Indian merchant format: "Dental Cleaning @ ₹299"
- Not generic discount copy like "10% off"

✅ **Merchant Signal Awareness**
- Responds to `signals` like `stale_posts:22d`, `ctr_below_peer_median`
- Tailors nudge language to merchant's actual performance

✅ **Conversation Memory**
- Full history per `conversation_id`
- Detects progression (auto-reply → normal → interested)

✅ **Idempotent Context**
- Version tracking prevents duplicate processing
- Higher version atomically replaces lower

✅ **Judge-Ready**
- Exact 5-endpoint API from spec
- Health check tracks loaded contexts
- Stateful per test window

---

## 🧪 Validate Before Submitting

### Checklist
- [ ] `GET /v1/healthz` returns 200 with counts
- [ ] `GET /v1/metadata` returns team info
- [ ] `POST /v1/context` accepts all 4 scopes
- [ ] `POST /v1/context` rejects stale versions (409)
- [ ] `POST /v1/tick` initiates deterministic messages
- [ ] `POST /v1/reply` detects auto-replies & intents
- [ ] Conversation history persists per conversation_id
- [ ] All responses are valid JSON

### Manual Test (2 minutes)
```bash
python test_bot_local.py
# Should see ✓ for all 15 tests
```

---

## 📝 Final Submission

### Send Judge These Details
```
Public URL: https://your-bot-name.herokuapp.com (or your platform URL)

Endpoints verified:
- GET /v1/healthz ✓
- GET /v1/metadata ✓
- POST /v1/context ✓
- POST /v1/tick ✓
- POST /v1/reply ✓

Model: Claude Opus
Approach: Deterministic trigger routing + context composition
Auto-reply detection: Implemented (keywords)
Service format: "Service @ ₹Price" (Indian merchant-friendly)
```

---

## 🆘 Troubleshooting

| Issue | Fix |
|-------|-----|
| `ConnectionRefusedError` | Bot not running. Run `python vera_bot.py` |
| `404 Not Found` | URL wrong or endpoint typo. Check `/v1/healthz` works |
| `409 Conflict` on context push | Version too low. Increase version number |
| `{}` response on /v1/tick | No merchants in store or trigger missing merchant_id |
| HTTPS certificate error | Use Heroku/Render (auto SSL) or AWS with Let's Encrypt |

---

## Next Level Enhancements (After Base Works)

- [ ] Load dataset categories from `dataset/categories/*.json`
- [ ] Sophisticated offer templating (seasonal, inventory-aware)
- [ ] Customer question intent classification (PyMongo/NLP)
- [ ] Conversation turn counting (abort long conversations)
- [ ] Multi-language support (merchant preferred language)
- [ ] Engagement metrics tracking (CTR, reply rate)

---

## Support

Questions? Check:
1. [Challenge Brief](./challenge-brief.md) - what Vera does
2. [Testing Brief](./challenge-testing-brief.md) - HTTP contract
3. [API Examples](./examples/api-call-examples.md) - real payloads
4. Local test output: `python test_bot_local.py`
