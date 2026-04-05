"""Vision AI integration for picture analysis using Claude Vision"""

import base64
import json
from pathlib import Path
from typing import Optional, Dict, Any, List
import hashlib
from PIL import Image
import io

try:
    from anthropic import Anthropic
    ANTHROPIC_AVAILABLE = True
except ImportError:
    ANTHROPIC_AVAILABLE = False


def encode_image_to_base64(image_path: str) -> str:
    """Encode image file to base64 string"""
    with open(image_path, "rb") as image_file:
        return base64.standard_b64encode(image_file.read()).decode("utf-8")


def get_image_mime_type(image_path: str) -> str:
    """Detect MIME type from image file"""
    ext = Path(image_path).suffix.lower()
    mime_types = {
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
        ".gif": "image/gif",
        ".webp": "image/webp"
    }
    return mime_types.get(ext, "image/jpeg")


def get_image_dimensions(image_path: str) -> tuple:
    """Get image width and height"""
    try:
        with Image.open(image_path) as img:
            return img.width, img.height
    except Exception as e:
        return None, None


def get_file_hash(image_path: str) -> str:
    """Generate hash of image file for deduplication"""
    hasher = hashlib.sha256()
    with open(image_path, "rb") as f:
        buf = f.read(65536)
        while len(buf) > 0:
            hasher.update(buf)
            buf = f.read(65536)
    return hasher.hexdigest()


class VisionAnalyzer:
    """Analyzes images using Claude Vision AI"""

    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key
        self.client = None
        if ANTHROPIC_AVAILABLE and api_key:
            self.client = Anthropic(api_key=api_key)

    def analyze_picture(self, image_path: str, context: Optional[str] = None) -> Dict[str, Any]:
        """Analyze a picture and return comprehensive analysis"""
        if not self.client:
            return self._mock_analysis(image_path, context)

        try:
            image_data = encode_image_to_base64(image_path)
            mime_type = get_image_mime_type(image_path)
            width, height = get_image_dimensions(image_path)

            prompt = self._build_analysis_prompt(context)

            response = self.client.messages.create(
                model="claude-3-5-sonnet-20241022",
                max_tokens=2000,
                messages=[
                    {
                        "role": "user",
                        "content": [
                            {
                                "type": "image",
                                "source": {
                                    "type": "base64",
                                    "media_type": mime_type,
                                    "data": image_data,
                                },
                            },
                            {
                                "type": "text",
                                "text": prompt
                            }
                        ],
                    }
                ],
            )

            analysis_text = response.content[0].text
            return self._parse_analysis_response(analysis_text, image_path, width, height)

        except Exception as e:
            return self._error_analysis(str(e), image_path)

    def _build_analysis_prompt(self, context: Optional[str] = None) -> str:
        """Build prompt for image analysis"""
        base_prompt = """Analyze this image comprehensively and provide detailed JSON output with the following structure:
{
    "description": "detailed description of the image",
    "primary_subject": "main subject (product/person/scene/etc)",
    "categories": ["list", "of", "categories"],
    "text_content": "any text visible in image",
    "objects": {"object_name": count},
    "colors": ["#hexcolor1", "#hexcolor2", "#hexcolor3"],
    "composition": {"balance": "score", "depth": "assessment", "focus_area": "description"},
    "mood": "professional/casual/energetic/etc",
    "sentiment": "positive/neutral/negative",
    "brightness": 0.0-1.0,
    "contrast": 0.0-1.0,
    "sharpness": 0.0-1.0,
    "blur_level": 0.0-1.0
}

Provide ONLY the JSON output, no other text."""

        if context:
            base_prompt += f"\n\nContext: {context}"

        return base_prompt

    def _parse_analysis_response(self, response: str, image_path: str, width: int, height: int) -> Dict[str, Any]:
        """Parse AI response into analysis dict"""
        try:
            analysis = json.loads(response)
        except json.JSONDecodeError:
            analysis = self._extract_json_from_text(response)

        return {
            "description": analysis.get("description", ""),
            "primary_subject": analysis.get("primary_subject", "unknown"),
            "categories": analysis.get("categories", []),
            "text_content": analysis.get("text_content", ""),
            "objects": analysis.get("objects", {}),
            "colors": analysis.get("colors", []),
            "composition": analysis.get("composition", {}),
            "mood": analysis.get("mood", "neutral"),
            "sentiment": analysis.get("sentiment", "neutral"),
            "brightness": float(analysis.get("brightness", 0.5)),
            "contrast": float(analysis.get("contrast", 0.5)),
            "sharpness": float(analysis.get("sharpness", 0.7)),
            "blur_level": float(analysis.get("blur_level", 0.2)),
            "width": width,
            "height": height,
            "ai_model": "claude-3-5-sonnet"
        }

    def _extract_json_from_text(self, text: str) -> Dict[str, Any]:
        """Extract JSON from response text"""
        try:
            start = text.find("{")
            end = text.rfind("}") + 1
            if start >= 0 and end > start:
                return json.loads(text[start:end])
        except:
            pass
        return {}

    def _mock_analysis(self, image_path: str, context: Optional[str] = None) -> Dict[str, Any]:
        """Return mock analysis when AI not available"""
        width, height = get_image_dimensions(image_path)
        return {
            "description": "Mock analysis (no AI available)",
            "primary_subject": "product",
            "categories": ["mock", "analysis"],
            "text_content": "",
            "objects": {"product": 1},
            "colors": ["#FF5733", "#33FF57"],
            "composition": {"balance": "good", "depth": "moderate"},
            "mood": "professional",
            "sentiment": "positive",
            "brightness": 0.6,
            "contrast": 0.7,
            "sharpness": 0.8,
            "blur_level": 0.1,
            "width": width,
            "height": height,
            "ai_model": "mock"
        }

    def _error_analysis(self, error: str, image_path: str) -> Dict[str, Any]:
        """Return error analysis"""
        width, height = get_image_dimensions(image_path)
        return {
            "description": f"Error during analysis: {error}",
            "primary_subject": "unknown",
            "categories": [],
            "text_content": "",
            "objects": {},
            "colors": [],
            "composition": {},
            "mood": "unknown",
            "sentiment": "unknown",
            "brightness": 0.5,
            "contrast": 0.5,
            "sharpness": 0.5,
            "blur_level": 0.5,
            "width": width,
            "height": height,
            "ai_model": "error"
        }
