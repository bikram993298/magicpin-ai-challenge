#!/usr/bin/env python3
"""
Local test script for Vera Bot
Tests all 5 endpoints with realistic payloads

Run: python test_bot_local.py
"""

import requests
import json
import time
from datetime import datetime

BASE_URL = "http://localhost:5000"

# ANSI colors
GREEN = '\033[92m'
RED = '\033[91m'
BLUE = '\033[94m'
RESET = '\033[0m'

def test(name, method, endpoint, payload=None, expected_status=200):
    """Test helper"""
    url = f"{BASE_URL}{endpoint}"
    print(f"\n{BLUE}TEST: {name}{RESET}")
    print(f"  {method} {endpoint}")
    
    try:
        if method == "GET":
            resp = requests.get(url)
        else:
            resp = requests.post(url, json=payload, headers={"Content-Type": "application/json"})
        
        status = resp.status_code
        passed = status == expected_status
        
        symbol = f"{GREEN}✓{RESET}" if passed else f"{RED}✗{RESET}"
        print(f"  Status: {symbol} {status} (expected {expected_status})")
        
        if resp.headers.get("content-type") == "application/json":
            data = resp.json()
            print(f"  Response: {json.dumps(data, indent=4)[:500]}")
        
        return passed
    
    except Exception as e:
        print(f"  {RED}✗ ERROR{RESET}: {str(e)}")
        return False

def main():
    print(f"\n{BLUE}=== Vera Bot - Local Test Suite ==={RESET}")
    print(f"Base URL: {BASE_URL}")
    
    results = []
    
    # Phase 1: Health & Metadata
    print(f"\n{BLUE}--- Phase 1: Health & Metadata ---{RESET}")
    
    results.append(test(
        "1.1: Health check",
        "GET", "/v1/healthz",
        expected_status=200
    ))
    
    results.append(test(
        "1.2: Metadata",
        "GET", "/v1/metadata",
        expected_status=200
    ))
    
    # Phase 2: Context Loading
    print(f"\n{BLUE}--- Phase 2: Context Loading ---{RESET}")
    
    results.append(test(
        "2.1: Load category context (dentists)",
        "POST", "/v1/context",
        {
            "scope": "category",
            "context_id": "dentists",
            "version": 1,
            "payload": {
                "slug": "dentists",
                "voice": {"tone": "peer_clinical", "vocab_taboo": ["guaranteed", "100% safe"]},
                "offer_catalog": [
                    {"id": "den_001", "title": "Dental Cleaning @ ₹299", "value": "299", "audience": "new_user"}
                ],
                "peer_stats": {"avg_rating": 4.4, "avg_ctr": 0.030},
                "digest": [
                    {"id": "d_001", "kind": "research", "title": "3-month fluoride recall cuts caries 38%", "source": "JIDA Oct 2026"}
                ],
                "patient_content_library": [],
                "seasonal_beats": [{"month_range": "Nov-Feb", "note": "exam-stress bruxism spike"}],
                "trend_signals": [{"query": "clear aligners delhi", "delta_yoy": 0.62}]
            },
            "delivered_at": "2026-04-26T09:45:00Z"
        },
        expected_status=200
    ))
    
    results.append(test(
        "2.2: Load merchant context (Dr. Meera)",
        "POST", "/v1/context",
        {
            "scope": "merchant",
            "context_id": "m_001_drmeera_dentist_delhi",
            "version": 1,
            "payload": {
                "merchant_id": "m_001_drmeera_dentist_delhi",
                "category_slug": "dentists",
                "identity": {
                    "name": "Dr. Meera's Dental Clinic",
                    "city": "Delhi",
                    "locality": "Lajpat Nagar",
                    "verified": True,
                    "languages": ["en", "hi"],
                    "owner_first_name": "Meera"
                },
                "subscription": {"status": "active", "plan": "Pro", "days_remaining": 82},
                "performance": {
                    "window_days": 30,
                    "views": 2410,
                    "calls": 18,
                    "directions": 45,
                    "ctr": 0.021,
                    "delta_7d": {"views_pct": 0.18, "calls_pct": -0.05}
                },
                "offers": [{"id": "o_meera_001", "title": "Dental Cleaning @ ₹299", "status": "active"}],
                "conversation_history": [],
                "customer_aggregate": {
                    "total_unique_ytd": 540,
                    "lapsed_180d_plus": 78,
                    "retention_6mo_pct": 0.38,
                    "high_risk_adult_count": 124
                },
                "signals": ["stale_posts:22d", "ctr_below_peer_median"]
            },
            "delivered_at": "2026-04-26T09:45:30Z"
        },
        expected_status=200
    ))
    
    results.append(test(
        "2.3: Load trigger context (research digest)",
        "POST", "/v1/context",
        {
            "scope": "trigger",
            "context_id": "trg_001_research_digest_dentists",
            "version": 1,
            "payload": {
                "id": "trg_001_research_digest_dentists",
                "scope": "merchant",
                "kind": "research_digest",
                "source": "external",
                "merchant_id": "m_001_drmeera_dentist_delhi",
                "customer_id": None,
                "payload": {
                    "category": "dentists",
                    "top_item_id": "d_001"
                },
                "urgency": 2,
                "suppression_key": "research:dentists:2026-W17",
                "expires_at": "2026-05-03T00:00:00Z"
            },
            "delivered_at": "2026-04-26T10:32:00Z"
        },
        expected_status=200
    ))
    
    results.append(test(
        "2.4: Idempotency test (re-push same version)",
        "POST", "/v1/context",
        {
            "scope": "trigger",
            "context_id": "trg_001_research_digest_dentists",
            "version": 1,
            "payload": {"id": "trg_001_research_digest_dentists", "kind": "research_digest"},
            "delivered_at": "2026-04-26T10:32:00Z"
        },
        expected_status=409  # Should reject stale version
    ))
    
    results.append(test(
        "2.5: Health check after context load",
        "GET", "/v1/healthz",
        expected_status=200
    ))
    
    # Phase 3: Message Composition (STEP 3 - Deterministic Flow)
    print(f"\n{BLUE}--- Phase 3: Message Composition (Deterministic Flow) ---{RESET}")
    
    results.append(test(
        "3.1: Tick - initiate message from trigger",
        "POST", "/v1/tick",
        {
            "now": "2026-04-26T10:32:00Z",
            "available_triggers": ["trg_001_research_digest_dentists"]
        },
        expected_status=200
    ))
    
    # Phase 4: Conversation Handling
    print(f"\n{BLUE}--- Phase 4: Conversation Handling ---{RESET}")
    
    results.append(test(
        "4.1: Merchant reply - normal message",
        "POST", "/v1/reply",
        {
            "conversation_id": "conv_abc123",
            "body": "Thanks for the research update! This is helpful.",
            "sender": "merchant"
        },
        expected_status=200
    ))
    
    results.append(test(
        "4.2: Auto-reply detection",
        "POST", "/v1/reply",
        {
            "conversation_id": "conv_def456",
            "body": "Thank you for contacting us. We will get back to you soon!",
            "sender": "merchant"
        },
        expected_status=200
    ))
    
    results.append(test(
        "4.3: Intent - join/interested",
        "POST", "/v1/reply",
        {
            "conversation_id": "conv_ghi789",
            "body": "I'm interested in learning more about campaigns!",
            "sender": "merchant"
        },
        expected_status=200
    ))
    
    results.append(test(
        "4.4: Customer question routing",
        "POST", "/v1/reply",
        {
            "conversation_id": "conv_jkl012",
            "body": "Do you do teeth whitening?",
            "sender": "customer"
        },
        expected_status=200
    ))
    
    # Summary
    print(f"\n{BLUE}=== Test Summary ==={RESET}")
    passed = sum(results)
    total = len(results)
    percentage = (passed / total * 100) if total > 0 else 0
    
    if percentage == 100:
        print(f"{GREEN}✓ All tests passed! ({passed}/{total}){RESET}")
    else:
        print(f"{RED}✗ Some tests failed: {passed}/{total} ({percentage:.0f}%){RESET}")
    
    return 0 if percentage == 100 else 1

if __name__ == "__main__":
    print("\nMake sure bot is running: python vera_bot.py")
    input("Press Enter when ready...")
    exit(main())
