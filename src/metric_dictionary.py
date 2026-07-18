"""
Single definition per metric (semantic layer). Every page imports from here
instead of redefining a metric inline -- this is what "modelled semantic
layer" in the study guide's recommended stack means in practice, and it is
what keeps the exec-deck-vs-dashboard mismatch pitfall from happening.
"""

METRIC_DICTIONARY = {
    "conversion_rate": {
        "definition": "Share of sessions where `converted = 1`.",
        "source_table": "sessions",
        "raw_events": ["session start", "shortlist_add / checkout completion event"],
        "decision_it_changes": "Whether a funnel step or segment is treated as healthy or as a leak to fix.",
        "grain": "session",
    },
    "abandonment_rate": {
        "definition": "Share of non-converted sessions where `abandoned = 1` "
                       "(user left without completing the intended action, distinct from a "
                       "session that is simply still in progress).",
        "source_table": "sessions",
        "raw_events": ["session end without conversion event"],
        "decision_it_changes": "Whether a page/segment needs a performance fix vs a UX/content fix.",
        "grain": "session",
    },
    "api_latency_ms": {
        "definition": "End-to-end server response latency observed by the client for the "
                       "primary API call on that page, in milliseconds.",
        "source_table": "sessions",
        "raw_events": ["client-side request timing beacon"],
        "decision_it_changes": "Whether Engineering treats a page as a performance-risk page.",
        "grain": "session",
    },
    "revenue_per_session": {
        "definition": "Revenue attributed to a session (0 if not converted, else the order "
                       "value of the converting action).",
        "source_table": "sessions",
        "raw_events": ["checkout / shortlist-unlock payment event"],
        "decision_it_changes": "Rupee value used to size any performance fix's business case.",
        "grain": "session",
    },
    "latency_conversion_elasticity": {
        "definition": "Marginal change in conversion log-odds per +100ms of api_latency_ms, "
                       "estimated by logistic regression CONTROLLING for device_tier and "
                       "network_tier (the two known confounders) and error_occurred.",
        "source_table": "sessions (modelled)",
        "raw_events": ["all of the above, jointly"],
        "decision_it_changes": "Whether a latency fix of a given size is worth funding, and "
                                "the rupee estimate attached to it.",
        "grain": "modelled coefficient, not a raw count -- report with a confidence interval.",
    },
    "revenue_at_risk": {
        "definition": "Modelled revenue given up per period due to latency above a defined "
                       "healthy benchmark (p50 of the fastest network/device segment), holding "
                       "segment mix constant. Computed as "
                       "(predicted conversion at benchmark latency - actual conversion) * "
                       "sessions * revenue_per_conversion.",
        "source_table": "sessions (modelled)",
        "raw_events": ["latency_conversion_elasticity model output"],
        "decision_it_changes": "How performance-fix rupee impact is prioritised against other "
                                "engineering work.",
        "grain": "segment x period",
    },
    "rice_priority_score": {
        "definition": "(Reach x Impact x Confidence) / Effort, computed per page_type x "
                       "device_tier segment, where Reach=sessions/day, Impact=revenue_at_risk "
                       "normalised to a 1-3 scale, Confidence=1/(1+relative CI width) capped "
                       "at [0.3, 1.0], Effort=analyst-estimated engineering points (1-5).",
        "source_table": "modelled, derived from revenue_at_risk",
        "raw_events": ["revenue_at_risk, sample size per segment"],
        "decision_it_changes": "The rank order Engineering should work a fix list in.",
        "grain": "segment",
    },
}
