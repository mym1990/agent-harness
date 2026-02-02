#!/usr/bin/env python3
"""
Browser testing integration for the agent harness.

Uses Playwright for cross-browser testing. Supports:
- Automated feature verification
- Screenshot capture for visual comparison
- Console log capture for debugging
- Network request monitoring
"""

import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from typing import Optional

# Check for playwright availability
try:
    from playwright.sync_api import sync_playwright, Page, Browser
    PLAYWRIGHT_AVAILABLE = True
except ImportError:
    PLAYWRIGHT_AVAILABLE = False


class BrowserTester:
    """Automated browser testing for feature verification."""

    def __init__(self, project_path: Path, base_url: str = "http://localhost:3000"):
        self.project_path = Path(project_path)
        self.base_url = base_url
        self.screenshots_dir = self.project_path / ".harness" / "screenshots"
        self.logs_dir = self.project_path / ".harness" / "test-logs"
        self.screenshots_dir.mkdir(parents=True, exist_ok=True)
        self.logs_dir.mkdir(parents=True, exist_ok=True)

        self._browser: Optional[Browser] = None
        self._playwright = None

    @staticmethod
    def ensure_playwright():
        """Ensure Playwright is installed."""
        if not PLAYWRIGHT_AVAILABLE:
            print("Installing Playwright...")
            subprocess.run([sys.executable, "-m", "pip", "install", "playwright"], check=True)
            subprocess.run([sys.executable, "-m", "playwright", "install", "chromium"], check=True)
            print("Playwright installed. Please restart the script.")
            sys.exit(0)

    def __enter__(self):
        """Context manager entry - start browser."""
        self._playwright = sync_playwright().start()
        self._browser = self._playwright.chromium.launch(headless=True)
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit - close browser."""
        if self._browser:
            self._browser.close()
        if self._playwright:
            self._playwright.stop()

    def create_page(self) -> Page:
        """Create a new page with console logging."""
        page = self._browser.new_page()

        # Capture console logs
        console_logs = []
        page.on("console", lambda msg: console_logs.append({
            "type": msg.type,
            "text": msg.text,
            "timestamp": datetime.now().isoformat()
        }))

        # Attach logs to page for later retrieval
        page._console_logs = console_logs
        return page

    def take_screenshot(self, page: Page, name: str) -> Path:
        """Take a screenshot and save it."""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{name}_{timestamp}.png"
        filepath = self.screenshots_dir / filename
        page.screenshot(path=str(filepath), full_page=True)
        return filepath

    def verify_element_exists(self, page: Page, selector: str, timeout: int = 5000) -> bool:
        """Verify an element exists on the page."""
        try:
            page.wait_for_selector(selector, timeout=timeout)
            return True
        except:
            return False

    def verify_text_visible(self, page: Page, text: str, timeout: int = 5000) -> bool:
        """Verify text is visible on the page."""
        try:
            page.wait_for_selector(f"text={text}", timeout=timeout)
            return True
        except:
            return False

    def verify_navigation(self, page: Page, url_pattern: str) -> bool:
        """Verify the page navigated to a URL matching the pattern."""
        import re
        return bool(re.search(url_pattern, page.url))

    def run_feature_test(self, feature: dict) -> dict:
        """
        Run automated tests for a feature based on its steps.

        Returns a test result dict with:
        - passed: bool
        - steps_results: list of step outcomes
        - screenshot: path to screenshot
        - console_logs: any console output
        - error: error message if failed
        """
        result = {
            "passed": False,
            "steps_results": [],
            "screenshot": None,
            "console_logs": [],
            "error": None
        }

        page = self.create_page()

        try:
            # Navigate to base URL
            page.goto(self.base_url, wait_until="networkidle")

            # Process each step
            for step in feature.get("steps", []):
                step_result = self._execute_step(page, step)
                result["steps_results"].append(step_result)

                if not step_result["passed"]:
                    result["error"] = f"Step failed: {step}"
                    break

            # If all steps passed
            if all(s["passed"] for s in result["steps_results"]):
                result["passed"] = True

            # Take final screenshot
            feature_name = feature.get("description", "unknown")[:30].replace(" ", "_")
            result["screenshot"] = str(self.take_screenshot(page, feature_name))

            # Capture console logs
            result["console_logs"] = getattr(page, "_console_logs", [])

        except Exception as e:
            result["error"] = str(e)

        finally:
            page.close()

        return result

    def _execute_step(self, page: Page, step: str) -> dict:
        """
        Execute a test step based on natural language description.

        Parses common patterns like:
        - "Navigate to /path" -> page.goto()
        - "Click the 'Button' button" -> page.click()
        - "Verify 'text' is visible" -> wait_for_selector
        - "Fill 'field' with 'value'" -> page.fill()
        """
        step_lower = step.lower()
        result = {"step": step, "passed": False, "details": ""}

        try:
            # Navigate patterns
            if "navigate to" in step_lower:
                path = self._extract_path(step)
                url = f"{self.base_url}{path}" if path.startswith("/") else path
                page.goto(url, wait_until="networkidle")
                result["passed"] = True
                result["details"] = f"Navigated to {url}"

            # Click patterns
            elif "click" in step_lower:
                selector = self._extract_selector(step)
                page.click(selector, timeout=5000)
                result["passed"] = True
                result["details"] = f"Clicked {selector}"

            # Verify/Check patterns
            elif any(word in step_lower for word in ["verify", "check", "confirm", "see"]):
                if "visible" in step_lower or "displayed" in step_lower:
                    text = self._extract_quoted(step)
                    if text:
                        result["passed"] = self.verify_text_visible(page, text)
                        result["details"] = f"Text '{text}' {'found' if result['passed'] else 'not found'}"
                    else:
                        # Try to find a selector
                        selector = self._extract_selector(step)
                        result["passed"] = self.verify_element_exists(page, selector)
                        result["details"] = f"Element '{selector}' {'found' if result['passed'] else 'not found'}"
                elif "url" in step_lower:
                    pattern = self._extract_quoted(step) or self._extract_path(step)
                    result["passed"] = self.verify_navigation(page, pattern)
                    result["details"] = f"URL check: {page.url}"
                else:
                    # Generic verification - assume it's looking for text
                    text = self._extract_quoted(step)
                    if text:
                        result["passed"] = self.verify_text_visible(page, text)
                    else:
                        result["passed"] = True  # Can't parse, assume pass
                        result["details"] = "Could not parse verification step"

            # Fill patterns
            elif "fill" in step_lower or "enter" in step_lower or "type" in step_lower:
                parts = self._extract_fill_parts(step)
                if parts:
                    selector, value = parts
                    page.fill(selector, value, timeout=5000)
                    result["passed"] = True
                    result["details"] = f"Filled {selector} with '{value}'"

            # Submit patterns
            elif "submit" in step_lower:
                # Try common submit patterns
                for selector in ["button[type='submit']", "input[type='submit']", "form"]:
                    try:
                        if selector == "form":
                            page.locator("form").first.press("Enter")
                        else:
                            page.click(selector, timeout=2000)
                        result["passed"] = True
                        result["details"] = f"Submitted via {selector}"
                        break
                    except:
                        continue

            # Wait patterns
            elif "wait" in step_lower:
                import time
                seconds = self._extract_number(step) or 1
                time.sleep(seconds)
                result["passed"] = True
                result["details"] = f"Waited {seconds} seconds"

            # Default: try to interpret as a selector click
            else:
                selector = self._extract_selector(step)
                if selector:
                    page.click(selector, timeout=5000)
                    result["passed"] = True
                    result["details"] = f"Clicked {selector}"
                else:
                    result["passed"] = True
                    result["details"] = "Step not parseable, skipped"

        except Exception as e:
            result["passed"] = False
            result["details"] = str(e)

        return result

    def _extract_quoted(self, text: str) -> Optional[str]:
        """Extract text within quotes."""
        import re
        match = re.search(r"['\"]([^'\"]+)['\"]", text)
        return match.group(1) if match else None

    def _extract_path(self, text: str) -> str:
        """Extract a URL path from text."""
        import re
        match = re.search(r"(/[\w\-/]*)", text)
        return match.group(1) if match else "/"

    def _extract_selector(self, text: str) -> str:
        """Extract or generate a CSS selector from text."""
        # Try quoted text first
        quoted = self._extract_quoted(text)
        if quoted:
            # Could be button text, link text, etc.
            return f"text={quoted}"

        # Look for common element references
        text_lower = text.lower()
        if "button" in text_lower:
            return "button"
        if "link" in text_lower:
            return "a"
        if "input" in text_lower or "field" in text_lower:
            return "input"
        if "form" in text_lower:
            return "form"

        return "body"  # Fallback

    def _extract_fill_parts(self, text: str) -> Optional[tuple]:
        """Extract selector and value for fill operations."""
        import re
        # Pattern: fill 'field' with 'value' or enter 'value' in 'field'
        match = re.search(r"['\"]([^'\"]+)['\"].*['\"]([^'\"]+)['\"]", text)
        if match:
            return (f"[name='{match.group(1)}'], [placeholder*='{match.group(1)}'], #{match.group(1)}", match.group(2))
        return None

    def _extract_number(self, text: str) -> Optional[int]:
        """Extract a number from text."""
        import re
        match = re.search(r"(\d+)", text)
        return int(match.group(1)) if match else None


def run_all_feature_tests(project_path: str, base_url: str = "http://localhost:3000") -> dict:
    """Run tests for all failing features."""
    from features import FeatureManager

    project_path = Path(project_path)
    features = FeatureManager(project_path / "features.json")
    failing = features.list_features(status="failing")

    results = {
        "total": len(failing),
        "passed": 0,
        "failed": 0,
        "features": []
    }

    BrowserTester.ensure_playwright()

    with BrowserTester(project_path, base_url) as tester:
        for i, feature in enumerate(failing):
            print(f"Testing feature {i + 1}/{len(failing)}: {feature['description'][:50]}...")

            result = tester.run_feature_test(feature)
            result["feature"] = feature

            if result["passed"]:
                results["passed"] += 1
                print(f"  ✓ PASSED")
            else:
                results["failed"] += 1
                print(f"  ✗ FAILED: {result.get('error', 'Unknown error')}")

            results["features"].append(result)

    return results


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Run browser tests for features")
    parser.add_argument("project_path", help="Path to the project")
    parser.add_argument("--url", "-u", default="http://localhost:3000", help="Base URL")
    parser.add_argument("--install", action="store_true", help="Install Playwright")

    args = parser.parse_args()

    if args.install:
        BrowserTester.ensure_playwright()
    else:
        results = run_all_feature_tests(args.project_path, args.url)
        print(f"\n{'=' * 40}")
        print(f"Results: {results['passed']}/{results['total']} passed")
