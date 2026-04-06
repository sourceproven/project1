"""Picture API endpoints"""
from fastapi import APIRouter, UploadFile, File, HTTPException
from pathlib import Path
import os
try:
    from models import PictureAsset, PictureAnalysis, PictureBlueprintMapping, PictureQualityAssessment
    from database import engine, SessionLocal
    from vision_ai import VisionAnalyzer, get_image_dimensions, get_file_hash
    from blueprint_matcher import BlueprintMatcher
    from blueprint_rules import get_blueprint_rules
except ImportError:
    from .models import PictureAsset, PictureAnalysis, PictureBlueprintMapping, PictureQualityAssessment
    from .database import engine, SessionLocal
    from .vision_ai import VisionAnalyzer, get_image_dimensions, get_file_hash
    from .blueprint_matcher import BlueprintMatcher
    from .blueprint_rules import get_blueprint_rules

router = APIRouter(prefix="/api/v1", tags=["pictures"])

def get_session():
    return SessionLocal()

matcher = BlueprintMatcher()
analyzer = VisionAnalyzer(api_key=os.environ.get("ANTHROPIC_API_KEY"))
UPLOAD_DIR = Path("./data/uploads")
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

@router.post("/workflows/{workflow_id}/picture-upload")
async def upload_picture(workflow_id: str, file: UploadFile = File(...)):
    session = get_session()
    file_path = UPLOAD_DIR / workflow_id / file.filename
    file_path.parent.mkdir(parents=True, exist_ok=True)
    content = await file.read()
    file_path.write_bytes(content)
    width, height = get_image_dimensions(str(file_path))
    content_hash = get_file_hash(str(file_path))
    picture = PictureAsset(workflow_id=workflow_id, file_path=str(file_path), filename=file.filename, file_size=len(content), mime_type=file.content_type, width=width, height=height, content_hash=content_hash)
    session.add(picture)
    session.commit()
    picture_id = picture.id
    session.close()
    return {"picture_id": picture_id, "filename": file.filename}

@router.get("/pictures/{picture_id}/analysis")
async def get_picture_analysis(picture_id: int):
    session = get_session()
    picture = session.query(PictureAsset).filter(PictureAsset.id == picture_id).first()
    if not picture:
        raise HTTPException(status_code=404, detail="Not found")
    analysis_data = analyzer.analyze_picture(picture.file_path)
    analysis = PictureAnalysis(picture_id=picture_id, ai_model="claude-vision", description=analysis_data.get("description", ""), primary_subject=analysis_data.get("primary_subject", ""), categories=analysis_data.get("categories", []), objects=analysis_data.get("objects", {}))
    session.add(analysis)
    session.commit()
    session.close()
    return {"picture_id": picture_id, "analysis": analysis_data}

@router.get("/pictures/{picture_id}/blueprint-fit")
async def get_blueprint_fit(picture_id: int):
    session = get_session()
    picture = session.query(PictureAsset).filter(PictureAsset.id == picture_id).first()
    if not picture:
        raise HTTPException(status_code=404)
    analysis = session.query(PictureAnalysis).filter(PictureAnalysis.picture_id == picture_id).first()
    if not analysis:
        raise HTTPException(status_code=400)
    analysis_dict = {"description": analysis.description, "primary_subject": analysis.primary_subject, "categories": analysis.categories, "objects": analysis.objects, "mood": analysis.mood, "brightness": analysis.brightness, "contrast": analysis.contrast, "sharpness": analysis.sharpness, "blur_level": analysis.blur_level, "width": picture.width, "height": picture.height}
    best = matcher.find_best_blueprints(analysis_dict, top_n=5)
    session.close()
    return {"picture_id": picture_id, "blueprints": best}

@router.post("/pictures/{picture_id}/process")
async def process_picture(picture_id: int, blueprint_id: str):
    session = get_session()
    picture = session.query(PictureAsset).filter(PictureAsset.id == picture_id).first()
    if not picture:
        raise HTTPException(status_code=404)
    rules = get_blueprint_rules(blueprint_id)
    session.close()
    return {"picture_id": picture_id, "blueprint_id": blueprint_id, "rules": rules}

@router.get("/pictures/{picture_id}/quality/{blueprint_id}")
async def assess_quality(picture_id: int, blueprint_id: str):
    session = get_session()
    picture = session.query(PictureAsset).filter(PictureAsset.id == picture_id).first()
    if not picture:
        raise HTTPException(status_code=404)
    analysis = session.query(PictureAnalysis).filter(PictureAnalysis.picture_id == picture_id).first()
    if not analysis:
        raise HTTPException(status_code=400)
    quality_score = (analysis.sharpness * 0.3 + (1 - analysis.blur_level) * 0.3 + analysis.contrast * 0.2 + min(analysis.brightness, 1.0) * 0.2)
    assessment = PictureQualityAssessment(picture_id=picture_id, blueprint_id=blueprint_id, quality_score=quality_score, meets_requirements=quality_score >= 0.7, resolution_score=min(1.0, (picture.width or 1920) / 1920), clarity_score=analysis.sharpness, composition_score=0.7, subject_match_score=0.8, color_harmony_score=analysis.contrast, ready_for_production=quality_score >= 0.7, confidence=0.85)
    session.add(assessment)
    session.commit()
    session.close()
    return {"picture_id": picture_id, "quality": round(quality_score, 3)}
