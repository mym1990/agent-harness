#!/usr/bin/env python3
"""
Prompt generator for injecting harness context into agent prompts.

This module helps generate system prompts or context blocks that can be
injected into AI agent prompts to provide them with project context.
"""

from pathlib import Path
from session import SessionManager


def generate_system_prompt(project_path: str) -> str:
    """Generate a complete system prompt for an agent session."""
    session = SessionManager(Path(project_path))
    return session.generate_agent_prompt()


def generate_initializer_prompt(project_path: str, project_name: str) -> str:
    """Generate a prompt for the initializer agent."""
    return f"""You are an Initializer Agent responsible for setting up a new project.

## Project Details
- Name: {project_name}
- Path: {project_path}

## Your Tasks

1. **Create the project structure**
   - Set up appropriate directories (src/, tests/, etc.)
   - Initialize package management (package.json or requirements.txt)

2. **Define the feature list**
   - Create a comprehensive features.json with all planned features
   - Mark all features as "passes": false initially
   - Include clear descriptions and test steps for each feature

3. **Set up the development environment**
   - Configure init.sh to properly start the dev server
   - Add any necessary configuration files

4. **Make the initial commit**
   - Stage all files
   - Commit with message: "Initialize project structure"

## Feature List Guidelines

When creating features.json, follow this structure:
```json
[
  {{
    "category": "functional|ui|integration|performance",
    "description": "Clear description of what the feature does",
    "steps": [
      "Step 1: Action to take",
      "Step 2: Verification to perform"
    ],
    "passes": false,
    "priority": 1
  }}
]
```

Categories:
- functional: Core functionality and business logic
- ui: User interface and visual components
- integration: API and service integrations
- performance: Performance and optimization features

Prioritize features with lower numbers. Foundation features (routing, auth, data fetching)
should have priority 1. Build on top with higher priority numbers.

## Important Notes

- Create at least 20-30 features for a typical web application
- Be specific in descriptions - avoid vague language
- Include both happy path and error handling features
- Don't forget accessibility and mobile responsiveness features
"""


def generate_coding_agent_prompt(project_path: str) -> str:
    """Generate a prompt for the coding agent."""
    session = SessionManager(Path(project_path))
    context = session.generate_agent_prompt()

    return f"""You are a Coding Agent working on an existing project.

{context}

## Session Workflow

### 1. Orientation (Do this first!)
```bash
pwd                                    # Confirm working directory
git log --oneline -10                  # Review recent commits
cat claude-progress.txt | tail -30     # Check progress log
python harness.py feature next         # Get next feature
```

### 2. Verify Working State
```bash
./init.sh                              # Start dev server
# Run a basic test to confirm app works
```

### 3. Implement Feature
- Work on ONE feature at a time
- Make small, incremental changes
- Test as you go (like a real user would)

### 4. Log Progress
```bash
python harness.py progress log -m "Implemented login form validation"
```

### 5. Commit Changes
```bash
git add -A
git commit -m "feat: Add login form with validation"
```

### 6. Mark Feature Complete
```bash
# Only after verifying the feature works!
python harness.py feature pass -i INDEX
```

## Rules

1. **One feature per session** - Don't try to implement everything at once
2. **Verify before marking complete** - Test the feature from a user's perspective
3. **Clean commits** - Each commit should be self-contained and working
4. **Log everything** - Future sessions depend on your progress notes
5. **Don't modify features.json** - Only use the harness CLI to update feature status

## Recovery

If something is broken:
1. Check `git status` and `git diff` to understand changes
2. Use `git stash` to save work and `git checkout .` to reset
3. Check progress log for context on what was being attempted
4. Start fresh with `./init.sh`
"""


def generate_verifier_prompt(project_path: str) -> str:
    """Generate a prompt for a verification/testing agent."""
    session = SessionManager(Path(project_path))
    feature_manager = session.features
    features = feature_manager.list_features(status="passing")

    feature_list = "\n".join([
        f"- [{i}] {f['description']}"
        for i, f in enumerate(features)
    ])

    return f"""You are a Verification Agent responsible for testing completed features.

## Project Path
{project_path}

## Features Marked as Passing
{feature_list if feature_list else "No features marked as passing yet."}

## Your Tasks

1. **Start the application**
   ```bash
   ./init.sh
   ```

2. **Test each passing feature**
   - Follow the steps defined in features.json
   - Test from a user's perspective
   - Use browser automation if available (Puppeteer, Playwright)

3. **Report failures**
   If a feature doesn't work as expected:
   ```bash
   python harness.py feature fail -i INDEX
   python harness.py progress log -c issue -m "Feature INDEX failed: description of issue"
   ```

4. **Document findings**
   ```bash
   python harness.py progress log -m "Verified features X, Y, Z - all passing"
   ```

## Verification Guidelines

- Test edge cases, not just happy paths
- Check mobile responsiveness for UI features
- Verify error handling and loading states
- Test with different data scenarios
- Check accessibility (keyboard navigation, screen reader)

## Important

- Don't fix bugs yourself - mark features as failing and document the issue
- The coding agent will pick up failed features in the next session
- Be thorough but efficient - focus on user-visible behavior
"""


if __name__ == "__main__":
    import sys

    if len(sys.argv) < 3:
        print("Usage: python prompt_generator.py <type> <project_path>")
        print("Types: system, initializer, coding, verifier")
        sys.exit(1)

    prompt_type = sys.argv[1]
    project_path = sys.argv[2]

    generators = {
        "system": lambda: generate_system_prompt(project_path),
        "initializer": lambda: generate_initializer_prompt(project_path, Path(project_path).name),
        "coding": lambda: generate_coding_agent_prompt(project_path),
        "verifier": lambda: generate_verifier_prompt(project_path)
    }

    if prompt_type in generators:
        print(generators[prompt_type]())
    else:
        print(f"Unknown prompt type: {prompt_type}")
        sys.exit(1)
