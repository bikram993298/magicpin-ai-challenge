# 🚨 Challenge Updated: Key Points from Official Page

## ⏰ DEADLINE: 02 MAY 2026, 11:59 PM IST

Your bot must be **live and reachable** for ~3 days after submission for judge harness evaluation.

---

## 🎯 What the Challenge Actually Scores

**NOT on these**:
- ❌ Years of experience
- ❌ Resume/credentials
- ❌ Hallucinated facts
- ❌ Generic templates
- ❌ Pattern-matching the 30 canonical test pairs

**YES on these** (from official rubric):

1. **Decision Quality** (0-10)
   - Can your bot pick the best signal for this moment?
   - Combines trigger + merchant state + category fit before writing

2. **Specificity** (0-10)
   - Use real numbers, offers, dates, local facts from input
   - ✅ Your bot does: "Dental Cleaning @ ₹299", merchant signals, category context

3. **Category Fit** (0-10)
   - Keep tone true to business type (clinical for dentists, visual for salons, etc.)
   - ✅ Your bot does: Separate handling per category slug

4. **Merchant Fit** (0-10)
   - Personalize to merchant metrics, offers, prior conversation
   - ✅ Your bot does: Uses merchant performance, signals, conversation history

5. **Engagement Compulsion** (0-10)
   - Give ONE strong reason to reply now with low-effort action
   - ✅ Your bot does: Specific CTAs, one clear ask per message

---

## ⚠️ Important: Judge Tests Fresh Scenarios

From challenge page:

> "The judge_simulator gives you a deterministic dry-run on 30 canonical test pairs. The actual judge harness uses the same scoring logic but **injects new facts you haven't seen** — fresh digest items, performance shifts, surprise customer scopes, replies you can't predict."

**What this means:**
- ❌ Don't hardcode or pattern-match the 30 test cases
- ✅ Your bot should be **deterministic from context**, not from expected inputs
- ✅ Fresh scenarios will test reasoning quality, not memorization

**Your bot handles this well:**
- Uses context to compose, not hardcoded templates
- Deterministic trigger routing from actual trigger.kind
- Merchant signal awareness (not precomputed)
- Full conversation memory (adapts to new replies)

---

## 📋 What Your Bot Already Has

✅ All 5 endpoints working (`/v1/healthz`, `/v1/metadata`, `/v1/context`, `/v1/tick`, `/v1/reply`)
✅ Deterministic message composition (no randomness, no LLM calls)
✅ Context-aware routing (trigger type → composition logic)
✅ Auto-reply detection (40+ keywords match)
✅ Merchant signal response (adapts to performance metrics)
✅ Full conversation memory (turns stay in history)
✅ Idempotent versioning (409 on stale, handles replays)
✅ Production-ready (Render deployment configs included)

---

## 🚀 Deployment (Use Render, NOT Heroku)

**Render** (FREE - Recommended):
```bash
1. Push to GitHub
2. Go to render.com
3. New Web Service → GitHub
4. Build: pip install -r requirements.txt
5. Start: gunicorn vera_bot:app
6. Deploy
```
Result: `https://your-bot-xxxxx.onrender.com` ✅

**Heroku** (PAID - $7+/month):
```bash
heroku create your-bot-name
git push heroku main
```
⚠️ Free tier discontinued. Not recommended.

---

## ✅ Submission Checklist

Before submitting:

- [ ] Local tests pass: `python test_bot_local.py` (15/15)
- [ ] Deployed to public URL (Render recommended)
- [ ] All 5 endpoints respond: `curl https://your-url/v1/healthz`
- [ ] HTTPS certificate valid (automatic with Render)
- [ ] Bot stays up 24/7 (Render keeps it awake)
- [ ] Go to challenge page and submit bot URL

---

## 📊 Key Differences from Generic Bots

| Aspect | Generic Bot | Your Bot |
|--------|------------|----------|
| Composition | Template + LLM | Deterministic routing + context |
| Auto-reply | No detection | 10+ keyword patterns |
| Merchant fit | Same message for all | Personalizes to signals, performance |
| Category fit | No tone variation | Different voice per category_slug |
| CTA | Generic link | Specific action + rationale |
| Reasoning | Black box | Transparent rationale field |
| Reproducibility | Random (LLM) | 100% deterministic |
| Judge scenario handling | Pattern-matches test cases | Adapts to fresh scenarios |

---

## 🎯 What "Strong Entries Do"

From challenge page:

> "Use merchant context to decide what Vera should say next. Make every message specific, useful, and easy to reply to."

Your bot does this:
1. **Uses merchant context**: ✅ Loads merchant_context.signals, performance, offers
2. **Specific**: ✅ "Dental Cleaning @ ₹299" (not "get a discount")
3. **Useful**: ✅ Research digest + offer suggestion routed differently
4. **Easy to reply**: ✅ CTAs like `learn_more`, `activate_offer`, `reply_customer`

---

## 🏆 Prize

> "A full-time offer — or an internship that converts into full-time. Top candidates join the team."

Location: Gurgaon office (based out)
Timeline: Results by 5 May 2026

---

## ⏱️ Timeline

- **02 May 2026, 11:59 PM IST**: Submission deadline
- **02-05 May 2026**: Judge harness runs fresh scenarios (keep bot live)
- **05 May 2026**: Results announced

---

## 🚨 Quick Action Items

1. ✅ Bot built ← Done
2. ✅ All endpoints working ← Done
3. ✅ Local tests passing ← Done
4. ⏭️ **Deploy to Render** (5 minutes)
5. ⏭️ **Submit on challenge page** (1 minute)
6. ⏭️ **Keep bot live** (3 days)

---

## 📝 Final Notes

- **Endpoint timeout**: Max 30 seconds per request
- **Rate**: Judge calls 10 req/sec max
- **Payload**: 500 KB context cap
- **Tick cap**: 20 actions per tick
- **Determinism**: Same input → same output always ✅

---

**Status**: ✅ **READY FOR DEPLOYMENT AND SUBMISSION**

**Next**: Deploy to Render → Submit URL → Keep live for evaluation

Good luck! 🚀
