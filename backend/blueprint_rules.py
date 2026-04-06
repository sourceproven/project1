"""Picture Processing Rules for all 16 blueprints"""

BLUEPRINT_RULES = {
    "blueprint_01_product_hero": {
        "blueprint_name": "Product Hero Shot",
        "description": "Full-screen product showcase",
        "element_rules": {"hero_image": {"required": True, "min_width": 1920, "min_height": 1080}},
        "validation_rules": {"product_visible": True, "min_brightness": 0.3, "max_blur": 0.2},
        "transformation_rules": {"crop_mode": "center", "resize": {"width": 1920, "height": 1080}},
        "quality_threshold": 0.8
    },
    "blueprint_02_testimonial": {
        "blueprint_name": "Customer Testimonial",
        "description": "Person speaking to camera",
        "element_rules": {"person_closeup": {"required": True, "focus_area": "face"}},
        "validation_rules": {"person_visible": True, "face_clear": True, "good_lighting": True},
        "transformation_rules": {"crop_mode": "center_face", "resize": {"width": 1280, "height": 720}},
        "quality_threshold": 0.75
    },
    "blueprint_03_lifestyle": {
        "blueprint_name": "Lifestyle Scene",
        "description": "Product in natural use context",
        "element_rules": {"lifestyle_scene": {"required": True}},
        "validation_rules": {"product_visible": True, "natural_setting": True},
        "transformation_rules": {"crop_mode": "balanced", "resize": {"width": 1920, "height": 1080}},
        "quality_threshold": 0.72
    },
    "blueprint_04_comparison": {
        "blueprint_name": "Before/After Comparison",
        "description": "Side-by-side comparison",
        "element_rules": {"before_image": {"required": True}, "after_image": {"required": True}},
        "validation_rules": {"both_images_present": True, "similar_lighting": True},
        "transformation_rules": {"split_layout": True, "resize": {"width": 1920, "height": 1080}},
        "quality_threshold": 0.75
    },
    "blueprint_05_detail_shot": {
        "blueprint_name": "Product Detail Shot",
        "description": "Close-up macro photography",
        "element_rules": {"detail_image": {"required": True, "magnification": "high"}},
        "validation_rules": {"sharp_focus": True, "min_sharpness": 0.85, "max_blur": 0.1},
        "transformation_rules": {"crop_mode": "feature_centered", "resize": {"width": 1920, "height": 1080}},
        "quality_threshold": 0.85
    },
    "blueprint_06_emotional_appeal": {
        "blueprint_name": "Emotional Appeal",
        "description": "Evoke emotion with powerful imagery",
        "element_rules": {"emotional_image": {"required": True}},
        "validation_rules": {"strong_emotion": True, "high_contrast": True},
        "transformation_rules": {"crop_mode": "subject_focus", "resize": {"width": 1920, "height": 1080}},
        "quality_threshold": 0.73
    },
    "blueprint_07_infographic_support": {
        "blueprint_name": "Infographic Support",
        "description": "Supporting image for data visualization",
        "element_rules": {"context_image": {"required": True}},
        "validation_rules": {"minimal_clutter": True, "clear_subject": True},
        "transformation_rules": {"crop_mode": "clean_composition", "resize": {"width": 1920, "height": 1080}},
        "quality_threshold": 0.70
    },
    "blueprint_08_action_scene": {
        "blueprint_name": "Action/Dynamic Scene",
        "description": "Dynamic action shot",
        "element_rules": {"action_image": {"required": True, "motion_present": True}},
        "validation_rules": {"dynamic_composition": True},
        "transformation_rules": {"crop_mode": "dynamic_center", "resize": {"width": 1920, "height": 1080}},
        "quality_threshold": 0.68
    },
    "blueprint_09_luxury_aesthetic": {
        "blueprint_name": "Luxury Aesthetic",
        "description": "Premium product presentation",
        "element_rules": {"premium_image": {"required": True}},
        "validation_rules": {"high_production_value": True, "premium_styling": True},
        "transformation_rules": {"crop_mode": "balanced", "resize": {"width": 1920, "height": 1080}},
        "quality_threshold": 0.82
    },
    "blueprint_10_community": {
        "blueprint_name": "Community/Group Scene",
        "description": "Multiple people using product",
        "element_rules": {"group_image": {"required": True, "people_count": "multiple"}},
        "validation_rules": {"multiple_people": True, "positive_mood": True},
        "transformation_rules": {"crop_mode": "group_centered", "resize": {"width": 1920, "height": 1080}},
        "quality_threshold": 0.70
    },
    "blueprint_11_seasonal": {
        "blueprint_name": "Seasonal/Themed Content",
        "description": "Product in seasonal context",
        "element_rules": {"themed_image": {"required": True}},
        "validation_rules": {"theme_evident": True, "seasonal_colors": True},
        "transformation_rules": {"crop_mode": "balanced", "resize": {"width": 1920, "height": 1080}},
        "quality_threshold": 0.71
    },
    "blueprint_12_tutorial_step": {
        "blueprint_name": "Tutorial Step Image",
        "description": "Step-by-step instruction image",
        "element_rules": {"step_image": {"required": True, "clarity": "high"}},
        "validation_rules": {"clear_visibility": True, "sharp_focus": True},
        "transformation_rules": {"crop_mode": "center", "resize": {"width": 1920, "height": 1080}},
        "quality_threshold": 0.78
    },
    "blueprint_13_background_b_roll": {
        "blueprint_name": "Background/B-Roll Frame",
        "description": "Background or supporting shot",
        "element_rules": {"broll_frame": {"required": True}},
        "validation_rules": {"visual_depth": True, "good_composition": True},
        "transformation_rules": {"crop_mode": "balanced", "resize": {"width": 1920, "height": 1080}},
        "quality_threshold": 0.65
    },
    "blueprint_14_social_media": {
        "blueprint_name": "Social Media Optimized",
        "description": "Optimized for social platforms",
        "element_rules": {"social_image": {"required": True}},
        "validation_rules": {"bright_eye_catching": True},
        "transformation_rules": {"crop_mode": "center", "resize": {"width": 1080, "height": 1080}},
        "quality_threshold": 0.70
    },
    "blueprint_15_thumbnail": {
        "blueprint_name": "Video Thumbnail",
        "description": "Compelling thumbnail image",
        "element_rules": {"thumbnail": {"required": True, "eye_catching": True}},
        "validation_rules": {"high_contrast": True, "clear_subject": True},
        "transformation_rules": {"crop_mode": "subject_focused", "resize": {"width": 1280, "height": 720}},
        "quality_threshold": 0.76
    },
    "blueprint_16_banner_header": {
        "blueprint_name": "Banner/Header Image",
        "description": "Wide banner for website header",
        "element_rules": {"banner": {"required": True}},
        "validation_rules": {"balanced_composition": True},
        "transformation_rules": {"crop_mode": "balanced", "resize": {"width": 1920, "height": 400}},
        "quality_threshold": 0.69
    }
}

def get_blueprint_rules(blueprint_id: str) -> dict:
    return BLUEPRINT_RULES.get(blueprint_id, {})

def get_all_blueprint_ids() -> list:
    return list(BLUEPRINT_RULES.keys())
