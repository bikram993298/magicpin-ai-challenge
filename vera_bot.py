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
    merchant_reply_state: Dict[str, Dict[str, Any]] = None
    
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
        if self.merchant_reply_state is None:
            self.merchant_reply_state = {}

# Global state
context_store = ContextStore()
start_time = datetime.utcnow()

def env_or_default(name: str, default: str, placeholders: Optional[List[str]] = None) -> str:
    value = os.getenv(name, "").strip()
    blocked = {item.strip().lower() for item in (placeholders or [])}
    if not value or value.lower() in blocked:
        return default
    return value


TEAM_NAME = env_or_default("TEAM_NAME", "Bikram", ["Your Team Name"])
TEAM_MEMBERS = [
    member.strip()
    for member in env_or_default("TEAM_MEMBERS", "Bikram Barman", ["Member1,Member2"]).split(",")
    if member.strip()
]
MODEL_NAME = env_or_default("MODEL", "deterministic-rules", ["claude-opus-4-7"])
CONTACT_EMAIL = env_or_default("CONTACT_EMAIL", "bikrambarmaniiit@example.com", ["your-email@example.com"])
APPROACH = env_or_default(
    "APPROACH",
    "Deterministic composition with context-aware routing",
    ["Deterministic composition with context routing"],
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


def get_reply_text(data: Dict[str, Any]) -> str:
    return str(data.get("body") or data.get("message") or "").strip()


def get_sender_role(data: Dict[str, Any]) -> str:
    sender = data.get("sender") or data.get("from_role") or "merchant"
    return str(sender).strip().lower()


def is_auto_reply(message_body: str) -> bool:
    auto_reply_keywords = [
        "thank you for contacting",
        "our team will respond shortly",
        "we will get back",
        "out of office",
        "away from",
        "auto reply",
        "auto-reply",
        "do not reply",
    ]
    lower_body = message_body.lower()
    return any(keyword in lower_body for keyword in auto_reply_keywords)


def is_hostile_or_opt_out(message_body: str) -> bool:
    hostile_keywords = [
        "stop messaging me",
        "stop messaging",
        "stop",
        "spam",
        "useless",
        "not interested",
        "unsubscribe",
        "leave me alone",
        "don't message",
        "do not message",
    ]
    lower_body = message_body.lower()
    return any(keyword in lower_body for keyword in hostile_keywords)


def is_commitment_signal(message_body: str) -> bool:
    commitment_keywords = [
        "let's do it",
        "lets do it",
        "what's next",
        "whats next",
        "next step",
        "interested",
        "join",
        "sign me up",
        "go ahead",
        "proceed",
        "do it",
    ]
    lower_body = message_body.lower()
    return any(keyword in lower_body for keyword in commitment_keywords)


def get_merchant_state(merchant_id: str) -> Dict[str, Any]:
    if merchant_id not in context_store.merchant_reply_state:
        context_store.merchant_reply_state[merchant_id] = {
            "auto_reply_count": 0,
            "opted_out": False,
        }
    return context_store.merchant_reply_state[merchant_id]


def format_pct(value: Optional[float], digits: int = 0) -> str:
    if value is None:
        return "?"
    return f"{value * 100:.{digits}f}%"


def format_delta(value: Optional[float], digits: int = 0) -> str:
    if value is None:
        return "?"
    sign = "+" if value >= 0 else ""
    return f"{sign}{value * 100:.{digits}f}%"


def first_active_offer(merchant_context: Dict) -> Optional[Dict[str, Any]]:
    for offer in merchant_context.get("offers", []):
        if offer.get("status") == "active":
            return offer
    return None


def review_theme_summary(merchant_context: Dict) -> Optional[Dict[str, Any]]:
    themes = merchant_context.get("review_themes", [])
    if not themes:
        return None
    ranked = sorted(themes, key=lambda item: item.get("occurrences_30d", 0), reverse=True)
    return ranked[0]


def category_voice_label(category_slug: str) -> str:
    labels = {
        "dentists": "clinical",
        "salons": "warm",
        "restaurants": "operator",
        "gyms": "coach",
        "pharmacies": "precise",
    }
    return labels.get(category_slug, "practical")


def merchant_display_name(merchant_context: Dict, category_slug: str) -> str:
    owner_name = merchant_context.get("identity", {}).get("owner_first_name", "")
    merchant_name = merchant_context.get("identity", {}).get("name", "Partner")
    if category_slug == "dentists" and owner_name:
        return f"Dr. {owner_name}"
    if owner_name:
        return owner_name
    return merchant_name


def category_salutation(merchant_context: Dict, category_slug: str) -> str:
    merchant_name = merchant_context.get("identity", {}).get("name", "Partner")
    display_name = merchant_display_name(merchant_context, category_slug)
    if category_slug == "dentists":
        return f"Hi {display_name},"
    if category_slug == "restaurants":
        return f"Hi {display_name},"
    if category_slug == "pharmacies":
        return f"Hi {display_name},"
    if category_slug == "salons":
        return f"Hi {display_name},"
    if category_slug == "gyms":
        return f"Hi {display_name},"
    return f"Hi {merchant_name},"


def get_peer_stats(category_context: Dict) -> Dict[str, Any]:
    return category_context.get("peer_stats", {})


def get_digest_item(category_context: Dict, item_id: str) -> Optional[Dict[str, Any]]:
    for item in category_context.get("digest", []):
        if item.get("id") == item_id:
            return item
    return None


def offer_recommendation(merchant_context: Dict, category_context: Dict) -> Optional[Dict[str, Any]]:
    active_offer = first_active_offer(merchant_context)
    if active_offer:
        return active_offer

    catalog = category_context.get("offer_catalog", [])
    if not catalog:
        return None

    signals = merchant_context.get("signals", [])
    if "no_active_offers" in signals:
        return catalog[0]

    category_slug = merchant_context.get("category_slug")
    preferences = {
        "dentists": "new_user",
        "salons": "new_user",
        "restaurants": "new_user",
        "gyms": "free_trial",
        "pharmacies": "repeat_user",
    }
    desired = preferences.get(category_slug)
    for item in catalog:
        if item.get("type") == desired or item.get("audience") == desired:
            return item
    return catalog[0]


def build_perf_fact(merchant_context: Dict, category_context: Dict) -> str:
    perf = merchant_context.get("performance", {})
    peer = get_peer_stats(category_context)
    locality = merchant_context.get("identity", {}).get("locality", "your area")
    facts = []
    ctr = perf.get("ctr")
    peer_ctr = peer.get("avg_ctr")
    calls = perf.get("calls")
    peer_calls = peer.get("avg_calls_30d")
    views = perf.get("views")
    peer_views = peer.get("avg_views_30d")
    if ctr is not None and peer_ctr is not None:
        facts.append(f"CTR is {format_pct(ctr, 1)} vs {format_pct(peer_ctr, 1)} peer median in {locality}")
    if calls is not None and peer_calls is not None:
        facts.append(f"calls are {calls} vs peer {peer_calls} in the last 30 days")
    if views is not None and peer_views is not None:
        facts.append(f"views are {views} vs peer {peer_views}")
    return facts[0] if facts else "performance has room to improve this week"


def build_signal_fact(merchant_context: Dict) -> Optional[str]:
    signals = merchant_context.get("signals", [])
    conversation_history = merchant_context.get("conversation_history", [])
    if "stale_posts:22d" in signals:
        return "your last GBP post is 22 days old"
    if any(signal.startswith("renewal_due_soon:") for signal in signals):
        days = next(signal.split(":")[1].replace("d", "") for signal in signals if signal.startswith("renewal_due_soon:"))
        return f"your plan renews in {days} days"
    if "unverified_gbp" in signals:
        return "your profile is still unverified"
    if "perf_dip_severe" in signals:
        return "performance dipped sharply in the last 7 days"
    if "engaged_in_last_48h" in signals or "engaged_in_last_24h" in signals:
        return "you already engaged with Vera recently, so this is a good moment to act"
    if conversation_history:
        last_merchant_message = next((item.get("body") for item in reversed(conversation_history) if item.get("from") == "merchant"), None)
        if last_merchant_message:
            return f"your last message was: \"{last_merchant_message[:70]}\""
    return None


def build_default_message(merchant_context: Dict, category_context: Dict) -> tuple[str, str]:
    category_slug = merchant_context.get("category_slug")
    merchant_name = merchant_context.get("identity", {}).get("name", "Partner")
    locality = merchant_context.get("identity", {}).get("locality", "your area")
    active_offer = first_active_offer(merchant_context)
    perf_fact = build_perf_fact(merchant_context, category_context)
    signal_fact = build_signal_fact(merchant_context)
    review_theme = review_theme_summary(merchant_context)
    intro = category_salutation(merchant_context, category_slug)

    if category_slug == "dentists":
        message = (
            f"{intro}\n\n"
            f"Quick clinical-growth check for {merchant_name} in {locality}: {perf_fact}."
        )
        if signal_fact:
            message += f" Also, {signal_fact}."
        if review_theme and review_theme.get("sentiment") == "neg":
            message += f" Review theme to watch: {review_theme.get('theme')} showed up {review_theme.get('occurrences_30d', 0)} times."
        message += "\n\nWould you like a 2-step fix for calls this week?"
        return message, "learn_more"

    if category_slug == "salons":
        message = (
            f"{intro}\n\n"
            f"Quick one for {merchant_name}: {perf_fact}."
        )
        if active_offer:
            message += f" Your active hook \"{active_offer.get('title')}\" is a strong front-door offer."
        if signal_fact:
            message += f" Right now, {signal_fact}."
        message += "\n\nWant one campaign idea you can post today?"
        return message, "campaign_idea"

    if category_slug == "restaurants":
        message = (
            f"{intro}\n\n"
            f"Operator view for {merchant_name}: {perf_fact}."
        )
        if review_theme:
            message += f" The biggest review theme right now is {review_theme.get('theme')} ({review_theme.get('occurrences_30d', 0)} mentions)."
        message += "\n\nWant a low-lift offer for this weeknight window?"
        return message, "offer_idea"

    if category_slug == "gyms":
        message = (
            f"{intro}\n\n"
            f"Quick fitness-business read: {perf_fact}."
        )
        if signal_fact:
            message += f" Also, {signal_fact}."
        message += "\n\nWant a retention-first move for this week?"
        return message, "retention_idea"

    if category_slug == "pharmacies":
        message = (
            f"{intro}\n\n"
            f"Quick pharmacy check: {perf_fact}."
        )
        if review_theme:
            message += f" Customer feedback is clustering around {review_theme.get('theme')}."
        if signal_fact:
            message += f" Also, {signal_fact}."
        message += "\n\nWant one precise refill or shelf action for this week?"
        return message, "next_step"

    return f"{intro}\n\nWe'd love to help you grow. What's your biggest challenge this week?", "open_ended"


def build_goal_followup(merchant_context: Optional[Dict[str, Any]], goal: str) -> str:
    merchant_context = merchant_context or {}
    category_slug = merchant_context.get("category_slug", "")
    locality = merchant_context.get("identity", {}).get("locality", "your locality")
    active_offer = first_active_offer(merchant_context)

    if goal == "bookings":
        if category_slug == "dentists":
            return f"Done. Start with a high-intent front-door offer like Dental Cleaning @ ₹299 and refresh one GBP post this week for {locality}. Want me to draft that post next?"
        if category_slug == "salons":
            return f"Done. Push one clear entry offer and one slot-filler post for {locality}. Want a ready-to-publish caption next?"
        if category_slug == "restaurants":
            return f"Done. Use a low-friction weekday combo instead of a blanket discount in {locality}. Want me to draft the combo now?"
        if category_slug == "gyms":
            return f"Done. Lead with a trial-first hook and one trainer-led transformation post for {locality}. Want the exact copy next?"
        if category_slug == "pharmacies":
            return f"Done. Use refill reminders plus home-delivery visibility to lift repeat orders in {locality}. Want a WhatsApp template next?"
        return "Done. Start with one conversion-focused offer and one fresh post this week. Want the draft next?"

    if goal == "ratings":
        return "Done. Focus on fast review replies, fix the top complaint pattern, and ask happy customers for fresh reviews within 24 hours. Want a reply template next?"

    if goal == "insights":
        active_offer_text = f" Active offer to anchor from: {active_offer.get('title')}." if active_offer else ""
        return f"Done. We'll start with one segment, one trigger, and one offer so the next campaign is measurable.{active_offer_text} Want the draft plan now?"

    return "Done. I can turn that goal into a concrete next step. Want the draft now?"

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
    locality = merchant_context.get("identity", {}).get("locality", "your area")
    perf = merchant_context.get("performance", {})
    peer = get_peer_stats(category_context)
    trigger_id = trigger.get("id") if trigger else None
    trigger_kind = trigger.get("kind") if trigger else None
    payload = trigger.get("payload", {}) if trigger else {}
    intro = category_salutation(merchant_context, category_slug)
    message_body = ""
    cta = "open_ended"

    if trigger_kind in ["research_digest", "regulation_change", "cde_opportunity"]:
        item_id = payload.get("top_item_id") or payload.get("digest_item_id")
        digest_item = get_digest_item(category_context, item_id) if item_id else None
        if digest_item:
            action_line = digest_item.get("actionable", "Worth reviewing this week.")
            source = digest_item.get("source", "industry update")
            deadline = payload.get("deadline_iso")
            deadline_line = f" Deadline: {deadline}." if deadline else ""
            message_body = (
                f"{intro}\n\n"
                f"{digest_item.get('title')}.\n"
                f"Source: {source}.{deadline_line}\n"
                f"Why now for {merchant_name}: {action_line}.\n\n"
                f"Want me to turn this into a merchant-facing next step?"
            )
        else:
            message_body = f"{intro}\n\nThere is a fresh {category_voice_label(category_slug)} update relevant to {merchant_name}. Want the short version?"
        cta = "learn_more"

    elif trigger_kind == "offer_suggestion":
        service = payload.get("service", "Service")
        price = payload.get("price", "₹299")
        views = perf.get("views")
        ctr = perf.get("ctr")
        message_body = (
            f"{intro}\n\n"
            f"{service} @ {price} is a good fit for {locality} right now."
        )
        if views is not None and ctr is not None:
            message_body += f" You already have {views} views in 30 days, so a sharper conversion hook matters more than extra reach."
        message_body += "\n\nWant me to activate this as your next lead offer?"
        cta = "activate_offer"

    elif trigger_kind == "customer_question":
        question = payload.get("question", "How can we help?")
        customer_name = payload.get("customer_name", "A customer")
        message_body = (
            f"{intro}\n\n"
            f"{customer_name} asked: \"{question}\""
            f"\n\nWould you like a quick reply drafted in your tone?"
        )
        cta = "reply_customer"

    elif trigger_kind in ["perf_dip", "seasonal_perf_dip"]:
        metric = payload.get("metric", "performance")
        delta_pct = payload.get("delta_pct")
        baseline = payload.get("vs_baseline")
        seasonal_note = payload.get("season_note")
        message_body = (
            f"{intro}\n\n"
            f"{metric.capitalize()} are down {format_delta(delta_pct)} in the last {payload.get('window', '7d')} for {merchant_name}."
        )
        if baseline is not None:
            message_body += f" Baseline was {baseline}."
        if seasonal_note:
            message_body += f" Context: {seasonal_note.replace('_', ' ')}."
        message_body += f" In {locality}, peer median CTR is {format_pct(peer.get('avg_ctr'), 1)}."
        message_body += "\n\nWant the fastest fix for this week's dip?"
        cta = "fix_dip"

    elif trigger_kind == "renewal_due":
        message_body = (
            f"{intro}\n\n"
            f"Your {payload.get('plan', 'plan')} renews in {payload.get('days_remaining', '?')} days."
            f" Current 30-day performance: {perf.get('views', '?')} views, {perf.get('calls', '?')} calls, {perf.get('leads', '?')} leads."
            f"\n\nWant a quick ROI recap before you renew?"
        )
        cta = "renewal_review"

    elif trigger_kind in ["festival_upcoming", "ipl_match_today", "category_seasonal"]:
        if trigger_kind == "festival_upcoming":
            message_body = (
                f"{intro}\n\n"
                f"{payload.get('festival', 'Festival')} is {payload.get('days_until', '?')} days away on {payload.get('date', '?')}."
                f" Seasonal beat for {category_context.get('display_name', category_slug)} starts early, so this is the right setup window."
                f"\n\nWant one timely offer to publish this week?"
            )
        elif trigger_kind == "ipl_match_today":
            message_body = (
                f"{intro}\n\n"
                f"{payload.get('match', 'Tonight match')} starts at {payload.get('match_time_iso', '?')}."
                f" Match-night demand in {payload.get('city', locality)} tends to favor low-friction combos over broad discounts."
                f"\n\nWant a same-day combo idea for tonight?"
            )
        else:
            trends = ", ".join(payload.get("trends", [])[:3])
            message_body = (
                f"{intro}\n\n"
                f"{payload.get('season', 'This season').replace('_', ' ')} demand shift: {trends}."
                f"\n\nWant the one shelf or offer move that fits {merchant_name} best?"
            )
        cta = "seasonal_action"

    elif trigger_kind in ["review_theme_emerged", "review_theme_late_delivery"]:
        message_body = (
            f"{intro}\n\n"
            f"Review theme alert: {payload.get('theme', 'feedback issue')} appeared {payload.get('occurrences_30d', '?')} times in 30 days."
            f" Common complaint: \"{payload.get('common_quote', 'customer friction is increasing')}\"."
            f"\n\nWant a reply + ops fix you can use today?"
        )
        cta = "fix_reviews"

    elif trigger_kind in ["active_planning_intent", "curious_ask_due"]:
        intent_topic = payload.get("intent_topic") or payload.get("ask_template", "this idea")
        last_message = payload.get("merchant_last_message")
        message_body = (
            f"{intro}\n\n"
            f"You already showed intent on {intent_topic.replace('_', ' ')}."
        )
        if last_message:
            message_body += f" Your last message was: \"{last_message}\"."
        message_body += "\n\nWant me to draft the first version now?"
        cta = "draft_now"

    elif trigger_kind in ["supply_alert", "gbp_unverified", "winback_eligible", "dormant_with_vera", "competitor_opened", "milestone_reached", "perf_spike"]:
        if trigger_kind == "supply_alert":
            message_body = (
                f"{intro}\n\n"
                f"Supply alert: {payload.get('molecule', 'a product')} batches {', '.join(payload.get('affected_batches', [])[:2])} need review."
                f" Manufacturer: {payload.get('manufacturer', 'listed in alert')}."
                f"\n\nWant the safest customer-communication step first?"
            )
            cta = "safety_action"
        elif trigger_kind == "gbp_unverified":
            message_body = (
                f"{intro}\n\n"
                f"Your profile is still unverified. Similar merchants typically gain around {format_pct(payload.get('estimated_uplift_pct'), 0)} more visibility after verification."
                f"\n\nWant the fastest verification path for this profile?"
            )
            cta = "verify_now"
        elif trigger_kind == "winback_eligible":
            message_body = (
                f"{intro}\n\n"
                f"You've been inactive for {payload.get('days_since_expiry', '?')} days and performance is down {format_delta(payload.get('perf_dip_pct'))}."
                f" Since expiry, {payload.get('lapsed_customers_added_since_expiry', '?')} more customers have slipped into lapsed status."
                f"\n\nWant a win-back offer that feels low-risk?"
            )
            cta = "winback_offer"
        elif trigger_kind == "dormant_with_vera":
            message_body = (
                f"{intro}\n\n"
                f"It's been {payload.get('days_since_last_merchant_message', '?')} days since the last Vera conversation about {payload.get('last_topic', 'growth')}."
                f"\n\nShould we restart with one useful, low-lift idea?"
            )
            cta = "restart"
        elif trigger_kind == "competitor_opened":
            message_body = (
                f"{intro}\n\n"
                f"{payload.get('competitor_name', 'A competitor')} opened {payload.get('distance_km', '?')} km away and launched {payload.get('their_offer', 'a sharper offer')}."
                f"\n\nWant a response that protects margin instead of racing to the bottom?"
            )
            cta = "competitive_response"
        elif trigger_kind == "milestone_reached":
            message_body = (
                f"{intro}\n\n"
                f"You're at {payload.get('value_now', '?')} {payload.get('metric', 'units')} and closing in on {payload.get('milestone_value', '?')}."
                f"\n\nWant a quick nudge to cross that milestone faster?"
            )
            cta = "milestone_push"
        else:
            message_body = (
                f"{intro}\n\n"
                f"{payload.get('metric', 'Performance').capitalize()} are up {format_delta(payload.get('delta_pct'))} in the last {payload.get('window', '7d')}."
                f" Likely driver: {payload.get('likely_driver', 'recent activity').replace('_', ' ')}."
                f"\n\nWant to double down while the momentum is live?"
            )
            cta = "double_down"

    else:
        message_body, cta = build_default_message(merchant_context, category_context)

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
        message_body = get_reply_text(data)
        sender = get_sender_role(data)
        merchant_id = str(data.get("merchant_id") or "unknown_merchant")
        merchant_context = context_store.merchants.get(merchant_id, {})
        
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
        action = "send"
        wait_seconds = None
        merchant_state = get_merchant_state(merchant_id)
        
        if sender == "merchant":
            if merchant_state.get("opted_out"):
                response_body = "Understood. We won't message you again."
                cta = "stop"
                action = "end"
            elif is_hostile_or_opt_out(message_body):
                merchant_state["opted_out"] = True
                response_body = "Sorry about that. We won't message you again."
                cta = "stop"
                action = "end"
            elif is_auto_reply(message_body):
                merchant_state["auto_reply_count"] = merchant_state.get("auto_reply_count", 0) + 1
                if merchant_state["auto_reply_count"] >= 2:
                    response_body = "Thanks. This looks like an auto-reply, so we'll stop here for now."
                    cta = "stop"
                    action = "end"
                else:
                    response_body = "Thanks. This looks automated, so we'll wait before following up."
                    cta = "wait"
                    action = "wait"
                    wait_seconds = 86400
            elif is_commitment_signal(message_body):
                merchant_state["auto_reply_count"] = 0
                response_body = (
                    "Done. Reply with 1 for more bookings, 2 for higher ratings, "
                    "or 3 for better customer insights, and I'll tailor the next move."
                )
                cta = "action_required"
                action = "send"
            elif "help" in message_body.lower() or "how" in message_body.lower():
                merchant_state["auto_reply_count"] = 0
                response_body = "Happy to help. Tell me whether you want help with offers, ratings, profile visibility, or customer retention."
                cta = "open_ended"
                action = "send"
            elif "1" == message_body.strip():
                merchant_state["auto_reply_count"] = 0
                response_body = build_goal_followup(merchant_context, "bookings")
                cta = "proceed"
                action = "send"
            elif "2" == message_body.strip():
                merchant_state["auto_reply_count"] = 0
                response_body = build_goal_followup(merchant_context, "ratings")
                cta = "proceed"
                action = "send"
            elif "3" == message_body.strip():
                merchant_state["auto_reply_count"] = 0
                response_body = build_goal_followup(merchant_context, "insights")
                cta = "proceed"
                action = "send"
            elif "join" in message_body.lower() or "interested" in message_body.lower():
                merchant_state["auto_reply_count"] = 0
                response_body = "Done. Next, confirm the outcome you want first: more bookings, higher ratings, or better customer insights."
                cta = "skip"
                action = "send"
            else:
                merchant_state["auto_reply_count"] = 0
                response_body = "Got it. Share your goal or ask for an offer, rating, or campaign draft, and I'll help with the next step."
                cta = "open_ended"
                action = "send"
        
        else:  # customer
            response_body = f"Thank you for your interest. I'll connect you with the merchant to answer: {message_body}"
            cta = "merchant_review"
            action = "send"
        
        # Store Vera's response
        context_store.conversations[conversation_id].append({
            "role": "vera",
            "body": response_body,
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "cta": cta,
            "action": action
        })
        
        logger.info(f"Reply to {conversation_id} from {sender}")

        response_payload = {
            "accepted": True,
            "conversation_id": conversation_id,
            "merchant_id": merchant_id,
            "body": response_body,
            "cta": cta,
            "action": action,
            "stored_at": datetime.utcnow().isoformat() + "Z"
        }

        if wait_seconds is not None:
            response_payload["wait_seconds"] = wait_seconds

        return jsonify(response_payload), 200
        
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
