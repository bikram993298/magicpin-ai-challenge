# 🚀 Deploy to Render (Detailed Steps)

## Why Render?

✅ **Truly free** - No $7/month minimum like Heroku  
✅ **No credit card** - Sign up free, stays free  
✅ **Always awake** - Won't spin down, perfect for judge harness  
✅ **Auto HTTPS** - Certificate included  
✅ **Simple UI** - 5 clicks to deploy  

---

## Step-by-Step Deployment

### Step 1: Push Code to GitHub (2 minutes)

If your code isn't on GitHub yet:

```bash
cd d:\Downloads\magicpin-ai-challenge

# Initialize git repo
git init

# Add all files
git add .

# Commit
git commit -m "Vera bot submission - ready for deployment"

# Add GitHub remote (replace with your repo URL)
git remote add origin https://github.com/YOUR-USERNAME/magicpin-ai-challenge.git

# Push to GitHub
git branch -M main
git push -u origin main
```

### Step 2: Sign Up on Render (1 minute)

1. Go to https://render.com
2. Click "Sign up" 
3. Choose "Sign up with GitHub" (easiest)
4. Authorize and connect your GitHub account
5. Done - you're logged in

### Step 3: Create Web Service (2 minutes)

1. Click **"New +"** in top right
2. Select **"Web Service"**
3. Search for your GitHub repo: `magicpin-ai-challenge`
4. Click "Connect" next to your repo
5. Fill in the form:

```
Name: vera-bot-[your-name]
Region: Singapore (or closest to you)
Branch: main
Runtime: Python 3
Build Command: pip install -r requirements.txt
Start Command: gunicorn vera_bot:app
Instance Type: Free
```

6. Scroll down and click **"Create Web Service"**

Render will now:
- Clone your repo
- Install dependencies
- Start the bot
- Assign a public URL

**Wait 3-5 minutes** for deployment to complete.

### Step 4: Get Your Public URL (1 minute)

1. In Render dashboard, you'll see your service
2. Once it says "Deployed" (green), click the service name
3. Find your **public URL** at the top, like:
   ```
   https://vera-bot-myname.onrender.com
   ```

Copy this URL - you'll need it for submission.

### Step 5: Verify Bot is Running (2 minutes)

Test your public URL:

```bash
# Test health check
curl https://vera-bot-myname.onrender.com/v1/healthz
```

Expected response:
```json
{
  "status": "ok",
  "uptime_seconds": 123,
  "contexts_loaded": {"category": 0, "merchant": 0, "customer": 0, "trigger": 0}
}
```

If you see this, **deployment is successful!** ✅

Test the other endpoints:

```bash
# Metadata
curl https://vera-bot-myname.onrender.com/v1/metadata

# Context push (test)
curl -X POST https://vera-bot-myname.onrender.com/v1/context \
  -H "Content-Type: application/json" \
  -d '{"scope":"category","context_id":"dentists","version":1,"payload":{},"delivered_at":"2026-04-26T09:45:00Z"}'
```

Both should return **200 OK**.

---

## 🎯 What if Deployment Fails?

### Issue: "Failed to build"

**Solution**: Check build logs in Render dashboard
1. Click your service name
2. Go to "Logs" tab
3. Look for error messages
4. Common fixes:
   - Missing `requirements.txt`
   - Typo in Python version in `runtime.txt`
   - Missing dependency

### Issue: "Health check failed"

**Solution**: Bot isn't responding to `/v1/healthz`
1. Check that `vera_bot.py` has the endpoint
2. Try redeploying: "Redeploy latest" in Render dashboard
3. Wait another 2 minutes

### Issue: "Connection timeout"

**Solution**: Bot might be slow to start
1. Wait 5 minutes after deployment
2. Try again

---

## ✅ After Successful Deployment

You now have:
- **Public HTTPS URL**: `https://vera-bot-myname.onrender.com`
- **All 5 endpoints live**: `/v1/healthz`, `/v1/metadata`, `/v1/context`, `/v1/tick`, `/v1/reply`
- **Bot stays awake 24/7**: Perfect for judge harness
- **Auto-restarts**: If it crashes, Render restarts it

---

## 📝 Next: Submit to Challenge

1. Go to MagicPin AI Challenge page
2. Fill in submission form:
   - **Bot URL**: `https://vera-bot-myname.onrender.com`
   - **Team**: Your name/team
   - **Email**: Your email
   - **Model**: Claude Opus
   - **Approach**: Deterministic trigger routing + context composition

3. Click "Submit"

4. **Keep your bot live** for ~3 days while judge harness tests it

---

## 🔍 Monitor Your Bot

After submission, you can check your bot's health:

```bash
# Check status
curl https://vera-bot-myname.onrender.com/v1/healthz

# See logs in Render dashboard:
# 1. Go to https://render.com/dashboard
# 2. Click your service name
# 3. Go to "Logs" tab
# 4. Watch real-time logs
```

---

## 🆘 Support

If you run into issues:

1. **Render docs**: https://render.com/docs
2. **Bot logs**: Check Render dashboard → Logs
3. **Local testing**: `python vera_bot.py` (debug locally first)
4. **Your GitHub repo**: Redeploy from latest code

---

## ✨ That's It!

You now have a publicly accessible bot that:
- ✅ Responds to all 5 endpoints
- ✅ Handles context pushes
- ✅ Composes deterministic messages
- ✅ Detects auto-replies
- ✅ Routes by trigger type
- ✅ Maintains conversation memory

**Ready for MagicPin judge evaluation!** 🚀

---

**Quick Checklist:**
- [ ] Code pushed to GitHub
- [ ] Render account created (free)
- [ ] Web Service deployed
- [ ] Public URL obtained
- [ ] `/v1/healthz` responds with 200
- [ ] Bot stays live 24/7
- [ ] Ready for submission
