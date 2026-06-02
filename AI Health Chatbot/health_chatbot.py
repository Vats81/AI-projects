"""AI-powered health discussion chatbot.

This chatbot gathers user health details and then queries OpenAI to provide
personalized meal suggestions, calorie guidance, and healthy habit tips.

Requirements:
- Install the OpenAI Python package: pip install openai
- Set your API key in the environment: OPENAI_API_KEY

Run with: python health_chatbot.py
"""

import argparse
import dataclasses
import json
import os
import sys
from datetime import datetime
from typing import Dict, List, Optional

try:
    import openai
except ImportError:
    openai = None

PROFILE_FILE = "health_chatbot_profile.json"
HABITS_FILE = "health_chatbot_habits.json"
HISTORY_FILE = "health_chatbot_history.jsonl"
DEFAULT_MODEL = os.getenv("OPENAI_MODEL", "gpt-3.5-turbo")


def load_env_file(path: str = ".env") -> None:
    if not os.path.exists(path):
        return

    with open(path, "r", encoding="utf-8") as file:
        for line in file:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            key = key.strip()
            value = value.strip().strip('"').strip("'")
            if key and key not in os.environ:
                os.environ[key] = value

load_env_file()

ACTIVITY_DESCRIPTIONS = {
    "1": "Sedentary (desk job, little exercise)",
    "2": "Light activity (1-2 workouts per week)",
    "3": "Moderate activity (3-4 workouts per week)",
    "4": "Active (daily exercise or physical job)",
    "5": "Very active (hard daily training)",
}

DIET_PREFERENCES = {
    "1": "balanced",
    "2": "vegetarian",
    "3": "low-carb",
    "4": "high-protein",
}

GOAL_OPTIONS = {
    "1": "lose",
    "2": "maintain",
    "3": "gain",
}

COMMAND_HELP = {
    "!help": "Show this command list.",
    "!profile": "Display the current user profile.",
    "!save": "Save the current profile to disk.",
    "!load": "Load the saved profile from disk.",
    "!reset": "Start a new profile session.",
    "!habits": "Show current tracked habits.",
    "!addhabit": "Add a new habit to track.",
    "!complete": "Mark a habit as completed.",
    "!savehabits": "Save tracked habits to disk.",
    "!loadhabits": "Load tracked habits from disk.",
    "!suggesthabit": "Ask the AI for habit improvement ideas.",
    "!history": "Show recent conversation history.",
    "exit": "Quit the chatbot.",
    "quit": "Quit the chatbot.",
}


@dataclasses.dataclass
class UserProfile:
    age: int
    gender: str
    height_cm: int
    weight_kg: float
    activity_level: str
    goal: str
    preference: str
    restrictions: List[str]
    maintenance: int
    target_calories: int

    @classmethod
    def from_dict(cls, data: Dict) -> "UserProfile":
        return cls(
            age=int(data["age"]),
            gender=data["gender"],
            height_cm=int(data["height_cm"]),
            weight_kg=float(data["weight_kg"]),
            activity_level=data["activity_level"],
            goal=data["goal"],
            preference=data["preference"],
            restrictions=data.get("restrictions", []),
            maintenance=int(data["maintenance"]),
            target_calories=int(data["target_calories"]),
        )

    def to_dict(self) -> Dict:
        return {
            "age": self.age,
            "gender": self.gender,
            "height_cm": self.height_cm,
            "weight_kg": self.weight_kg,
            "activity_level": self.activity_level,
            "goal": self.goal,
            "preference": self.preference,
            "restrictions": self.restrictions,
            "maintenance": self.maintenance,
            "target_calories": self.target_calories,
        }

    def describe(self) -> str:
        restrictions = ", ".join(self.restrictions) if self.restrictions else "none"
        activity_description = ACTIVITY_DESCRIPTIONS.get(self.activity_level, "Sedentary")
        return (
            f"Age: {self.age}\n"
            f"Gender: {self.gender}\n"
            f"Height: {self.height_cm} cm\n"
            f"Weight: {self.weight_kg} kg\n"
            f"Activity level: {activity_description}\n"
            f"Goal: {self.goal}\n"
            f"Diet preference: {self.preference}\n"
            f"Restrictions: {restrictions}\n"
            f"Estimated maintenance calories: {self.maintenance} kcal\n"
            f"Target calories: {self.target_calories} kcal\n"
        )

    def build_prompt(self) -> str:
        restriction_text = ", ".join(self.restrictions) if self.restrictions else "none"
        activity_description = ACTIVITY_DESCRIPTIONS.get(self.activity_level, "Sedentary")
        return (
            f"I am a {self.age}-year-old {self.gender} who is {self.height_cm} cm tall and weighs {self.weight_kg} kg. "
            f"My daily activity level is: {activity_description}. "
            f"My goal is to {self.goal} weight and eat a {self.preference} diet. "
            f"I want to avoid: {restriction_text}. "
            f"Based on this, my estimated maintenance calories are {self.maintenance} kcal, "
            f"and my target calories are {self.target_calories} kcal. "
            "Please provide a short plan including a meal suggestion, calorie guidance, "
            "and at least one healthy habit tip."
        )


@dataclasses.dataclass
class Habit:
    name: str
    frequency: str
    progress: int = 0
    note: str = ""

    @classmethod
    def from_dict(cls, data: Dict) -> "Habit":
        return cls(
            name=data["name"],
            frequency=data["frequency"],
            progress=int(data.get("progress", 0)),
            note=data.get("note", ""),
        )

    def to_dict(self) -> Dict:
        return {
            "name": self.name,
            "frequency": self.frequency,
            "progress": self.progress,
            "note": self.note,
        }

    def describe(self) -> str:
        note_text = f" ({self.note})" if self.note else ""
        return f"{self.name} [{self.frequency}] - completed {self.progress} times{note_text}"


def calculate_daily_needs(age: int, gender: str, height_cm: int, weight_kg: float, activity_level: str) -> int:
    if gender.lower().startswith("m"):
        bmr = 10 * weight_kg + 6.25 * height_cm - 5 * age + 5
    else:
        bmr = 10 * weight_kg + 6.25 * height_cm - 5 * age - 161

    activity_multiplier = {
        "1": 1.2,
        "2": 1.375,
        "3": 1.55,
        "4": 1.725,
        "5": 1.9,
    }.get(activity_level, 1.2)

    return int(bmr * activity_multiplier)


def get_goal_calories(maintenance_calories: int, goal: str) -> int:
    if goal == "lose":
        return max(1200, int(maintenance_calories * 0.85))
    if goal == "gain":
        return int(maintenance_calories * 1.1)
    return maintenance_calories


def ensure_openai_configured() -> None:
    if openai is None:
        raise RuntimeError("The openai package is required. Install it with: pip install openai")

    load_env_file()
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise RuntimeError(
            "OPENAI_API_KEY is not set. Set it in your environment or add it to a local .env file. "
            "Do not store it in source control."
        )

    openai.api_key = api_key


def format_openai_exception(exc: Exception) -> str:
    error_data = None

    if hasattr(exc, "response"):
        response = getattr(exc, "response")
        if isinstance(response, dict):
            error_data = response.get("error")
        elif hasattr(response, "get"):
            try:
                error_data = response.get("error")
            except Exception:
                error_data = None

    if error_data is None and hasattr(exc, "error"):
        error_data = getattr(exc, "error")

    message_parts = []
    if isinstance(error_data, dict):
        msg = error_data.get("message") or error_data.get("type")
        code = error_data.get("code")
        if msg:
            message_parts.append(str(msg))
        if code:
            message_parts.append(f"code: {code}")
    elif hasattr(exc, "http_status"):
        message_parts.append(f"HTTP {exc.http_status}")
    elif hasattr(exc, "status_code"):
        message_parts.append(f"HTTP {exc.status_code}")

    if not message_parts:
        message_parts.append(str(exc))

    formatted = ", ".join(message_parts).strip()
    if "insufficient_quota" in formatted.lower() or "quota" in formatted.lower() or "429" in formatted:
        return (
            f"{formatted}. Your OpenAI quota appears exhausted. "
            "Check your OpenAI plan and billing details, or reduce usage."
        )
    return formatted


def build_system_message() -> str:
    return (
        "You are a friendly health discussion chatbot. "
        "Use the user's profile and goals to suggest balanced meals, calorie guidance, "
        "and small healthy habits. Be supportive, positive, and practical. "
        "Do not offer medical diagnosis; keep suggestions oriented toward general wellness."
    )


def build_habit_message(habits: List[Habit]) -> str:
    if not habits:
        return "I am not tracking any habits currently."

    habit_descriptions = ", ".join(
        f"{habit.name} ({habit.frequency}, completed {habit.progress})" for habit in habits
    )
    return (
        f"I am also tracking these habits: {habit_descriptions}. "
        "Offer suggestions that support consistency and progress in these routines."
    )


def log_history_entry(role: str, content: str, profile: UserProfile, habits: List[Habit], path: str = HISTORY_FILE) -> None:
    entry = {
        "timestamp": datetime.utcnow().isoformat() + "Z",
        "role": role,
        "content": content,
        "profile": profile.to_dict(),
        "habits": [habit.to_dict() for habit in habits],
    }
    with open(path, "a", encoding="utf-8") as file:
        file.write(json.dumps(entry, ensure_ascii=False) + "\n")


def load_history(path: str = HISTORY_FILE, limit: int = 10) -> List[Dict]:
    if not os.path.exists(path):
        return []

    with open(path, "r", encoding="utf-8") as file:
        lines = file.readlines()

    lines = [line.strip() for line in lines if line.strip()]
    return [json.loads(line) for line in lines[-limit:]]


def show_history(limit: int = 10) -> None:
    history = load_history(limit=limit)
    if not history:
        print("No conversation history available.")
        return

    print(f"\nShowing the last {len(history)} history entries:")
    for index, entry in enumerate(history, start=1):
        print("\n--- Entry {} ---".format(index))
        print(f"Time: {entry['timestamp']}")
        print(f"Role: {entry['role']}")
        print(entry["content"])


def _create_chat_completion(model: str, messages: List[Dict[str, str]], temperature: float, max_tokens: int):
    if hasattr(openai, "chat") and hasattr(openai.chat, "completions"):
        return openai.chat.completions.create(
            model=model,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
        )
    if hasattr(openai, "ChatCompletion"):
        return openai.ChatCompletion.create(
            model=model,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
        )
    raise RuntimeError(
        "OpenAI package does not support the required chat completion API. "
        "Install openai>=1.0.0 or pin to openai==0.28."
    )


def get_ai_response(messages: List[Dict[str, str]], model: Optional[str] = None) -> str:
    ensure_openai_configured()
    response = _create_chat_completion(
        model=model or DEFAULT_MODEL,
        messages=messages,
        temperature=0.8,
        max_tokens=400,
    )
    return response.choices[0].message.content.strip()


def prompt_choice(prompt: str, options: Dict[str, str]) -> str:
    print(prompt)
    for key, label in options.items():
        print(f"  {key}. {label}")
    choice = input("Enter your choice: ").strip()
    return choice if choice in options else ""


def get_diet_preferences() -> str:
    while True:
        choice = prompt_choice("What type of meal preference do you want?", DIET_PREFERENCES)
        if choice:
            return DIET_PREFERENCES[choice]
        print("Please choose a valid option.")


def get_activity_level() -> str:
    while True:
        choice = prompt_choice("How active are you?", ACTIVITY_DESCRIPTIONS)
        if choice:
            return choice
        print("Please choose a valid option.")


def get_goal() -> str:
    while True:
        choice = prompt_choice("What is your main goal?", GOAL_OPTIONS)
        if choice:
            return GOAL_OPTIONS[choice]
        print("Please choose a valid option.")


def ask_restrictions() -> List[str]:
    print("Do you have any dietary restrictions or foods to avoid? (comma separated, or press Enter)")
    raw = input("Restrictions: ").strip()
    if not raw:
        return []
    return [item.strip().lower() for item in raw.split(",") if item.strip()]


def print_welcome() -> None:
    banner = """
====================================================
      Welcome to the AI Health Discussion Chatbot
====================================================
"""
    print(banner)
    print("I can suggest meals, estimate calories, and help you build healthy habits.")
    print("Type !help at any time to see useful chatbot commands.")
    print("""
Quick command guide:
  !profile    - show current profile
  !habits     - show tracked habits
  !save       - save profile to disk
  !load       - load saved profile from disk
  !reset      - start fresh
  !history    - show recent conversation history
""")


def print_ai_response(text: str) -> None:
    print("\n" + "=" * 60)
    print("AI Health Chatbot Response")
    print("=" * 60)
    print(text.strip())
    print("=" * 60)
    print("Type a follow-up question, ask for a new meal idea, or type '!help' for commands.")


def ask_for_habits() -> List[Habit]:
    response = input("Would you like to track one or more healthy habits? (y/n): ").strip().lower()
    if response != "y":
        return []

    print("Let's add a few habits to track.")
    habits: List[Habit] = []
    add_habit(habits)
    return habits


def print_habits(habits: List[Habit]) -> None:
    if not habits:
        print("No habits are currently being tracked.")
        return

    print("\nTracked habits:")
    for index, habit in enumerate(habits, start=1):
        print(f"  {index}. {habit.describe()}")


def add_habit(habits: List[Habit]) -> None:
    while True:
        name = input("Enter habit name (or press Enter to finish): ").strip()
        if not name:
            break

        frequency = input("How often do you want to do this habit? (daily/weekly/etc): ").strip() or "daily"
        note = input("Optional note: ").strip()
        habits.append(Habit(name=name, frequency=frequency, note=note))
        print(f"Added habit: {name}")

        add_more = input("Add another habit? (y/n): ").strip().lower()
        if add_more != "y":
            break


def complete_habit(habits: List[Habit], selector: Optional[str] = None) -> None:
    if not habits:
        print("No habits are currently being tracked.")
        return

    print_habits(habits)
    if selector and selector.isdigit():
        index = int(selector) - 1
    else:
        selector = input("Enter the number of the habit you completed: ").strip()
        if not selector.isdigit():
            print("Invalid choice.")
            return
        index = int(selector) - 1

    if index < 0 or index >= len(habits):
        print("Invalid habit number.")
        return

    habits[index].progress += 1
    print(f"Marked '{habits[index].name}' as completed. Total completions: {habits[index].progress}.")


def save_profile(profile: UserProfile, path: str = PROFILE_FILE) -> None:
    with open(path, "w", encoding="utf-8") as file:
        json.dump(profile.to_dict(), file, indent=2)
    print(f"Profile saved to {path}.")


def load_profile(path: str = PROFILE_FILE) -> Optional[UserProfile]:
    if not os.path.exists(path):
        return None
    with open(path, "r", encoding="utf-8") as file:
        data = json.load(file)
    return UserProfile.from_dict(data)


def save_habits(habits: List[Habit], path: str = HABITS_FILE) -> None:
    with open(path, "w", encoding="utf-8") as file:
        json.dump([habit.to_dict() for habit in habits], file, indent=2)
    print(f"Habits saved to {path}.")


def load_habits(path: str = HABITS_FILE) -> List[Habit]:
    if not os.path.exists(path):
        return []
    with open(path, "r", encoding="utf-8") as file:
        data = json.load(file)
    return [Habit.from_dict(item) for item in data]


def print_help() -> None:
    print("\nAvailable commands:")
    max_command = max(len(command) for command in COMMAND_HELP)
    for command, description in COMMAND_HELP.items():
        print(f"  {command.ljust(max_command)}  - {description}")
    print("\nTip: type anything else to ask the AI a follow-up health question.")


def ask_for_profile(existing_profile: Optional[UserProfile] = None) -> UserProfile:
    if existing_profile:
        print("Loaded existing profile. You can review it or create a new one.")
        print(existing_profile.describe())
        use_existing = input("Use this saved profile? (y/n): ").strip().lower()
        if use_existing == "y":
            return existing_profile

    while True:
        try:
            age = int(input("Enter your age: ").strip() or 25)
            gender = input("Enter your gender (male/female/other): ").strip() or "male"
            height_cm = int(input("Enter your height in cm: ").strip() or 170)
            weight_kg = float(input("Enter your weight in kg: ").strip() or 70)
            activity_level = get_activity_level()
            goal = get_goal()
            preference = get_diet_preferences()
            restrictions = ask_restrictions()

            maintenance = calculate_daily_needs(age, gender, height_cm, weight_kg, activity_level)
            target_calories = get_goal_calories(maintenance, goal)

            return UserProfile(
                age=age,
                gender=gender,
                height_cm=height_cm,
                weight_kg=weight_kg,
                activity_level=activity_level,
                goal=goal,
                preference=preference,
                restrictions=restrictions,
                maintenance=maintenance,
                target_calories=target_calories,
            )
        except ValueError:
            print("Please enter valid numeric values for age, height, and weight.")


def build_initial_messages(profile: UserProfile, habits: List[Habit]) -> List[Dict[str, str]]:
    messages = [
        {"role": "system", "content": build_system_message()},
        {"role": "user", "content": profile.build_prompt()},
    ]
    if habits:
        messages.append({"role": "user", "content": build_habit_message(habits)})
    return messages


def chat_loop(args: argparse.Namespace) -> None:
    print_welcome()

    profile = load_profile() if args.use_saved else None
    habits = load_habits() if args.use_saved else []

    if profile and not args.new:
        print("A saved profile was found.")
        profile = ask_for_profile(profile)
    else:
        profile = ask_for_profile(None)

    if not habits:
        habits = ask_for_habits()

    messages = build_initial_messages(profile, habits)
    log_history_entry("system", build_system_message(), profile, habits)
    log_history_entry("user", profile.build_prompt(), profile, habits)
    if habits:
        log_history_entry("user", build_habit_message(habits), profile, habits)

    try:
        ai_text = get_ai_response(messages, model=args.model)
        print_ai_response(ai_text)
        log_history_entry("assistant", ai_text, profile, habits)
    except Exception as exc:
        print("\nUnable to reach the AI service:", format_openai_exception(exc))
        print("Make sure openai is installed and OPENAI_API_KEY is set.")
        return

    while True:
        user_input = input("\nYou: ").strip()
        if not user_input:
            continue

        normalized = user_input.lower()
        if normalized in {"exit", "quit", "bye"}:
            print("Thank you for using the AI Health Chatbot. Stay well!")
            break
        if normalized == "!help":
            print_help()
            continue
        if normalized == "!profile":
            print("\nCurrent profile:\n")
            print(profile.describe())
            continue
        if normalized == "!save":
            save_profile(profile)
            continue
        if normalized == "!load":
            loaded = load_profile()
            if loaded:
                profile = loaded
                messages = build_initial_messages(profile, habits)
                print("Loaded profile from disk. Resetting conversation context.")
            else:
                print("No saved profile found.")
            continue
        if normalized == "!reset":
            profile = ask_for_profile(None)
            habits = ask_for_habits()
            messages = build_initial_messages(profile, habits)
            print("Profile reset. Starting a fresh conversation.")
            continue
        if normalized == "!habits":
            print_habits(habits)
            continue
        if normalized == "!addhabit":
            add_habit(habits)
            continue
        if normalized.startswith("!complete"):
            parts = normalized.split(maxsplit=1)
            selector = parts[1] if len(parts) > 1 else None
            complete_habit(habits, selector)
            continue
        if normalized == "!savehabits":
            save_habits(habits)
            continue
        if normalized == "!loadhabits":
            habits = load_habits()
            print("Loaded habits from disk.")
            continue
        if normalized == "!history":
            show_history()
            continue
        if normalized == "!suggesthabit":
            suggestion_messages = build_initial_messages(profile, habits) + [
                {
                    "role": "user",
                    "content": "Suggest one or two small habit improvements tailored to my current goals and routine.",
                }
            ]
            try:
                ai_text = get_ai_response(suggestion_messages, model=args.model)
                print_ai_response(ai_text)
                continue
            except Exception as exc:
                print("\nAI request failed:", format_openai_exception(exc))
                continue

        messages.append({"role": "user", "content": user_input})
        log_history_entry("user", user_input, profile, habits)
        try:
            ai_text = get_ai_response(messages, model=args.model)
            messages.append({"role": "assistant", "content": ai_text})
            print_ai_response(ai_text)
            log_history_entry("assistant", ai_text, profile, habits)
        except Exception as exc:
            print("\nAI request failed:", format_openai_exception(exc))
            print("Please check your API connection and try again.")
            break


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="AI Health Discussion Chatbot")
    parser.add_argument("--new", action="store_true", help="Start a new profile session instead of loading saved profile.")
    parser.add_argument("--no-save", action="store_true", help="Do not automatically offer save prompts.")
    parser.add_argument("--model", default=DEFAULT_MODEL, help="OpenAI model to use.")
    parser.add_argument("--use-saved", action="store_true", help="Load a saved profile if one exists.")
    return parser.parse_args()


if __name__ == "__main__":
    arguments = parse_args()
    try:
        chat_loop(arguments)
    except KeyboardInterrupt:
        print("\nInterrupted. Goodbye!")
        sys.exit(0)
