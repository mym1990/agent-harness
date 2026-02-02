#!/usr/bin/env python3
"""
Feature list management for the agent harness.

Features are stored in JSON format with the following structure:
{
    "category": "functional|ui|integration|performance",
    "description": "What the feature does",
    "steps": ["Step 1", "Step 2", ...],
    "passes": false,
    "priority": 1  // optional, lower = higher priority
}

The JSON format is intentionally used because models are less likely to
inappropriately modify structured data compared to free-form text.
"""

import json
from pathlib import Path
from typing import Optional


class FeatureManager:
    """Manages the feature list for a project."""

    def __init__(self, features_path: Path):
        self.path = Path(features_path)
        self._features = None

    def _load(self) -> list:
        """Load features from file."""
        if self._features is not None:
            return self._features

        if not self.path.exists():
            self._features = []
            return self._features

        with open(self.path, "r", encoding="utf-8") as f:
            data = json.load(f)

        # Handle both list format and dict with "features" key
        if isinstance(data, list):
            self._features = data
        else:
            self._features = data.get("features", [])

        return self._features

    def _save(self):
        """Save features to file."""
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump(self._features, f, indent=2)

    def list_features(self, status: str = "all") -> list:
        """List features, optionally filtered by status."""
        features = self._load()

        if status == "passing":
            return [f for f in features if f.get("passes", False)]
        elif status == "failing":
            return [f for f in features if not f.get("passes", False)]
        else:
            return features

    def add_feature(
        self,
        description: str,
        category: str = "functional",
        steps: Optional[list] = None,
        priority: Optional[int] = None
    ) -> int:
        """Add a new feature to the list. Returns the feature index."""
        features = self._load()

        feature = {
            "category": category,
            "description": description,
            "passes": False
        }

        if steps:
            feature["steps"] = steps
        if priority is not None:
            feature["priority"] = priority

        features.append(feature)
        self._save()

        return len(features) - 1

    def mark_passing(self, index: int):
        """Mark a feature as passing."""
        features = self._load()
        if 0 <= index < len(features):
            features[index]["passes"] = True
            self._save()
        else:
            raise IndexError(f"Feature index {index} out of range")

    def mark_failing(self, index: int):
        """Mark a feature as failing."""
        features = self._load()
        if 0 <= index < len(features):
            features[index]["passes"] = False
            self._save()
        else:
            raise IndexError(f"Feature index {index} out of range")

    def get_next_feature(self) -> Optional[dict]:
        """Get the next feature to work on (highest priority failing feature)."""
        features = self._load()
        failing = [
            {**f, "index": i}
            for i, f in enumerate(features)
            if not f.get("passes", False)
        ]

        if not failing:
            return None

        # Sort by priority (lower = higher priority), then by index
        failing.sort(key=lambda f: (f.get("priority", 999), f["index"]))
        return failing[0]

    def get_progress(self) -> dict:
        """Get feature completion progress."""
        features = self._load()
        total = len(features)
        passing = sum(1 for f in features if f.get("passes", False))

        return {
            "total": total,
            "passing": passing,
            "failing": total - passing,
            "percent": (passing / total * 100) if total > 0 else 0
        }

    def create_initial_list(self, features: list):
        """Create an initial feature list from a list of feature dicts."""
        self._features = features
        self._save()


def create_sample_features() -> list:
    """Create a sample feature list for a web application."""
    return [
        {
            "category": "functional",
            "description": "User can load the application homepage",
            "steps": [
                "Navigate to the root URL",
                "Verify the page loads without errors",
                "Verify key UI elements are visible"
            ],
            "passes": False,
            "priority": 1
        },
        {
            "category": "functional",
            "description": "User can navigate between pages",
            "steps": [
                "Click on navigation links",
                "Verify URL changes appropriately",
                "Verify correct content is displayed"
            ],
            "passes": False,
            "priority": 2
        },
        {
            "category": "ui",
            "description": "Application displays correctly on mobile devices",
            "steps": [
                "Load app in mobile viewport",
                "Verify responsive layout adjusts properly",
                "Verify touch interactions work"
            ],
            "passes": False,
            "priority": 3
        },
        {
            "category": "functional",
            "description": "User can submit forms",
            "steps": [
                "Navigate to a form page",
                "Fill in required fields",
                "Submit the form",
                "Verify success feedback is shown"
            ],
            "passes": False,
            "priority": 2
        },
        {
            "category": "integration",
            "description": "Application connects to backend API",
            "steps": [
                "Trigger an action that requires API call",
                "Verify data is fetched/sent correctly",
                "Verify UI updates with response"
            ],
            "passes": False,
            "priority": 1
        }
    ]
