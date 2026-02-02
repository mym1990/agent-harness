# Agent Harness Workflow Guide

This guide walks you through using the agent harness to build a new web application project with AI agents.

## Overview

The harness implements a multi-agent workflow with specialized roles:

```
┌─────────────────┐
│   INITIALIZER   │  Sets up project structure & feature list
└────────┬────────┘
         │ handoff
         ▼
┌─────────────────┐
│     CODING      │  Implements features one at a time
└────────┬────────┘
         │ handoff (feature complete)
         ▼
┌─────────────────┐
│    VERIFIER     │  Tests features from user perspective
└────────┬────────┘
         │ pass/fail
         ▼
┌─────────────────┐     ┌─────────────────┐
│    REVIEWER     │ ──► │     CLEANUP     │
└─────────────────┘     └─────────────────┘
  Code quality           Refactoring
```

## Phase 1: Project Initialization

### Step 1.1: Create the project directory

```bash
mkdir my-webapp
cd my-webapp
```

### Step 1.2: Initialize the harness

```bash
# From the agent-harness directory
python harness.py -p ../my-webapp init -n "My Web App" -t webapp
```

This creates:
- `features.json` - Your feature backlog (starts with sample features)
- `claude-progress.txt` - Progress log across sessions
- `init.sh` - Dev server startup script
- `CLAUDE.md` - Instructions for agents
- `.harness/config.json` - Project config

### Step 1.3: Define your features

Edit `features.json` to replace the sample features with your actual requirements:

```json
[
  {
    "category": "functional",
    "description": "User can view the landing page with hero section",
    "steps": [
      "Navigate to /",
      "Verify hero section is visible",
      "Verify call-to-action button exists"
    ],
    "passes": false,
    "priority": 1
  },
  {
    "category": "functional",
    "description": "User can sign up with email and password",
    "steps": [
      "Navigate to /signup",
      "Fill email field with valid email",
      "Fill password field with secure password",
      "Click 'Sign Up' button",
      "Verify success message or redirect to dashboard"
    ],
    "passes": false,
    "priority": 1
  }
]
```

**Feature writing tips:**
- Write 20-50 features for a typical web app
- Use priority 1-2 for foundation features (auth, navigation, core pages)
- Use priority 3-4 for secondary features
- Use priority 5 for nice-to-haves
- Write steps as testable actions a user would take

### Step 1.4: Set up your tech stack

Create your project files (package.json, etc.) and update `init.sh` to start your dev server:

```bash
#!/bin/bash
npm install
npm run dev
```

### Step 1.5: Commit the initial setup

```bash
git add -A
git commit -m "Initialize project with harness scaffolding and feature list"
```

---

## Phase 2: Development Sessions (Coding Agent)

Each coding session follows the same pattern:

### Step 2.1: Start the session

```bash
python harness.py -p . start
```

This outputs:
- Recent git commits
- Feature progress
- Next suggested feature

### Step 2.2: Get the next feature

```bash
python harness.py -p . feature next
```

### Step 2.3: Implement the feature

Work on ONE feature. Make incremental progress with commits:

```bash
# ... write code ...

git add src/components/Hero.tsx
git commit -m "feat: Add hero section layout"

# ... write more code ...

git add src/components/Hero.tsx src/styles/hero.css
git commit -m "feat: Style hero section with CTA button"
```

### Step 2.4: Log progress

```bash
python harness.py -p . progress log -m "Implemented hero section with responsive layout"
```

### Step 2.5: Self-verify before marking complete

```bash
# Start the dev server
./init.sh

# Test the feature manually following the steps in features.json
```

### Step 2.6: Mark feature as passing

Only after you've verified it works:

```bash
python harness.py -p . feature pass -i 0
```

### Step 2.7: Create handoff for verification

```bash
python harness.py -p . agent handoff coding verifier \
  -c "Feature 0 (landing page hero) is ready for verification"
```

---

## Phase 3: Verification (Verifier Agent)

### Step 3.1: Check for handoffs

```bash
python harness.py -p . agent suggest
```

### Step 3.2: Run automated tests

```bash
# Install Playwright first (one-time)
python harness.py -p . test --install

# Run tests
./init.sh &  # Start dev server in background
python harness.py -p . test run --url http://localhost:3000
```

### Step 3.3: Handle failures

If a feature fails verification:

```bash
python harness.py -p . feature fail -i 0
python harness.py -p . progress log -c issue -m "Feature 0 failed: Hero CTA button not clickable on mobile"
python harness.py -p . agent handoff verifier coding \
  -c "Feature 0 failed verification: CTA button not responsive" -f 0
```

---

## Phase 4: Multi-Agent Coordination

### Using agent prompts with Claude

Generate a context-rich prompt for an agent session:

```bash
# For coding sessions
python harness.py -p . agent prompt coding > /tmp/prompt.txt

# For verification sessions
python harness.py -p . agent prompt verifier > /tmp/prompt.txt
```

Copy this prompt into Claude (or your AI tool) to give it full project context.

### Task queue management

Create tasks for agents:

```bash
python harness.py -p . agent task create \
  -r coding \
  -d "Implement dark mode toggle" \
  -f 15
```

View task queue:

```bash
python harness.py -p . agent task list
```

### Suggest next action

Let the harness decide what should happen next:

```bash
python harness.py -p . agent suggest
```

---

## Command Reference

### Core Commands

| Command | Description |
|---------|-------------|
| `harness.py init` | Initialize a new project |
| `harness.py start` | Start a coding session |
| `harness.py status` | Show project status |
| `harness.py commit "msg"` | Create a git commit |

### Feature Management

| Command | Description |
|---------|-------------|
| `harness.py feature list` | List all features |
| `harness.py feature list --status failing` | List failing features |
| `harness.py feature next` | Get next feature to implement |
| `harness.py feature pass -i N` | Mark feature N as passing |
| `harness.py feature fail -i N` | Mark feature N as failing |
| `harness.py feature add -d "desc" -c category` | Add a new feature |

### Progress Tracking

| Command | Description |
|---------|-------------|
| `harness.py progress log -m "message"` | Log progress |
| `harness.py progress log -c issue -m "msg"` | Log an issue |
| `harness.py progress log -c decision -m "msg"` | Log a decision |
| `harness.py progress view` | View recent progress |
| `harness.py progress summary` | Get progress summary |

### Agent Coordination

| Command | Description |
|---------|-------------|
| `harness.py agent prompt <role>` | Generate agent prompt |
| `harness.py agent task list` | List agent tasks |
| `harness.py agent task create -r <role> -d "desc"` | Create task |
| `harness.py agent handoff <from> <to> -c "context"` | Create handoff |
| `harness.py agent status` | Show queue status |
| `harness.py agent suggest` | Suggest next action |

### Browser Testing

| Command | Description |
|---------|-------------|
| `harness.py test --install` | Install Playwright |
| `harness.py test run` | Run all feature tests |
| `harness.py test run --url http://localhost:5173` | Test against URL |
| `harness.py test screenshot -n "name"` | Take screenshot |

---

## Best Practices

### For Single-Agent Use (You + Claude)

1. **Start each session with context**: Run `harness.py start` and share the output with Claude
2. **One feature at a time**: Don't try to implement multiple features in one session
3. **Commit frequently**: Small commits make it easy to recover from mistakes
4. **Log decisions**: Use `progress log -c decision` for architectural choices
5. **Self-verify**: Test features before marking them complete

### For Multi-Agent Use

1. **Use handoffs**: Always create handoffs when passing work between agent roles
2. **Check suggestions**: Run `agent suggest` to see what should happen next
3. **Clear task descriptions**: Write tasks that a fresh agent can understand
4. **Monitor the queue**: Use `agent status` to track overall progress

### For Browser Testing

1. **Write testable steps**: Feature steps should be automatable
2. **Use specific selectors**: "Click the 'Submit' button" is better than "click submit"
3. **Test mobile**: Include responsive testing in your verification
4. **Screenshot failures**: Screenshots help debug test failures

---

## Example Session Flow

```bash
# Day 1: Initialize
cd ~/projects
mkdir my-saas && cd my-saas
python ~/agent-harness/harness.py init -n "My SaaS"
# Edit features.json with 30 features
npm init -y
# Set up React/Next.js/etc.
git add -A && git commit -m "Project setup"

# Day 1: First coding session
python ~/agent-harness/harness.py start
python ~/agent-harness/harness.py feature next
# Implement landing page...
python ~/agent-harness/harness.py progress log -m "Added landing page with hero"
python ~/agent-harness/harness.py feature pass -i 0
git add -A && git commit -m "feat: Add landing page"

# Day 2: Continue coding
python ~/agent-harness/harness.py start
python ~/agent-harness/harness.py feature next
# Implement auth...

# Day 3: Verification session
python ~/agent-harness/harness.py test run
# Fix any failures...

# Repeat until all features pass!
python ~/agent-harness/harness.py status
# Features: 30/30 complete 🎉
```
