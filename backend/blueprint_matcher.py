"""Blueprint compatibility matching algorithm"""

from typing import Dict, List, Any
try:
    from blueprint_rules import BLUEPRINT_RULES, get_all_blueprint_ids
except ImportError:
    from .blueprint_rules import BLUEPRINT_RULES, get_all_blueprint_ids


class BlueprintMatcher:
    """Matches pictures to compatible blueprints"""

    def __init__(self):
        self.blueprints = BLUEPRINT_RULES
        self.weights = {
            "subject_match": 0.25,
            "quality": 0.20,
            "composition": 0.20,
            "technical": 0.15,
            "mood_sentiment": 0.10,
            "resolution": 0.10
        }

    def calculate_compatibility(self, analysis: Dict[str, Any], blueprint_id: str) -> Dict[str, Any]:
        """Calculate compatibility score between picture analysis and blueprint"""
        blueprint = self.blueprints.get(blueprint_id, {})
        if not blueprint:
            return {"error": "Blueprint not found"}

        scores = {
            "subject_match_score": self._score_subject_match(analysis, blueprint),
            "quality_score": self._score_quality(analysis, blueprint),
            "composition_score": self._score_composition(analysis, blueprint),
            "technical_score": self._score_technical(analysis, blueprint),
            "mood_sentiment_score": self._score_mood_sentiment(analysis, blueprint),
            "resolution_score": self._score_resolution(analysis, blueprint)
        }

        overall = (
            scores["subject_match_score"] * self.weights["subject_match"] +
            scores["quality_score"] * self.weights["quality"] +
            scores["composition_score"] * self.weights["composition"] +
            scores["technical_score"] * self.weights["technical"] +
            scores["mood_sentiment_score"] * self.weights["mood_sentiment"] +
            scores["resolution_score"] * self.weights["resolution"]
        )

        return {
            "overall_score": round(overall, 3),
            "element_scores": scores,
            "is_recommended": overall >= 0.65,
            "recommendation_reason": self._generate_recommendation(overall, scores, blueprint)
        }

    def _score_subject_match(self, analysis: Dict[str, Any], blueprint: Dict[str, Any]) -> float:
        """Score how well the subject matches blueprint requirements"""
        primary_subject = analysis.get("primary_subject", "unknown").lower()
        objects = analysis.get("objects", {})

        score = 0.5
        
        if "product" in blueprint.get("blueprint_name", "").lower():
            if "product" in objects or primary_subject == "product":
                score = 0.95
        elif "testimonial" in blueprint.get("blueprint_name", "").lower():
            if "person" in objects or primary_subject == "person":
                score = 0.95
        elif "group" in blueprint.get("blueprint_name", "").lower():
            people_count = objects.get("person", 0)
            if people_count and people_count >= 2:
                score = 0.95

        return min(1.0, max(0.0, score))

    def _score_quality(self, analysis: Dict[str, Any], blueprint: Dict[str, Any]) -> float:
        """Score overall quality metrics"""
        sharpness = analysis.get("sharpness", 0.5)
        blur = analysis.get("blur_level", 0.5)
        brightness = analysis.get("brightness", 0.5)

        quality_score = (sharpness * 0.5 + (1 - blur) * 0.3 + min(brightness, 1.0) * 0.2)
        
        validation_rules = blueprint.get("validation_rules", {})
        if validation_rules.get("sharp_focus"):
            quality_score *= (sharpness if sharpness > 0.7 else 0.6)
        
        return min(1.0, max(0.0, quality_score))

    def _score_composition(self, analysis: Dict[str, Any], blueprint: Dict[str, Any]) -> float:
        """Score composition fit to blueprint"""
        composition = analysis.get("composition", {})
        balance = composition.get("balance", "fair")

        score = 0.6

        if balance in ["excellent", "good", "balanced"]:
            score += 0.3
        elif balance in ["fair", "moderate"]:
            score += 0.15
        
        return min(1.0, max(0.0, score))

    def _score_technical(self, analysis: Dict[str, Any], blueprint: Dict[str, Any]) -> float:
        """Score technical metrics"""
        contrast = analysis.get("contrast", 0.5)
        brightness = analysis.get("brightness", 0.5)
        
        score = 0.5
        
        if contrast > 0.6:
            score += 0.3
        
        if 0.3 <= brightness <= 0.9:
            score += 0.2
        
        return min(1.0, max(0.0, score))

    def _score_mood_sentiment(self, analysis: Dict[str, Any], blueprint: Dict[str, Any]) -> float:
        """Score mood and sentiment fit"""
        mood = analysis.get("mood", "neutral").lower()
        sentiment = analysis.get("sentiment", "neutral").lower()
        
        blueprint_name = blueprint.get("blueprint_name", "").lower()
        
        score = 0.5

        if "emotional" in blueprint_name:
            if sentiment in ["positive", "inspiring"]:
                score = 0.95
        elif "luxury" in blueprint_name:
            if mood in ["professional", "sophisticated"]:
                score = 0.90
        
        return min(1.0, max(0.0, score))

    def _score_resolution(self, analysis: Dict[str, Any], blueprint: Dict[str, Any]) -> float:
        """Score resolution fit"""
        width = analysis.get("width", 0)
        height = analysis.get("height", 0)
        
        if not width or not height:
            return 0.5

        return min(1.0, (width + height) / 3000)

    def _generate_recommendation(self, overall: float, scores: Dict[str, float], blueprint: Dict[str, Any]) -> str:
        """Generate recommendation"""
        if overall >= 0.85:
            return "Excellent fit"
        elif overall >= 0.70:
            return "Good fit"
        elif overall >= 0.55:
            return "Moderate fit"
        else:
            return "Weak fit"

    def find_best_blueprints(self, analysis: Dict[str, Any], top_n: int = 5) -> List[Dict[str, Any]]:
        """Find top N best matching blueprints"""
        results = []
        
        for blueprint_id in get_all_blueprint_ids():
            compatibility = self.calculate_compatibility(analysis, blueprint_id)
            results.append({
                "blueprint_id": blueprint_id,
                "blueprint_name": self.blueprints[blueprint_id].get("blueprint_name", blueprint_id),
                **compatibility
            })

        results.sort(key=lambda x: x.get("overall_score", 0), reverse=True)
        return results[:top_n]
