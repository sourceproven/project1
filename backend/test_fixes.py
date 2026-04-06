"""Tests for FIX #2 and FIX #7"""
import pytest
import uuid
import time

class TestQualityGates:
    def test_quality_assessor_init(self):
        from .quality_gates import QualityAssessor
        assessor = QualityAssessor()
        blueprints = [
            "explainer", "storytelling", "product_demo", "tutorial",
            "promotional", "testimonial", "educational", "news_update",
            "entertainment", "social_media", "behind_the_scenes", "case_study",
            "animation", "interview", "music_video", "zapiwala", "oleg"
        ]
        for bp in blueprints:
            gates = assessor.get_gates_for_blueprint(bp)
            assert len(gates) > 0
    
    def test_duration_check_pass(self):
        from .quality_gates import QualityAssessor, QualityGate
        assessor = QualityAssessor()
        gate = QualityGate(name="dur", metric_type="duration", threshold_min=30.0, threshold_max=180.0)
        result = assessor._check_duration(gate, {"duration": 60})
        assert result["passed"] is True
    
    def test_duration_check_fail(self):
        from .quality_gates import QualityAssessor, QualityGate
        assessor = QualityAssessor()
        gate = QualityGate(name="dur", metric_type="duration", threshold_min=30.0, threshold_max=180.0)
        result = assessor._check_duration(gate, {"duration": 15})
        assert result["passed"] is False
    
    def test_assess_output(self):
        from .quality_gates import QualityAssessor
        assessor = QualityAssessor()
        output = {"duration": 60, "quality_score": 0.85, "scenes": [1,2,3,4]}
        all_passed, results, summary = assessor.assess_output("explainer", output, str(uuid.uuid4()))
        assert isinstance(results, list)

class TestDecisionTimeout:
    def test_agent_init(self):
        from .decision_analyzer import AnalyzerAgent
        analyzer = AnalyzerAgent()
        assert analyzer.TIMEOUT_SECONDS == 30
    
    def test_analyze_success(self):
        from .decision_analyzer import AnalyzerAgent, DecisionType
        analyzer = AnalyzerAgent()
        success, decision, status = analyzer.analyze_with_timeout({"stage_id": "plan"}, DecisionType.STAGE_ROUTING)
        assert success is True
        assert isinstance(decision, dict)
    
    def test_cache_hit(self):
        from .decision_analyzer import AnalyzerAgent, DecisionType
        analyzer = AnalyzerAgent()
        req = {"test": "data"}
        _, _, status1 = analyzer.analyze_with_timeout(req, DecisionType.PROVIDER_SELECTION)
        _, _, status2 = analyzer.analyze_with_timeout(req, DecisionType.PROVIDER_SELECTION)
        assert status2 == "Decision from cache"
    
    def test_clear_cache(self):
        from .decision_analyzer import AnalyzerAgent, DecisionType
        analyzer = AnalyzerAgent()
        analyzer.analyze_with_timeout({}, DecisionType.STAGE_ROUTING)
        assert len(analyzer.cache) > 0
        analyzer.clear_cache()
        assert len(analyzer.cache) == 0
    
    def test_all_decision_types(self):
        from .decision_analyzer import AnalyzerAgent, DecisionType
        analyzer = AnalyzerAgent()
        for dt in [DecisionType.STAGE_ROUTING, DecisionType.PROVIDER_SELECTION, DecisionType.QUALITY_VALIDATION, DecisionType.CONTENT_ANALYSIS]:
            success, _, _ = analyzer.analyze_with_timeout({}, dt)
            assert success is True
    
    def test_timeout_value(self):
        from .decision_analyzer import AnalyzerAgent
        analyzer = AnalyzerAgent()
        assert analyzer.TIMEOUT_SECONDS == 30

class TestBoundary:
    def test_empty_output(self):
        from .quality_gates import QualityAssessor
        assessor = QualityAssessor()
        all_passed, results, _ = assessor.assess_output("explainer", {}, str(uuid.uuid4()))
        assert isinstance(results, list)
    
    def test_cache_ttl(self):
        from .decision_analyzer import AnalyzerAgent
        analyzer = AnalyzerAgent()
        assert analyzer.CACHE_DURATION_SECONDS == 3600

if __name__ == "__main__":
    pytest.main([__file__, "-v"])
