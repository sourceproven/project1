"""Unit tests for picture upload and processing"""

import pytest
from backend.models import (
    PictureAsset, PictureAnalysis, PictureBlueprintMapping,
    PictureQualityAssessment
)
from backend.database import SessionLocal, init_db
from backend.blueprint_matcher import BlueprintMatcher
from backend.blueprint_rules import get_blueprint_rules, get_all_blueprint_ids
from backend.vision_ai import VisionAnalyzer


def test_blueprint_ids():
    ids = get_all_blueprint_ids()
    assert len(ids) == 16
    assert "blueprint_01_product_hero" in ids


def test_blueprint_rules():
    rules = get_blueprint_rules("blueprint_01_product_hero")
    assert rules is not None
    assert "element_rules" in rules


def test_matcher_scores():
    matcher = BlueprintMatcher()
    analysis = {
        "description": "Product photo",
        "primary_subject": "product",
        "categories": ["product"],
        "objects": {"product": 1},
        "mood": "professional",
        "sentiment": "positive",
        "brightness": 0.7,
        "contrast": 0.8,
        "sharpness": 0.85,
        "blur_level": 0.1,
        "width": 1920,
        "height": 1080
    }
    result = matcher.calculate_compatibility(analysis, "blueprint_01_product_hero")
    assert "overall_score" in result
    assert result["overall_score"] > 0


def test_analyzer_init():
    analyzer = VisionAnalyzer()
    assert analyzer is not None
    assert hasattr(analyzer, "analyze_picture")
