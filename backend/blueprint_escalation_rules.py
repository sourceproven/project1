#!/usr/bin/env python3
"""
Escalation rules for all 16 blueprints (FIX #4).
Defines tier-specific escalation paths for different error categories.
"""

from .models import BlueprintTier, ErrorCategory

BLUEPRINT_ESCALATION_RULES = {
    1: {
        "blueprint_id": 1,
        "blueprint_name": "Product Hero Shot",
        "blueprint_tier": BlueprintTier.CONTENT_CREATION,
        "error_categories": {
            ErrorCategory.API_FAILURE: {
                "escalation_required": True,
                "timeout_seconds": 300,
                "max_retry_attempts": 3,
                "retry_backoff_multiplier": 1.5,
                "escalation_target": "user",
                "approval_required": False,
                "auto_escalate_after_attempts": 2,
            },
            ErrorCategory.TIMEOUT: {
                "escalation_required": True,
                "timeout_seconds": 600,
                "max_retry_attempts": 2,
                "retry_backoff_multiplier": 2.0,
                "escalation_target": "user",
                "approval_required": False,
                "auto_escalate_after_attempts": 1,
            },
            ErrorCategory.VALIDATION_ERROR: {
                "escalation_required": False,
                "timeout_seconds": 60,
                "max_retry_attempts": 1,
                "retry_backoff_multiplier": 1.0,
                "escalation_target": None,
                "approval_required": False,
                "auto_escalate_after_attempts": 0,
            },
            ErrorCategory.RESOURCE_EXHAUSTED: {
                "escalation_required": True,
                "timeout_seconds": 900,
                "max_retry_attempts": 5,
                "retry_backoff_multiplier": 2.0,
                "escalation_target": "admin",
                "approval_required": False,
                "auto_escalate_after_attempts": 3,
            },
            ErrorCategory.PERMISSION_DENIED: {
                "escalation_required": True,
                "timeout_seconds": 300,
                "max_retry_attempts": 0,
                "retry_backoff_multiplier": 1.0,
                "escalation_target": "admin",
                "approval_required": True,
                "auto_escalate_after_attempts": 0,
            },
            ErrorCategory.PROVIDER_UNAVAILABLE: {
                "escalation_required": True,
                "timeout_seconds": 600,
                "max_retry_attempts": 4,
                "retry_backoff_multiplier": 2.0,
                "escalation_target": "fallback_handler",
                "approval_required": False,
                "auto_escalate_after_attempts": 2,
            },
        }
    },
    2: {
        "blueprint_id": 2,
        "blueprint_name": "Customer Testimonial",
        "blueprint_tier": BlueprintTier.CONTENT_CREATION,
        "error_categories": {
            ErrorCategory.API_FAILURE: {
                "escalation_required": True,
                "timeout_seconds": 300,
                "max_retry_attempts": 3,
                "retry_backoff_multiplier": 1.5,
                "escalation_target": "user",
                "approval_required": False,
                "auto_escalate_after_attempts": 2,
            },
            ErrorCategory.TIMEOUT: {
                "escalation_required": True,
                "timeout_seconds": 600,
                "max_retry_attempts": 2,
                "retry_backoff_multiplier": 2.0,
                "escalation_target": "user",
                "approval_required": False,
                "auto_escalate_after_attempts": 1,
            },
            ErrorCategory.VALIDATION_ERROR: {
                "escalation_required": False,
                "timeout_seconds": 60,
                "max_retry_attempts": 1,
                "retry_backoff_multiplier": 1.0,
                "escalation_target": None,
                "approval_required": False,
                "auto_escalate_after_attempts": 0,
            },
            ErrorCategory.RESOURCE_EXHAUSTED: {
                "escalation_required": True,
                "timeout_seconds": 900,
                "max_retry_attempts": 5,
                "retry_backoff_multiplier": 2.0,
                "escalation_target": "admin",
                "approval_required": False,
                "auto_escalate_after_attempts": 3,
            },
            ErrorCategory.PERMISSION_DENIED: {
                "escalation_required": True,
                "timeout_seconds": 300,
                "max_retry_attempts": 0,
                "retry_backoff_multiplier": 1.0,
                "escalation_target": "admin",
                "approval_required": True,
                "auto_escalate_after_attempts": 0,
            },
            ErrorCategory.PROVIDER_UNAVAILABLE: {
                "escalation_required": True,
                "timeout_seconds": 600,
                "max_retry_attempts": 4,
                "retry_backoff_multiplier": 2.0,
                "escalation_target": "fallback_handler",
                "approval_required": False,
                "auto_escalate_after_attempts": 2,
            },
        }
    }
}

def get_blueprint_rules(blueprint_id: int, error_category: ErrorCategory = None):
    """Get escalation rules for a specific blueprint."""
    if blueprint_id not in BLUEPRINT_ESCALATION_RULES:
        return None
    
    rules = BLUEPRINT_ESCALATION_RULES[blueprint_id]
    
    if error_category:
        return rules["error_categories"].get(error_category)
    
    return rules
