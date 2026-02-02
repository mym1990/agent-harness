"""
Agent Harness - Tools for managing long-running AI agent sessions.

Based on patterns from Anthropic's "Effective Harnesses for Long-Running Agents"
"""

from features import FeatureManager
from progress import ProgressTracker
from session import SessionManager

__version__ = "0.1.0"
__all__ = ["FeatureManager", "ProgressTracker", "SessionManager"]
