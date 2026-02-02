#!/usr/bin/env python3
"""
Progress tracking for the agent harness.

The progress file (claude-progress.txt) maintains a logged record of agent activities
across sessions. This helps new sessions understand what was done previously and
provides continuity across context windows.

Format:
[YYYY-MM-DD HH:MM:SS] [CATEGORY] Message

Categories:
- session_start: Beginning of a new coding session
- session_end: End of a coding session
- feature: Working on a specific feature
- progress: General progress update
- issue: Problem encountered
- decision: Architectural or design decision made
- todo: Task to be done later
"""

from datetime import datetime
from pathlib import Path
from typing import Optional
import re


class ProgressTracker:
    """Tracks progress across agent sessions."""

    CATEGORIES = [
        "session_start",
        "session_end",
        "feature",
        "progress",
        "issue",
        "decision",
        "todo"
    ]

    def __init__(self, progress_path: Path):
        self.path = Path(progress_path)

    def _ensure_file(self):
        """Ensure the progress file exists."""
        if not self.path.exists():
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.touch()

    def log(self, message: str, category: str = "progress"):
        """Log a progress entry."""
        self._ensure_file()

        if category not in self.CATEGORIES:
            category = "progress"

        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        entry = f"[{timestamp}] [{category}] {message}\n"

        with open(self.path, "a", encoding="utf-8") as f:
            f.write(entry)

    def log_session_start(self, session_id: str):
        """Log the start of a new session."""
        self.log(f"Session {session_id} started", category="session_start")

    def log_session_end(self, session_id: str, summary: str = ""):
        """Log the end of a session."""
        msg = f"Session {session_id} ended"
        if summary:
            msg += f" - {summary}"
        self.log(msg, category="session_end")

    def log_feature_start(self, feature_index: int, description: str):
        """Log starting work on a feature."""
        self.log(f"Started feature [{feature_index}]: {description}", category="feature")

    def log_feature_complete(self, feature_index: int, description: str):
        """Log completing a feature."""
        self.log(f"Completed feature [{feature_index}]: {description}", category="feature")

    def log_issue(self, issue: str):
        """Log an issue encountered."""
        self.log(issue, category="issue")

    def log_decision(self, decision: str):
        """Log an architectural or design decision."""
        self.log(decision, category="decision")

    def log_todo(self, todo: str):
        """Log a task to be done later."""
        self.log(todo, category="todo")

    def get_recent(self, count: int = 20) -> list:
        """Get recent progress entries."""
        self._ensure_file()

        entries = []
        pattern = r'\[(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})\] \[(\w+)\] (.+)'

        with open(self.path, "r", encoding="utf-8") as f:
            lines = f.readlines()

        for line in lines[-count:]:
            match = re.match(pattern, line.strip())
            if match:
                entries.append({
                    "timestamp": match.group(1),
                    "category": match.group(2),
                    "message": match.group(3)
                })

        return entries

    def get_all(self) -> list:
        """Get all progress entries."""
        self._ensure_file()

        entries = []
        pattern = r'\[(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})\] \[(\w+)\] (.+)'

        with open(self.path, "r", encoding="utf-8") as f:
            for line in f:
                match = re.match(pattern, line.strip())
                if match:
                    entries.append({
                        "timestamp": match.group(1),
                        "category": match.group(2),
                        "message": match.group(3)
                    })

        return entries

    def get_summary(self) -> str:
        """Generate a summary of progress for context recovery."""
        entries = self.get_all()

        if not entries:
            return "No progress entries found."

        # Count by category
        category_counts = {}
        for entry in entries:
            cat = entry["category"]
            category_counts[cat] = category_counts.get(cat, 0) + 1

        # Get sessions
        sessions = [e for e in entries if e["category"] == "session_start"]

        # Get recent decisions
        decisions = [e for e in entries if e["category"] == "decision"][-5:]

        # Get open todos
        todos = [e for e in entries if e["category"] == "todo"]

        # Get recent issues
        issues = [e for e in entries if e["category"] == "issue"][-5:]

        summary_parts = [
            "=== PROGRESS SUMMARY ===",
            f"\nTotal entries: {len(entries)}",
            f"Sessions: {len(sessions)}",
        ]

        if decisions:
            summary_parts.append("\nRecent decisions:")
            for d in decisions:
                summary_parts.append(f"  - {d['message']}")

        if todos:
            summary_parts.append("\nOpen TODOs:")
            for t in todos:
                summary_parts.append(f"  - {t['message']}")

        if issues:
            summary_parts.append("\nRecent issues:")
            for i in issues:
                summary_parts.append(f"  - {i['message']}")

        # Get last few entries
        summary_parts.append("\nLast 10 entries:")
        for e in entries[-10:]:
            summary_parts.append(f"  [{e['category']}] {e['message'][:60]}")

        return "\n".join(summary_parts)

    def get_context_for_agent(self) -> str:
        """Generate context suitable for injecting into an agent prompt."""
        entries = self.get_recent(50)

        if not entries:
            return "No previous progress recorded."

        lines = ["Previous session progress:"]
        for e in entries:
            lines.append(f"[{e['timestamp']}] [{e['category']}] {e['message']}")

        return "\n".join(lines)
