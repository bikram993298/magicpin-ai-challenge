#!/usr/bin/env python3
"""
Vera Bot - MagicPin AI Challenge
A deterministic merchant engagement assistant with strong flow

Endpoints:
- GET /v1/healthz - health check
- GET /v1/metadata - bot metadata
- POST /v1/context - receive context (category, merchant, customer, trigger)
- POST /v1/tick - periodic wake-up to initiate messages
- POST /v1/reply - handle incoming messages
"""

import os
from datetime import datetime
from dataclasses import dataclass
from typing import Optional, Dict, Any, List
import hashlib

from flask import Flask, request, jsonify
from flask_cors import CORS
import logging

# Initialize Flask app
app = Flask(__name__)
CORS(app)

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# ============================================================================
# Data Models
# ============================================================================

@dataclass
class ContextStore:
    """In-memory context store"""
    categories: Dict[str, Dict[str, Any]] = None
    merchants: Dict[str, Dict[str, Any]] = None
    customers: Dict[str, Dict[str, Any]] = None
    triggers: Dict[str, Dict[str, Any]] = None
    conversations: Dict[str, List[Dict[str, Any]]] = None
    version_tracker: Dict[str, int] = None
    
    def __post_init__(self):
        if self.categories is None:
            self.categories = {}
        if self.merchants is None:
            self.merchants = {}
        if self.customers is None:
            self.customers = {}
        if self.triggers is None:
            self.triggers = {}
        if self.conversations is None:
            self.conversations = {}
        if self.version_tracker is None:
            self.version_tracker = {}

# Global state
context_store = ContextStore()
start_time = datetime.utcnow()

TEAM_NAME = os.getenv("TEAM_NAME", "Bikram")
TEAM_MEMBERS = [
    member.strip()
    for member in os.getenv("TEAM_MEMBERS", "Bikram Barman").split(",")
    if member.strip()
]
MODEL_NAME = os.getenv("MODEL", "deterministic-rules")
CONTACT_EMAIL = os.getenv("CONTACT_EMAIL", "your-email@example.com")
APPROACH = os.getenv(
    "APPROACH",
    "Deterministic composition with context-aware routing",
)
APP_VERSION = os.getenv("APP_VERSION", "1.0.1")


def parse_json_body() -> tuple[Optional[Dict[str, Any]], Optional[tuple]]:
    """Parse a JSON body and return a Flask-style error tuple on invalid input."""
    data = request.get_json(silent=True)
    if data is None:
        return None, (
            jsonify({
                "accepted": False,
                "reason": "invalid_json",
                "details": "Request body must be valid JSON."
            }),
            400,
        )
    if not isinstance(data, dict):
        return None, (
            jsonify({
                "accepted": False,
                "reason": "invalid_payload",
                "details": "Top-level JSON body must be an object."
            }),
            400,
        )
    return data, None


def normalize_context_payload(scope: str, context_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    """Backfill common identifiers so downstream routing is resilient to partial payloads."""
    normalized = dict(payload)

    if scope == "category":
        normalized.setdefault("category_slug", context_id)
        normalized.setdefault("id", context_id)
    elif scope == "merchant":
        normalized.setdefault("merchant_id", context_id)
        normalized.setdefault("id", context_id)
    elif scope == "customer":
        normalized.setdefault("customer_id", context_id)
        normalized.setdefault("id", context_id)
    elif scope == "trigger":
        normalized.setdefault("id", context_id)
        nested_payload = normalized.get("payload", {})
        if isinstance(nested_payload, dict):
            normalized.setdefault("merchant_id", nested_payload.get("merchant_id"))
            normalized.setdefault("customer_id", nested_payload.get("customer_id"))

    return normalized


def resolve_trigger(trigger_id: str) -> Optional[Dict[str, Any]]:
    """Resolve a trigger by stored key or embedded id."""
    if trigger_id in context_store.triggers:
        return context_store.triggers[trigger_id]

    for stored_trigger in context_store.triggers.values():
        if stored_trigger.get("id") == trigger_id:
            return stored_trigger
    return None

# ============================================================================
# Core Composition Logic
# ============================================================================

def compose_message(merchant_context: Dict, category_context: Dict, 
                   trigger: Optional[Dict] = None, customer_context: Optional[Dict] = None) -> Dict:
    """
    CORE LOGIC: Compose a message from context
    
    Flow:
    1. Identify trigger type
    2. Load merchant + category context
    3. Build compelling, category-specific message
    4. Return with metadata
    """
    
    merchant_id = merchant_context.get("merchant_id")
    category_slug = merchant_context.get("category_slug")
    merchant_name = merchant_context.get("identity", {}).get("name", "Partner")
    
    message_body = ""
    cta = "open_ended"
    trigger_id = trigger.get("id") if trigger else None
    
    # Route by trigger type
    if trigger and trigger.get("kind") == "research_digest":
        # Research digest - share clinical insight
        payload = trigger.get("payload", {})
        top_item = payload.get("top_item_id")
        
        # Load digest item from category
        digest_item = None
        if category_slug in context_store.categories:
            category = context_store.categories[category_slug]
            for item in category.get("digest", []):
                if item.get("id") == top_item:
                    digest_item = item
                    break
        
        if digest_item:
            title = digest_item.get("title", "New clinical insight")
            source = digest_item.get("source", "industry research")
            message_body = f"Hi {merchant_name},\n\n{title}\n\nSource: {source}\n\nWould you like to use this insight in your practice?"
            cta = "learn_more"
        else:
            message_body = f"Hi {merchant_name}, we found a relevant clinical update from this week's research. Would you like to hear more?"
    
    elif trigger and trigger.get("kind") == "offer_suggestion":
        # Service+price offer - highly engaging for Indian merchants
        payload = trigger.get("payload", {})
        service = payload.get("service", "Service")
        price = payload.get("price", "₹299")
        message_body = f"Hi {merchant_name},\n\n{service} @ {price} is resonating well in your area.\n\nWould you like to activate this?"
        cta = "activate_offer"
    
    elif trigger and trigger.get("kind") == "customer_question":
        # Customer asking about merchant
        payload = trigger.get("payload", {})
        question = payload.get("question", "How can we help?")
        customer_name = payload.get("customer_name", "A customer")
        message_body = f"Hi {merchant_name},\n\n{customer_name} just asked: {question}\n\nWould you like to reply?"
        cta = "reply_customer"
    
    else:
        # Default: engagement nudge
        recent_signal = merchant_context.get("signals", [])[0] if merchant_context.get("signals") else None
        if recent_signal == "stale_posts:22d":
            message_body = f"Hi {merchant_name},\n\nYour last post was 22 days ago. Fresh posts drive more engagement.\n\nWhat's happening at your business this week?"
        elif recent_signal == "ctr_below_peer_median":
            message_body = f"Hi {merchant_name},\n\nYour click-through rate is below peers in {merchant_context.get('identity', {}).get('locality', 'your area')}.\n\nLet's fix that together."
        else:
            message_body = f"Hi {merchant_name},\n\nWe'd love to help you grow. What's your biggest challenge this week?"
    
    return {
        "conversation_id": f"conv_{hashlib.md5(f'{merchant_id}_{datetime.utcnow().isoformat()}'.encode()).hexdigest()[:8]}",
        "merchant_id": merchant_id,
        "customer_id": None,
        "send_as": "vera",
        "trigger_id": trigger_id,
        "body": message_body,
        "cta": cta,
        "suppression_key": f"{trigger.get('suppression_key', 'default')}:{merchant_id}" if trigger else None,
        "rationale": f"Deterministic flow: trigger={trigger.get('kind') if trigger else 'none'}, merchant in {category_slug}, signal in context"
    }

# ============================================================================
# HTTP Endpoints
# ============================================================================

@app.get("/v1/healthz")
def healthz():
    """Health check endpoint"""
    uptime = (datetime.utcnow() - start_time).total_seconds()
    return jsonify({
        "status": "ok",
        "uptime_seconds": int(uptime),
        "contexts_loaded": {
            "category": len(context_store.categories),
            "merchant": len(context_store.merchants),
            "customer": len(context_store.customers),
            "trigger": len(context_store.triggers)
        }
    }), 200

@app.get("/v1/metadata")
def metadata():
    """Return bot metadata"""
    return jsonify({
        "team_name": TEAM_NAME,
        "team_members": TEAM_MEMBERS,
        "model": MODEL_NAME,
        "approach": APPROACH,
        "contact_email": CONTACT_EMAIL,
        "version": APP_VERSION,
        "submitted_at": datetime.utcnow().isoformat() + "Z",
        "endpoints": ["/v1/healthz", "/v1/metadata", "/v1/context", "/v1/tick", "/v1/reply"]
    }), 200

@app.post("/v1/context")
def receive_context():
    """Receive and store context (category, merchant, customer, trigger)"""
    try:
        data, error = parse_json_body()
        if error:
            return error
        
        scope = data.get("scope")
        context_id = data.get("context_id")
        version = data.get("version", 1)
        payload = data.get("payload", {})
        
        # Validation
        if scope not in ["category", "merchant", "customer", "trigger"]:
            return jsonify({
                "accepted": False,
                "reason": "invalid_scope",
                "details": f"scope must be one of: category, merchant, customer, trigger. Got: {scope}"
            }), 400
        
        if not context_id:
            return jsonify({"accepted": False, "reason": "missing_context_id"}), 400
        
        # Version tracking for idempotency
        version_key = f"{scope}:{context_id}"
        current_version = context_store.version_tracker.get(version_key, 0)
        
        if version <= current_version:
            return jsonify({
                "accepted": False,
                "reason": "stale_version",
                "current_version": current_version
            }), 409
        
        normalized_payload = normalize_context_payload(scope, context_id, payload)

        # Store context
        if scope == "category":
            context_store.categories[context_id] = normalized_payload
        elif scope == "merchant":
            context_store.merchants[context_id] = normalized_payload
        elif scope == "customer":
            context_store.customers[context_id] = normalized_payload
        elif scope == "trigger":
            context_store.triggers[context_id] = normalized_payload
        
        context_store.version_tracker[version_key] = version
        
        ack_id = f"ack_{context_id}_v{version}"
        stored_at = datetime.utcnow().isoformat() + "Z"
        
        logger.info(f"Context stored: {scope}/{context_id} v{version}")
        
        return jsonify({
            "accepted": True,
            "ack_id": ack_id,
            "stored_at": stored_at
        }), 200
        
    except Exception as e:
        logger.error(f"Error in /v1/context: {str(e)}")
        return jsonify({
            "accepted": False,
            "reason": "internal_error",
            "details": str(e)
        }), 500

@app.post("/v1/tick")
def tick():
    """
    Periodic wake-up: bot decides whether to initiate any conversations
    
    Decision logic:
    - For each merchant with a trigger, decide if we should send
    - Compose message deterministically
    - Return list of actions
    """
    try:
        data, error = parse_json_body()
        if error:
            error_body, status_code = error
            return jsonify({"actions": [], **error_body.get_json()}), status_code
        now = data.get("now", datetime.utcnow().isoformat())
        available_triggers = data.get("available_triggers", [])

        if not isinstance(available_triggers, list):
            return jsonify({
                "actions": [],
                "accepted": False,
                "reason": "invalid_available_triggers",
                "details": "available_triggers must be an array."
            }), 400
        
        actions = []
        
        trigger_ids = available_triggers or list(context_store.triggers.keys())

        # Iterate over available triggers
        for trigger_id in trigger_ids:
            trigger = resolve_trigger(trigger_id)
            if not trigger:
                continue

            nested_payload = trigger.get("payload", {})
            merchant_id = (
                trigger.get("merchant_id")
                or (nested_payload.get("merchant_id") if isinstance(nested_payload, dict) else None)
            )

            merchant_context = context_store.merchants.get(merchant_id)
            if not merchant_context and len(context_store.merchants) == 1:
                merchant_context = next(iter(context_store.merchants.values()))

            if not merchant_context:
                logger.info(f"Skipping trigger {trigger_id}: merchant context unavailable")
                continue
            
            category_slug = (
                merchant_context.get("category_slug")
                or merchant_context.get("category")
                or merchant_context.get("vertical")
            )
            
            category_context = context_store.categories.get(category_slug)
            if not category_context and len(context_store.categories) == 1:
                category_context = next(iter(context_store.categories.values()))

            if not category_context:
                logger.info(f"Skipping trigger {trigger_id}: category context unavailable")
                continue

            # Compose message
            message = compose_message(merchant_context, category_context, trigger)
            
            actions.append({
                "conversation_id": message.get("conversation_id"),
                "merchant_id": message.get("merchant_id"),
                "customer_id": message.get("customer_id"),
                "send_as": message.get("send_as"),
                "trigger_id": message.get("trigger_id"),
                "body": message.get("body"),
                "cta": message.get("cta"),
                "suppression_key": message.get("suppression_key"),
                "rationale": message.get("rationale")
            })
            
            # Store conversation
            conversation_id = message.get("conversation_id")
            if conversation_id not in context_store.conversations:
                context_store.conversations[conversation_id] = []
            
            context_store.conversations[conversation_id].append({
                "role": "vera",
                "body": message.get("body"),
                "timestamp": now,
                "cta": message.get("cta")
            })
        
        logger.info(f"Tick at {now}: generated {len(actions)} actions")
        
        return jsonify({"actions": actions}), 200
        
    except Exception as e:
        logger.error(f"Error in /v1/tick: {str(e)}")
        return jsonify({
            "actions": [],
            "error": str(e)
        }), 500

@app.post("/v1/reply")
def reply():
    """
    Handle incoming message (merchant reply or customer question)
    
    Input: conversation_id, message body
    Output: vera's next response
    """
    try:
        data, error = parse_json_body()
        if error:
            return error
        conversation_id = data.get("conversation_id")
        message_body = str(data.get("body", ""))
        sender = data.get("sender", "merchant")  # "merchant" or "customer"
        
        if not conversation_id:
            return jsonify({
                "accepted": False,
                "reason": "missing_conversation_id"
            }), 400

        if sender not in ["merchant", "customer"]:
            return jsonify({
                "accepted": False,
                "reason": "invalid_sender",
                "details": "sender must be either 'merchant' or 'customer'."
            }), 400
        
        # Find or create conversation
        if conversation_id not in context_store.conversations:
            context_store.conversations[conversation_id] = []
        
        # Store incoming message
        context_store.conversations[conversation_id].append({
            "role": sender,
            "body": message_body,
            "timestamp": datetime.utcnow().isoformat() + "Z"
        })
        
        # Deterministic response logic
        response_body = ""
        
        # Auto-reply detection (40-70% of merchant replies are auto-replies)
        if sender == "merchant":
            auto_reply_keywords = ["thank you for contacting", "we will get back", "out of office", "away from"]
            if any(keyword in message_body.lower() for keyword in auto_reply_keywords):
                response_body = "Note: Auto-reply detected. Routing to team."
                cta = "skip"
            elif "join" in message_body.lower() or "interested" in message_body.lower():
                response_body = "Great! Let's get you started. What's your main goal—more bookings, higher ratings, or better customer insights?"
                cta = "action_required"
            elif "help" in message_body.lower() or "how" in message_body.lower():
                response_body = "Happy to help! Send me a specific question about your profile, offers, or campaigns."
                cta = "open_ended"
            else:
                response_body = "Got it! This helps us personalize better. Anything else?"
                cta = "open_ended"
        
        else:  # customer
            response_body = f"Thank you for your interest. I'll connect you with the merchant to answer: {message_body}"
            cta = "merchant_review"
        
        # Store Vera's response
        context_store.conversations[conversation_id].append({
            "role": "vera",
            "body": response_body,
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "cta": cta
        })
        
        logger.info(f"Reply to {conversation_id} from {sender}")
        
        return jsonify({
            "accepted": True,
            "conversation_id": conversation_id,
            "body": response_body,
            "cta": cta,
            "stored_at": datetime.utcnow().isoformat() + "Z"
        }), 200
        
    except Exception as e:
        logger.error(f"Error in /v1/reply: {str(e)}")
        return jsonify({
            "accepted": False,
            "reason": "internal_error",
            "details": str(e)
        }), 500

# ============================================================================
# Main
# ============================================================================

if __name__ == "__main__":
    port = int(os.getenv("PORT", 5000))
    debug = os.getenv("DEBUG", "False") == "True"
    logger.info(f"Starting Vera Bot on port {port}")
    app.run(host="0.0.0.0", port=port, debug=debug)
