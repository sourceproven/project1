import pytest
from models import PictureAsset, PictureAnalysis, PictureBlueprintMapping, PictureProcessingRules, PictureQualityAssessment, init_db, get_session, get_engine
from blueprint_matcher import BlueprintMatcher
from blueprint_rules import get_blueprint_rules, get_all_blueprint_ids
from vision_ai import VisionAnalyzer
import tempfile
import os


@pytest.fixture(scope="session")
def test_db():
    db_fd, db_path = tempfile.mkstemp()
    db_url = f"sqlite:///{db_path}"
    engine = init_db(db_url)
    yield engine
    os.close(db_fd)
    os.unlink(db_path)


@pytest.fixture
def session(test_db):
    session = get_session(test_db)
    yield session
    session.close()


class TestBlueprintRules:
    def test_get_all_blueprint_ids(self):
        blueprint_ids = get_all_blueprint_ids()
        assert len(blueprint_ids) == 16
        assert "blueprint_01_product_hero" in blueprint_ids
        assert "blueprint_16_banner_header" in blueprint_ids

    def test_get_blueprint_rules(self):
        rules = get_blueprint_rules("blueprint_01_product_hero")
        assert rules is not None
        assert "element_rules" in rules
        assert "validation_rules" in rules
        assert "transformation_rules" in rules
        assert rules.get("quality_threshold", 0) > 0

    def test_invalid_blueprint(self):
        rules = get_blueprint_rules("invalid_blueprint")
        assert rules == {}


class TestBlueprintMatcher:
    def test_matcher_initialization(self):
        matcher = BlueprintMatcher()
        assert matcher is not None
        assert hasattr(matcher, 'calculate_compatibility')
        assert hasattr(matcher, 'find_best_blueprints')

    def test_calculate_compatibility(self):
        matcher = BlueprintMatcher()
        analysis = {
            "description": "Product photo",
            "primary_subject": "product",
            "categories": ["product", "ecommerce"],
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
        assert "element_scores" in result
        assert "is_recommended" in result

    def test_find_best_blueprints(self):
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
        results = matcher.find_best_blueprints(analysis, top_n=5)
        assert len(results) <= 5
        assert len(results) > 0
        assert results[0]["overall_score"] >= results[-1]["overall_score"]


class TestDatabase:
    def test_create_picture_asset(self, session):
        asset = PictureAsset(
            workflow_id="test_workflow",
            file_path="/test/path.jpg",
            filename="test.jpg",
            file_size=1024,
            mime_type="image/jpeg",
            width=1920,
            height=1080,
            content_hash="abc123"
        )
        session.add(asset)
        session.commit()
        assert asset.id is not None

    def test_create_picture_analysis(self, session):
        asset = PictureAsset(
            workflow_id="test",
            file_path="/test.jpg",
            filename="test.jpg",
            width=1920,
            height=1080,
            content_hash="hash1"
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
            sentiment="positive",
            brightness=0.7,
            contrast=0.8,
            sharpness=0.85,
            blur_level=0.1
        )
        session.add(analysis)
        session.commit()
        assert analysis.id is not None
        assert analysis.picture_id == asset.id

    def test_blueprint_mapping(self, session):
        asset = PictureAsset(
            workflow_id="test",
            file_path="/test.jpg",
            filename="test.jpg",
            width=1920,
            height=1080,
            content_hash="hash2"
        )
        session.add(asset)
        session.commit()
        
        mapping = PictureBlueprintMapping(
            picture_id=asset.id,
            blueprint_id="blueprint_01_product_hero",
            blueprint_name="Product Hero",
            compatibility_score=0.85,
            element_scores={"subject": 0.9},
            is_recommended=True
        )
        session.add(mapping)
        session.commit()
        assert mapping.id is not None
        assert mapping.compatibility_score == 0.85

    def test_quality_assessment(self, session):
        asset = PictureAsset(
            workflow_id="test",
            file_path="/test.jpg",
            filename="test.jpg",
            width=1920,
            height=1080,
            content_hash="hash3"
        )
        session.add(asset)
        session.commit()
        
        assessment = PictureQualityAssessment(
            picture_id=asset.id,
            blueprint_id="blueprint_01_product_hero",
            quality_score=0.80,
            meets_requirements=True,
            resolution_score=1.0,
            clarity_score=0.85,
            composition_score=0.75,
            subject_match_score=0.90,
            color_harmony_score=0.80,
            ready_for_production=True,
            confidence=0.9
        )
        session.add(assessment)
        session.commit()
        assert assessment.quality_score == 0.80
        assert assessment.ready_for_production is True


class TestVisionAI:
    def test_analyzer_initialization(self):
        analyzer = VisionAnalyzer(api_key="test_key")
        assert analyzer is not None
        assert hasattr(analyzer, 'analyze_picture')

    def test_mock_analysis(self):
        analyzer = VisionAnalyzer(api_key=None)
        with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as f:
            f.write(b"fake image data")
            f.flush()
            analysis = analyzer.analyze_picture(f.name)
            assert "description" in analysis
            assert "primary_subject" in analysis
            assert "brightness" in analysis
            os.unlink(f.name)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
