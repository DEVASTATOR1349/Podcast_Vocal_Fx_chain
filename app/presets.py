PRESETS = {
    "male_natural": {
        "label": "Мужской · Естественный",
        "description": "Нейтральный разговорный тембр без лишней окраски.",
        "highpass_hz": 65,
        "eq": [(250, -1.5, 0.8), (3200, 1.0, 0.7)],
        "compressor": {"ratio": 3.0, "target_gr_db": 3.5, "max_gr_db": 6.0},
    },
    "male_warm": {
        "label": "Мужской · Тёплый",
        "description": "Плотный голос с мягкой серединой.",
        "highpass_hz": 55,
        "eq": [(140, 1.5, 0.7), (350, -2.0, 0.9), (3800, -1.0, 1.0)],
        "compressor": {"ratio": 3.0, "target_gr_db": 4.0, "max_gr_db": 7.0},
    },
    "male_clear": {
        "label": "Мужской · Ясный",
        "description": "Выразительная речь для рекламы и вертикальных видео.",
        "highpass_hz": 75,
        "eq": [(280, -2.0, 0.9), (2800, 1.5, 0.8), (9000, 1.0, 0.6)],
        "compressor": {"ratio": 3.0, "target_gr_db": 4.5, "max_gr_db": 7.0},
    },
    "female_natural": {
        "label": "Женский · Естественный",
        "description": "Открытый естественный голос.",
        "highpass_hz": 80,
        "eq": [(300, -1.5, 0.8), (3500, 1.0, 0.7)],
        "compressor": {"ratio": 3.0, "target_gr_db": 3.5, "max_gr_db": 6.0},
    },
    "female_warm": {
        "label": "Женский · Тёплый",
        "description": "Мягкий близкий тембр с контролем резкости.",
        "highpass_hz": 75,
        "eq": [(190, 1.0, 0.7), (900, -1.0, 1.2), (4300, -1.5, 1.0)],
        "compressor": {"ratio": 2.7, "target_gr_db": 4.0, "max_gr_db": 6.0},
    },
    "female_clear": {
        "label": "Женский · Ясный",
        "description": "Чёткий воздушный тембр с аккуратными сибилянтами.",
        "highpass_hz": 90,
        "eq": [(350, -1.5, 0.9), (3200, 1.5, 0.8), (10000, 1.0, 0.6)],
        "deesser": {"low_hz": 5000, "high_hz": 9000, "max_reduction_db": 4.0},
        "compressor": {"ratio": 2.7, "target_gr_db": 4.0, "max_gr_db": 6.0},
    },
}

ENVIRONMENTS = {
    "indoor": {
        "label": "В помещении",
        "description": "Подавляет комнатный хвост, гул и постоянный фон.",
        "dereverb_strength": 0.58,
        "noise_reduction_db": 7.0,
    },
    "outdoor": {
        "label": "На улице",
        "description": "Ослабляет ветер и широкий фоновый шум без сильного de-reverb.",
        "dereverb_strength": 0.18,
        "noise_reduction_db": 9.0,
    },
}

