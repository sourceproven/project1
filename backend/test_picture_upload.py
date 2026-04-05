import pytest
import sys
sys.path.insert(0, '.')

from .models import (
    PictureAsset, PictureAnalysis, PictureBlueprintMapping,
    PictureProcessingRules, PictureQualityAssessment
)
from .database import engine, SessionLocal, init_db
from .blueprint_matcher import BlueprintMatcher
from .blueprint_rules import get_blueprint_rules, get_all_blueprint_ids
from .vision_ai import VisionAnalyzer
import tempfile
import os


@pytest.fixture(scope="session", autouse=True)
def setup_db():
    init_db()


@pytest.fixture
def session():
    s = SessionLocal()
    yield s
    s.close()


class TestBlueprintRules:
    def test_get_all_blueprint_ids(self):
        blueprint_ids = get_all_blueprint_ids()
        assert len(blueprint_ids) == 16

    def test_get_blueprint_rules(self):
        rules = get_blueprint_rules("blueprint_01_product_hero")
        assert rules is not None
        assert "element_rules" in rules

    def test_all_blueprints_have_rules(self):
        for bp_id in get_all_blueprint_ids():
            rules = get_blueprint_rules(bp_id)
            assert rules != {}, f"Blueprint {bp_id} has no rules"


class TestBlueprintMatcher:
    def test_matcher_init(self):
        matcher = BlueprintMatcher()
        assert matcher is not None

    def test_compatibility_scoring(self):
        matcher = BlueprintMatcher()
        analysis = {
            "description": "Product",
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
        assert 0 <= result["overall_score"] <= 1

    def test_find_best_blueprints(self):
        matcher = BlueprintMatcher()
        analysis = {
            "description": "Product",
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
        results = matcher.find_best_blueprints(analysis, top_n=5)
        assert len(results) > 0
        assert len(results) <= 5


class TestDatabase:
    def test_create_picture_asset(self, session):
        asset = PictureAsset(
            workflow_id="test_wf",
            file_path="/test/path.jpg",
            filename="test.jpg",
            width=1920,
            height=1080,
            content_hash="abc123def456"
        )
        session.add(asset)
        session.commit()
        assert asset.id is not None
        asset_id = asset.id
        session.delete(asset)
        session.commit()

    def test_create_analysis(self, session):
        asset = PictureAsset(
            workflow_id="test_wf2",
            file_path="/test2.jpg",
            filename="test2.jpg",
            width=1920,
            height=1080,
            content_hash="xyz789"
        )
        session.add(asset)
        session.commit()
        
        analysis = PictureAnalysis(
            picture_id=asset.id,
            ai_model="claude-vision",
            description="Test image",
            primary_subject="product",
            categories=["test"],
            mood="positive",
            brightness=0.7,
            contrast=0.8,
            sharpness=0.85,
            blur_level=0.1
        )
        session.add(analysis)
        session.commit()
        assert analysis.id is not None
        session.delete(analysis)
        session.delete(asset)
        session.commit()

    def test_quality_assessment(self, session):
        asset = PictureAsset(
            workflow_id="test_wf3",
            file_path="/test3.jpg",
            filename="test3.jpg",
            width=1920,
            height=1080,
            content_hash="hash999"
        )
        session.add(asset)
        session.commit()
        
        assessment = PictureQualityAssessment(
            picture_id=asset.id,
            blueprint_id="blueprint_01_product_hero",
            quality_score=0.85,
            meets_requirements=True,
            clarity_score=0.9,
            ready_for_production=True,
            confidence=0.95
        )
        session.add(assessment)
        session.commit()
        assert assessment.quality_score == 0.85
        session.delete(assessment)
        session.delete(asset)
        session.commit()


class TestVisionAI:
    def test_analyzer_init(self):
        analyzer = VisionAnalyzer()
        assert analyzer is not None


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
