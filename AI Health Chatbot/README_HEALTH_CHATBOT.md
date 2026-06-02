# Health Chatbot

This document explains the AI Health Chatbot feature in `health_chatbot.py`.

## Overview

`health_chatbot.py` is a Python-based wellness assistant that:
- collects user profile details (age, gender, height, weight, activity, goal, diet preference, restrictions)
- tracks habits and habit progress
- saves and loads profile and habit data locally
- retains conversation history in a JSONL file
- supports both CLI use and a Flask-based web UI wrapper (`health_chatbot_web.py`)
- uses the OpenAI chat completion API with compatibility for older and newer SDK versions

## Requirements

Install the required Python packages:

```bash
pip install -r requirements.txt
```

If you use the web interface, also install Flask:

```bash
pip install Flask
```

## Environment

Set the following environment variables:

- `OPENAI_API_KEY` — your OpenAI API key
- `FLASK_SECRET_KEY` — optional secret for the Flask session (recommended for web UI)

For local development, you can create a `.env` file at the repo root with:

```env
OPENAI_API_KEY=sk-...
FLASK_SECRET_KEY=your-secret
```

## Running the CLI Chatbot

Start the chatbot in the terminal:

```bash
python health_chatbot.py
```

Optional arguments:
- `--new` — start a new profile session instead of loading a saved one
- `--no-save` — disable save prompts
- `--model MODEL_NAME` — specify the OpenAI model to use
- `--use-saved` — load a saved profile if one exists

## Running the Web UI

Run the Flask wrapper:

```bash
python health_chatbot_web.py
```

Then open:

```text
http://127.0.0.1:5000
```

## Chatbot Commands

Use these commands in the CLI chatbot:

- `!help` — display help text
- `!profile` — show current profile details
- `!habits` — list tracked habits
- `!save` — save profile and habits to disk
- `!load` — load saved profile
- `!reset` — restart the session with a fresh profile
- `!history` — display recent conversation history
- `!addhabit` — add a new habit
- `!complete <number>` — mark a habit complete
- `!savehabits` — save habit data
- `!loadhabits` — load habit data
- `!suggesthabit` — ask the AI for habit suggestions

## Data files

The chatbot stores data in these files:

- `health_chatbot_profile.json` — saved user profile
- `health_chatbot_habits.json` — habit tracker data
- `health_chatbot_history.jsonl` — conversation history log

## Troubleshooting

If the chatbot fails to connect to OpenAI:
- verify `OPENAI_API_KEY` is set
- check your OpenAI quota and billing status
- ensure the `openai` package is installed

If Flask is missing for the web UI:

```bash
pip install Flask
```

## Notes

This README is specifically for the health chatbot module. For the broader repository, see `README.md`.
