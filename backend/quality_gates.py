"""Blueprint-Aware Quality Gates (FIX #2)"""
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass
import uuid

@dataclass
class QualityGate:
    name: str
    metric_type: str
    threshold_min: Optional[float] = None
    threshold_max: Optional[float] = None
    priority: str = "medium"
    description: str = ""

BLUEPRINT_QUALITY_GATES: Dict[str, List[QualityGate]] = {
    "explainer": [QualityGate(name="video_duration", metric_type="duration", threshold_min=30.0, threshold_max=180.0, priority="high")],
    "storytelling": [QualityGate(name="video_duration", metric_type="duration", threshold_min=60.0, threshold_max=300.0, priority="high")],
    "product_demo": [QualityGate(name="video_duration", metric_type="duration", threshold_min=30.0, threshold_max=180.0, priority="high")],
    "tutorial": [QualityGate(name="video_duration", metric_type="duration", threshold_min=120.0, threshold_max=600.0, priority="high")],
    "promotional": [QualityGate(name="video_duration", metric_type="duration", threshold_min=15.0, threshold_max=60.0, priority="high")],
    "testimonial": [QualityGate(name="video_duration", metric_type="duration", threshold_min=20.0, threshold_max=90.0, priority="high")],
    "educational": [QualityGate(name="video_duration", metric_type="duration", threshold_min=180.0, threshold_max=1200.0, priority="high")],
    "news_update": [QualityGate(name="video_duration", metric_type="duration", threshold_min=20.0, threshold_max=120.0, priority="high")],
    "entertainment": [QualityGate(name="video_duration", metric_type="duration", threshold_min=30.0, threshold_max=600.0, priority="medium")],
    "social_media": [QualityGate(name="video_duration", metric_type="duration", threshold_min=3.0, threshold_max=60.0, priority="high")],
    "behind_the_scenes": [QualityGate(name="video_duration", metric_type="duration", threshold_min=30.0, threshold_max=300.0, priority="medium")],
    "case_study": [QualityGate(name="video_duration", metric_type="duration", threshold_min=180.0, threshold_max=900.0, priority="high")],
    "animation": [QualityGate(name="video_duration", metric_type="duration", threshold_min=20.0, threshold_max=300.0, priority="medium")],
    "interview": [QualityGate(name="video_duration", metric_type="duration", threshold_min=120.0, threshold_max=900.0, priority="medium")],
    "music_video": [QualityGate(name="video_duration", metric_type="duration", threshold_min=120.0, threshold_max=600.0, priority="medium")],
    "zapiwala": [QualityGate(name="video_duration", metric_type="duration", threshold_min=45.0, threshold_max=120.0, priority="high")],
    "oleg": [QualityGate(name="video_duration", metric_type="duration", threshold_min=40.0, threshold_max=150.0, priority="high")],
}

class QualityAssessor:
    def __init__(self):
        self.gates = BLUEPRINT_QUALITY_GATES

    def get_gates_for_blueprint(self, blueprint_name: str) -> List[QualityGate]:
        return self.gates.get(blueprint_name.lower(), [])

    def assess_output(self, blueprint_name: str, output_data: Dict[str, Any], execution_id: str) -> Tuple[bool, List[Dict[str, Any]], str]:
        gates = self.get_gates_for_blueprint(blueprint_name)
        results = []
        all_passed = True

        for gate in gates:
            result = self._assess_gate(gate, output_data)
            results.append({
                "gate_id": f"{blueprint_name}_{gate.name}_{uuid.uuid4().hex[:8]}",
                "gate_name": gate.name,
                "passed": result["passed"],
                "metric_value": result.get("metric_value"),
                "priority": gate.priority,
                "error_message": result.get("error_message"),
                "assessment_details": result.get("details", {})
            })
            if not result["passed"] and gate.priority in ["critical", "high"]:
                all_passed = False

        critical_failed = sum(1 for r in results if not r["passed"] and r["priority"] == "critical")
        high_failed = sum(1 for r in results if not r["passed"] and r["priority"] == "high")
        passed_count = sum(1 for r in results if r["passed"])

        summary = f"Blueprint '{blueprint_name}' assessment: {passed_count}/{len(results)} gates passed. Critical failures: {critical_failed}, High failures: {high_failed}"
        return all_passed, results, summary

    def _assess_gate(self, gate: QualityGate, output_data: Dict[str, Any]) -> Dict[str, Any]:
        try:
            if gate.metric_type == "duration":
                return self._check_duration(gate, output_data)
            elif gate.metric_type == "quality_score":
                return self._check_quality_score(gate, output_data)
            elif gate.metric_type == "content_check":
                return self._check_content(gate, output_data)
            else:
                return {"passed": True, "details": {"type": "unknown"}}
        except Exception as e:
            return {"passed": False, "error_message": str(e), "details": {"exception": type(e).__name__}}

    def _check_duration(self, gate: QualityGate, output_data: Dict[str, Any]) -> Dict[str, Any]:
        duration = output_data.get("duration_seconds") or output_data.get("duration", 0)
        if not duration:
            return {"passed": False, "error_message": "No duration found", "metric_value": 0}
        passed = True
        if gate.threshold_min is not None and duration < gate.threshold_min:
            passed = False
        if gate.threshold_max is not None and duration > gate.threshold_max:
            passed = False
        return {"passed": passed, "metric_value": float(duration), "details": {"duration": duration, "min": gate.threshold_min, "max": gate.threshold_max}}

    def _check_quality_score(self, gate: QualityGate, output_data: Dict[str, Any]) -> Dict[str, Any]:
        score = output_data.get("quality_score") or output_data.get("score") or output_data.get("confidence") or 0.5
        passed = True
        if gate.threshold_min is not None and score < gate.threshold_min:
            passed = False
        return {"passed": passed, "metric_value": float(score), "details": {"score": score, "threshold": gate.threshold_min}}

    def _check_content(self, gate: QualityGate, output_data: Dict[str, Any]) -> Dict[str, Any]:
        content_count = 0
        for key in ["scenes", "steps", "features", "sections", "chapters"]:
            if key in output_data and isinstance(output_data[key], list):
                content_count = len(output_data[key])
                break
        passed = True
        if gate.threshold_min is not None and content_count < gate.threshold_min:
            passed = False
        if gate.threshold_max is not None and content_count > gate.threshold_max:
            passed = False
        return {"passed": passed, "metric_value": float(content_count), "details": {"count": content_count, "min": gate.threshold_min, "max": gate.threshold_max}}
