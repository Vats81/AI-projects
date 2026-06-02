"""Web UI wrapper for the AI health discussion chatbot."""

import os
import sys
from typing import List, Optional

try:
    from flask import Flask, redirect, render_template_string, request, session, url_for
except ImportError:
    Flask = None
    redirect = None
    render_template_string = None
    request = None
    session = None
    url_for = None

from health_chatbot import (
    Habit,
    UserProfile,
    build_initial_messages,
    get_ai_response,
    calculate_daily_needs,
    get_goal_calories,
)

if Flask is None:
    print("Flask is not installed. Install it with: pip install Flask", file=sys.stderr)
    sys.exit(1)

app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY", "change-this-secret")

HTML_TEMPLATE = """
<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8" />
    <title>Health Chatbot</title>
    <style>
      :root {
        color-scheme: light;
        --bg: #f2f7fb;
        --surface: #ffffff;
        --surface-soft: #f8fbff;
        --border: #d6e3f0;
        --text: #1f2937;
        --muted: #4b5563;
        --accent: #2563eb;
        --accent-soft: #e0efff;
        --success: #16a34a;
      }
      * { box-sizing: border-box; }
      body { margin: 0; min-height: 100vh; font-family: Inter, system-ui, -apple-system, BlinkMacSystemFont, Arial, sans-serif; background: linear-gradient(180deg, #eef6ff 0%, #f8fbff 100%); color: var(--text); }
      .container { width: min(1120px, calc(100% - 32px)); margin: 0 auto; padding: 32px 0; }
      .hero { display: grid; gap: 16px; margin-bottom: 24px; }
      .hero h1 { margin: 0; font-size: clamp(2rem, 4vw, 3rem); letter-spacing: -0.04em; }
      .hero p { margin: 0; color: var(--muted); max-width: 760px; line-height: 1.75; }
      .grid { display: grid; gap: 24px; }
      .card { background: var(--surface); border: 1px solid var(--border); border-radius: 24px; box-shadow: 0 20px 60px rgba(15, 23, 42, 0.08); padding: 28px; }
      .card.secondary { background: var(--surface-soft); }
      label { display: block; margin: 18px 0 6px; font-weight: 600; color: var(--text); }
      input, select, textarea { width: 100%; border-radius: 16px; border: 1px solid var(--border); background: #fff; padding: 14px 16px; font-size: 0.98rem; color: var(--text); }
      textarea { min-height: 140px; resize: vertical; }
      button { background: var(--accent); color: #fff; border: none; border-radius: 14px; padding: 14px 22px; font-size: 1rem; font-weight: 600; cursor: pointer; box-shadow: 0 12px 24px rgba(37, 99, 235, 0.18); }
      button:hover { opacity: 0.96; }
      .message-list { display: grid; gap: 14px; margin-top: 16px; }
      .message { padding: 18px 20px; border-radius: 18px; line-height: 1.7; }
      .message.user { background: #e8f4ff; border: 1px solid #dbefff; }
      .message.assistant { background: #f2f7ff; border: 1px solid #d9e8ff; }
      .message.system { background: #eef2f7; border: 1px solid #d7e2eb; }
      .message strong { display: block; margin-bottom: 8px; color: var(--accent); }
      .profile-summary { display: grid; gap: 12px; margin-bottom: 20px; }
      .summary-item { display: inline-flex; justify-content: space-between; padding: 14px 18px; background: var(--surface-soft); border-radius: 14px; border: 1px solid var(--border); }
      .summary-item span:first-child { color: var(--muted); }
      .summary-item span:last-child { font-weight: 700; }
      .hint { display: inline-flex; gap: 10px; align-items: center; font-size: 0.95rem; color: var(--muted); margin-top: 12px; }
      .hint strong { color: var(--text); }
      .link-button { display: inline-flex; align-items: center; gap: 8px; color: var(--accent); text-decoration: none; font-weight: 700; }
      .link-button:hover { text-decoration: underline; }
      @media (min-width: 900px) {
        .grid-2 { grid-template-columns: minmax(320px, 420px) 1fr; }
      }
    </style>
  </head>
  <body>
    <div class="container">
      <section class="hero">
        <div class="card secondary">
          <h1>Health Chatbot</h1>
          <p>Chat with a friendly health assistant that adapts to your profile, goals, and habits.</p>
        </div>
      </section>

      {% if not profile %}
      <div class="grid-2">
        <div class="card">
          <h2>Start your health session</h2>
          <form method="post">
            <label>Age</label>
            <input type="number" name="age" value="30" required />
            <label>Gender</label>
            <select name="gender">
              <option value="male">Male</option>
              <option value="female">Female</option>
              <option value="other">Other</option>
            </select>
            <label>Height (cm)</label>
            <input type="number" name="height_cm" value="170" required />
            <label>Weight (kg)</label>
            <input type="number" name="weight_kg" value="70" required />
            <label>Activity Level</label>
            <select name="activity_level">
              <option value="1">Sedentary</option>
              <option value="2">Light activity</option>
              <option value="3">Moderate activity</option>
              <option value="4">Active</option>
              <option value="5">Very active</option>
            </select>
            <label>Goal</label>
            <select name="goal">
              <option value="lose">Lose weight</option>
              <option value="maintain" selected>Maintain weight</option>
              <option value="gain">Gain weight</option>
            </select>
            <label>Diet preference</label>
            <select name="preference">
              <option value="balanced" selected>Balanced</option>
              <option value="vegetarian">Vegetarian</option>
              <option value="low-carb">Low-carb</option>
              <option value="high-protein">High-protein</option>
            </select>
            <label>Restrictions</label>
            <input type="text" name="restrictions" placeholder="e.g. dairy, gluten" />
            <label>Initial habits</label>
            <input type="text" name="habits" placeholder="e.g. walk 20 min daily, drink water" />
            <button type="submit">Begin Session</button>
          </form>
        </div>
        <div class="card secondary">
          <h2>How it works</h2>
          <p>Fill out your profile, then ask for meal ideas, calorie guidance, or habit tips. The chatbot tailors advice to your goals and preferences.</p>
          <div class="hint"><strong>Pro tip:</strong> Use the chat box to ask follow-up questions anytime.</div>
          <div class="hint"><strong>Example:</strong> "What is a balanced lunch for me today?"</div>
        </div>
      </div>
      {% else %}
      <div class="grid-2">
        <div>
          <div class="card profile-summary">
            <h2>Your profile</h2>
            <div class="summary-item"><span>Age</span><span>{{ profile.age }}</span></div>
            <div class="summary-item"><span>Gender</span><span>{{ profile.gender }}</span></div>
            <div class="summary-item"><span>Goal</span><span>{{ profile.goal }}</span></div>
            <div class="summary-item"><span>Preference</span><span>{{ profile.preference }}</span></div>
            <div class="summary-item"><span>Target Calories</span><span>{{ profile.target_calories }} kcal</span></div>
            <div class="hint"><strong>Need a fresh start?</strong> <a class="link-button" href="{{ url_for('reset') }}">Reset profile</a></div>
          </div>
        </div>
        <div class="card secondary">
          <h2>Ready to chat</h2>
          <p>Ask for meal suggestions, habit tips, or any wellness advice. The chatbot will respond using your profile and habits.</p>
          <div class="hint"><strong>Quick commands:</strong> !help, !profile, !habits, !history</div>
        </div>
      </div>

      <div class="card">
        <h2>Conversation</h2>
        <div class="message-list">
          {% for message in messages %}
            <div class="message {{ message.role }}">
              <strong>{{ message.role.title() }}</strong>
              <div>{{ message.content | replace('\n', '<br>') | safe }}</div>
            </div>
          {% endfor %}
        </div>
        <form method="post">
          <label>Send a message</label>
          <textarea name="message" rows="5" placeholder="Ask for meal ideas, habit tips, or say hello."></textarea>
          <button type="submit">Send message</button>
        </form>
      </div>
      {% endif %}
    </div>
  </body>
</html>
"""


def _get_session_profile() -> Optional[UserProfile]:
    data = session.get("profile")
    return UserProfile.from_dict(data) if data else None


def _get_session_habits() -> List[Habit]:
    stored = session.get("habits", [])
    return [Habit.from_dict(item) for item in stored]


def _save_session(profile: UserProfile, habits: List[Habit], messages: List[dict]) -> None:
    session["profile"] = profile.to_dict()
    session["habits"] = [habit.to_dict() for habit in habits]
    session["messages"] = messages


def _parse_habits(text: str) -> List[Habit]:
    if not text:
        return []
    items = [item.strip() for item in text.split(",") if item.strip()]
    return [Habit(name=item, frequency="daily") for item in items]


@app.route("/", methods=["GET", "POST"])
def index():
    profile = _get_session_profile()
    habits = _get_session_habits()
    messages = session.get("messages", [])

    if request.method == "POST" and not profile:
        age = int(request.form.get("age", 30))
        gender = request.form.get("gender", "male")
        height_cm = int(request.form.get("height_cm", 170))
        weight_kg = float(request.form.get("weight_kg", 70))
        activity_level = request.form.get("activity_level", "2")
        goal = request.form.get("goal", "maintain")
        preference = request.form.get("preference", "balanced")
        restrictions = [item.strip().lower() for item in request.form.get("restrictions", "").split(",") if item.strip()]
        habits = _parse_habits(request.form.get("habits", ""))

        maintenance = get_goal_calories(
            calculate_daily_needs(age, gender, height_cm, weight_kg, activity_level),
            goal,
        )
        profile = UserProfile(
            age=age,
            gender=gender,
            height_cm=height_cm,
            weight_kg=weight_kg,
            activity_level=activity_level,
            goal=goal,
            preference=preference,
            restrictions=restrictions,
            maintenance=calculate_daily_needs(age, gender, height_cm, weight_kg, activity_level),
            target_calories=get_goal_calories(
                calculate_daily_needs(age, gender, height_cm, weight_kg, activity_level),
                goal,
            ),
        )
        messages = build_initial_messages(profile, habits)
        try:
            ai_text = get_ai_response(messages)
            messages.append({"role": "assistant", "content": ai_text})
        except Exception as exc:
            messages.append({"role": "assistant", "content": f"Unable to reach AI service: {exc}"})

        _save_session(profile, habits, messages)
        return redirect(url_for("index"))

    if request.method == "POST" and profile:
        user_input = request.form.get("message", "").strip()
        if user_input:
            messages.append({"role": "user", "content": user_input})
            try:
                ai_text = get_ai_response(messages)
                messages.append({"role": "assistant", "content": ai_text})
            except Exception as exc:
                messages.append({"role": "assistant", "content": f"AI request failed: {exc}"})
            session["messages"] = messages
        return redirect(url_for("index"))

    return render_template_string(HTML_TEMPLATE, profile=profile, messages=messages)


@app.route("/reset")
def reset():
    session.clear()
    return redirect(url_for("index"))


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
