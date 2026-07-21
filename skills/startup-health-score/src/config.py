"""Threshold configuration for startup health scoring."""

from __future__ import annotations


MODEL_VERSION = "startup-health-score-v3"

STARTUP_HEALTH_SCORE_CONFIG = {
    "modelVersion": MODEL_VERSION,
    "weights": {
        "startupRate": 40,
        "penetration": 35,
        "stability": 25,
    },
    "subWeights": {
        "activation": 25,
        "activeAccount": 15,
        "activeApp": 20,
        "deepAppValue": 15,
        "productionSuccess": 15,
        "runtimeVolatility": 10,
    },
    "thresholds": {
        "activationRate": [
            {"min": 0.8, "score": 25},
            {"min": 0.6, "score": 20},
            {"min": 0.4, "score": 15},
            {"min": 0.2, "score": 8},
            {"min": 0, "score": 0},
        ],
        "activeAccountRate": [
            {"min": 0.7, "score": 15},
            {"min": 0.5, "score": 12},
            {"min": 0.3, "score": 8},
            {"min": 0.1, "score": 4},
            {"min": 0, "score": 0},
        ],
        "activeAppRate": [
            {"min": 0.7, "score": 20},
            {"min": 0.5, "score": 16},
            {"min": 0.3, "score": 10},
            {"min": 0.1, "score": 5},
            {"min": 0, "score": 0},
        ],
        "valueIndexVI": [
            {"min": 8, "score": 15},
            {"min": 5, "score": 12},
            {"min": 3, "score": 8},
            {"min": 1.5, "score": 4},
            {"min": 0, "score": 0},
        ],
        "productionSuccessRate": [
            {"min": 0.95, "score": 15},
            {"min": 0.9, "score": 12},
            {"min": 0.8, "score": 8},
            {"min": 0.7, "score": 4},
            {"min": 0, "score": 0},
        ],
        "runtimeVolatility": [
            {"max": 0.3, "score": 10},
            {"max": 0.6, "score": 8},
            {"max": 1.0, "score": 5},
            {"max": 1.5, "score": 2},
            {"max": float("inf"), "score": 0},
        ],
    },
    "healthLevels": [
        {"min": 80, "level": "健康"},
        {"min": 60, "level": "合格"},
        {"min": 0, "level": "预警"},
    ],
}
