from flask import Flask, request, jsonify, render_template, Response, stream_with_context
from flask_cors import CORS
from ollama import chat
import requests
import random
import os
import re
from werkzeug.utils import secure_filename

AI_MODEL = "gemma3:1b"

from fun_data import *
from study_data import *

app = Flask(__name__)

UPLOAD_FOLDER = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "uploads"
)

app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# Enable CORS
CORS(app)

# API Keys
WEATHER_API_KEY = "571e4eed27cbf118d268a4e7c107a652"
GNEWS_API_KEY = "f4b341463a55429bc34f174227690619"
CURRENCY_API = "https://open.er-api.com/v6/latest"
JOKE_API = "https://v2.jokeapi.dev/joke/Any?safe-mode"


def check_quick_reply(user_message):
    message_lower = user_message.lower().strip()

    # Weather
    if "weather" in message_lower:
        city = "Ahmedabad"
        words = user_message.split()
        for i, word in enumerate(words):
            if word.lower() == "in" and i + 1 < len(words):
                city = words[i + 1]
                break
        url = (
            f"https://api.openweathermap.org/data/2.5/weather"
            f"?q={city}&appid={WEATHER_API_KEY}&units=metric"
        )
        try:
            res = requests.get(url, timeout=3)
            if res.status_code == 200:
                w = res.json()
                return f"""🌤 <b>Weather Report</b><br><br>📍 {w['name']}, {w['sys']['country']}<br>🌡 <b>Temperature:</b> {round(w['main']['temp'])}°C<br>🥵 <b>Feels Like:</b> {round(w['main']['feels_like'])}°C<br>💧 <b>Humidity:</b> {w['main']['humidity']}%<br>🌬 <b>Wind:</b> {w['wind']['speed']} m/s<br>☁ <b>Condition:</b> {w['weather'][0]['description'].title()}"""
            return "❌ City not found."
        except:
            return "❌ Unable to fetch weather data."

    # Dictionary
    if (
        message_lower.startswith("meaning")
        or message_lower.startswith("meaning of")
        or message_lower.startswith("define")
    ):
        word = (
            message_lower.replace("meaning of", "")
                         .replace("meaning", "")
                         .replace("define", "")
                         .strip()
        )
        if not word:
            return "❌ Please enter a word."
        try:
            res = requests.get(f"https://api.dictionaryapi.dev/api/v2/entries/en/{word}", timeout=3)
            if res.status_code == 200:
                data = res.json()[0]
                meaning = "Meaning not available."
                example = "No example available."
                part = "Unknown"
                synonyms, antonyms = [], []
                for m in data.get("meanings", []):
                    if part == "Unknown": part = m.get("partOfSpeech", "Unknown")
                    synonyms.extend(m.get("synonyms", []))
                    antonyms.extend(m.get("antonyms", []))
                    for d in m.get("definitions", []):
                        if meaning == "Meaning not available.": meaning = d.get("definition", meaning)
                        if example == "No example available." and "example" in d: example = d["example"]
                        synonyms.extend(d.get("synonyms", []))
                        antonyms.extend(d.get("antonyms", []))
                syn_str = ", ".join(list(dict.fromkeys(synonyms))[:5]) or "Not available"
                ant_str = ", ".join(list(dict.fromkeys(antonyms))[:5]) or "Not available"
                return f"""📖 <b>Dictionary</b><br><br>🔤 <b>Word:</b> {data.get('word', word).title()}<br>🏷 <b>Part of Speech:</b> {part.title()}<br><br>📚 <b>Meaning:</b><br>{meaning}<br><br>💡 <b>Example:</b><br>{example}<br><br>✅ <b>Synonyms:</b> {syn_str}<br>❌ <b>Antonyms:</b> {ant_str}"""
            return f"❌ No definition found for '{word}'."
        except:
            return "❌ Unable to fetch dictionary definition."

    # News
    if "news" in message_lower:
        category = "general"
        for cat in ["technology", "business", "sports", "health", "science", "entertainment"]:
            if cat in message_lower or (cat == "technology" and "tech" in message_lower):
                category = cat
                break
        url = (
            f"https://gnews.io/api/v4/top-headlines?"
            f"category={category}&lang=en&country=in&max=5&apikey={GNEWS_API_KEY}"
        )
        try:
            res = requests.get(url, timeout=3)
            data = res.json()
            if "articles" in data:
                text = f"📰 <b>{category.title()} News</b><br><br>"
                for i, art in enumerate(data["articles"], 1):
                    text += f"{i}. <b>{art['title']}</b><br>🔗 {art['url']}<br><br>"
                return text
            return "❌ Unable to fetch news."
        except:
            return "❌ News service unavailable."

    # Currency
    if (" to " in message_lower or "convert" in message_lower) and any(c in message_lower for c in ["inr", "usd", "eur", "gbp", "rupees", "dollars"]):
        try:
            msg_up = user_message.upper().replace("CONVERT", "")
            replacements = {
                "INDIAN RUPEES": "INR", "INDIAN RUPEE": "INR", "RUPEES": "INR", "RUPEE": "INR", "RS.": "INR", "RS": "INR",
                "US DOLLARS": "USD", "US DOLLAR": "USD", "DOLLARS": "USD", "DOLLAR": "USD",
                "EUROS": "EUR", "EURO": "EUR", "POUNDS": "GBP", "POUND": "GBP", "YEN": "JPY", "DIRHAM": "AED"
            }
            for k, v in replacements.items():
                msg_up = msg_up.replace(k, v)
            msg_up = re.sub(r'(\d)([A-Z])', r'\1 \2', msg_up)
            parts = msg_up.split()
            amount = float(parts[0])
            from_curr = parts[1]
            to_curr = parts[3]
            res = requests.get(f"{CURRENCY_API}/{from_curr}", timeout=3)
            data = res.json()
            if data.get("result") == "success" and to_curr in data.get("rates", {}):
                rate = data["rates"][to_curr]
                converted = round(amount * rate, 2)
                return f"💱 <b>Currency Converter</b><br><br>💵 {amount} {from_curr} ⬇ 💰 <b>{converted} {to_curr}</b>"
        except:
            pass

    # Study Hub
    if message_lower in ["study", "study hub", "study assistant"]:
        return study_menu

    # Random Fact
    if message_lower in ["fact", "random fact", "tell me a fact", "give me a fact"]:
        try:
            res = requests.get("https://uselessfacts.jsph.pl/api/v2/facts/random", timeout=3)
            return f"💡 <b>Random Fact</b><br><br>📖 {res.json()['text']}"
        except:
            return "❌ Unable to fetch fact."

    # Joke
    if message_lower in ["joke", "tell me a joke", "make me laugh"]:
        try:
            res = requests.get("https://official-joke-api.appspot.com/random_joke", timeout=3)
            j = res.json()
            return f"😂 <b>Joke</b><br><br>🎤 <b>Setup:</b> {j['setup']}<br><br>🤣 <b>Punchline:</b> {j['punchline']}"
        except:
            return "❌ Couldn't think of a joke."

    # Programming Joke
    if "programming joke" in message_lower or "coding joke" in message_lower:
        j = random.choice(programming_jokes)
        return f"😂 <b>Programming Joke</b><br><br>🤣 {j['setup']}<br><br>💬 {j['punchline']}"

    # Dad Joke
    if "dad joke" in message_lower or "funny joke" in message_lower:
        return f"😂 <b>Dad Joke</b><br><br>🤣 {random.choice(dad_jokes)}"

    # Riddle
    if "riddle" in message_lower or "brain teaser" in message_lower:
        r = random.choice(riddles)
        return f"🧠 <b>Riddle</b><br><br>❓ {r['question']}<br><br>💡 <b>Answer:</b> {r['answer']}"

    # Pickup line
    if "pickup line" in message_lower or "pick up line" in message_lower or "flirt" in message_lower:
        return f"❤️ <b>Pickup Line</b><br><br>😘 {random.choice(pickup_lines)}"

    # Roast
    if "roast me" in message_lower or "roast" in message_lower:
        return f"🔥 <b>Roast</b><br><br>😂 {random.choice(roasts)}"

    # Truth / Dare
    if message_lower in ["truth", "truth question", "give me a truth"]:
        return f"🎲 <b>Truth</b><br><br>🤔 {random.choice(truths)}"
    if message_lower in ["dare", "give me a dare", "dare challenge"]:
        return f"🎯 <b>Dare</b><br><br>😈 {random.choice(dares)}"

    # Would You Rather
    if "would you rather" in message_lower or message_lower in ["wyr", "would"]:
        return f"🎉 <b>Would You Rather</b><br><br>🤔 {random.choice(would_you_rather)}"

    # Motivation & Quotes
    if "motivation" in message_lower or "motivate me" in message_lower:
        return f"🌟 <b>Daily Motivation</b><br><br>💪 {random.choice(motivations)}"
    if "quote" in message_lower or "quote of the day" in message_lower:
        return f"💬 <b>Inspirational Quote</b><br><br>📜 {random.choice(quotes)}"
    if "compliment" in message_lower or "compliment me" in message_lower:
        return f"🎁 <b>Compliment</b><br><br>😊 {random.choice(compliments)}"

    # Teaser / Coin / Dice / 8-Ball
    if "teaser" in message_lower:
        return f"🤯 <b>Brain Teaser</b><br><br>🧩 {random.choice(brain_teasers)}"
    if "flip a coin" in message_lower or "coin toss" in message_lower or message_lower == "coin":
        res = random.choice(["🪙 Heads", "🪙 Tails"])
        return f"🪙 <b>Coin Toss</b><br><br>🎉 <b>{res}</b>"
    if "roll dice" in message_lower or "roll a dice" in message_lower or message_lower == "dice":
        n = random.randint(1, 6)
        d = {1: "⚀", 2: "⚁", 3: "⚂", 4: "⚃", 5: "⚄", 6: "⚅"}
        return f"🎲 <b>Dice Roller</b><br><br>🎉 You rolled: {d[n]} <b>{n}</b>"
    if "magic 8 ball" in message_lower or "8 ball" in message_lower:
        return f"🎱 <b>Magic 8 Ball</b><br><br>🔮 {random.choice(magic_8_ball)}"

    # Excuse / Challenge / Food
    if "excuse" in message_lower:
        return f"🙈 <b>Excuse Generator</b><br><br>📝 {random.choice(excuses)} {random.choice(excuse_endings)}"
    if "challenge" in message_lower:
        return f"🎮 <b>Challenge Accepted!</b><br><br>🏆 {random.choice(gamer_challenges)}"
    if "hungry" in message_lower or "food suggestion" in message_lower or "what should i eat" in message_lower:
        return f"🍕 <b>Food Suggestion</b><br><br>🍽 Recommendation: <b>{random.choice(foods)}</b><br><br>{random.choice(food_endings)}"

    return None


# ---------------- CHAT ROUTE ---------------- #
@app.route("/")
def home():
    return render_template("ai.html")

@app.route("/chat", methods=["POST"])
def chat_with_ai():
    data = request.json or {}
    user_message = data.get("message", "")

    def generate():
        quick = check_quick_reply(user_message)
        if quick is not None:
            yield quick
            return

        try:
            stream = chat(
                model=AI_MODEL,
                messages=[
                    {
                        "role": "system",
                        "content": "You are Jarvis AI, a helpful, friendly, and concise AI assistant."
                    },
                    {
                        "role": "user",
                        "content": user_message
                    }
                ],
                options={
                    "num_predict": 300,
                    "temperature": 0.7,
                    "top_p": 0.9
                },
                stream=True
            )
            for chunk in stream:
                content = chunk.get("message", {}).get("content", "")
                if content:
                    yield content
        except Exception as e:
            yield f"❌ Error communicating with Jarvis: {str(e)}"

    return Response(stream_with_context(generate()), mimetype="text/plain; charset=utf-8")


# ---------------- PDF UPLOAD ROUTE ---------------- #
@app.route("/upload_pdf", methods=["POST"])
def upload_pdf():
    if "pdf" not in request.files:
        return jsonify({"reply": "❌ No PDF Selected."})

    file = request.files["pdf"]
    if file.filename == "":
        return jsonify({"reply": "❌ Please choose a PDF."})

    filename = secure_filename(file.filename)
    filepath = os.path.join(app.config["UPLOAD_FOLDER"], filename)
    file.save(filepath)

    return jsonify({"reply": f"✅ PDF Uploaded Successfully!<br><br>📄 {filename}"})


# ---------------- WEATHER API ROUTE ---------------- #
@app.route("/weather", methods=["GET"])
def weather():
    city = request.args.get("city")
    if not city:
        return jsonify({"error": "City is required"}), 400

    url = (
        f"https://api.openweathermap.org/data/2.5/weather"
        f"?q={city}&appid={WEATHER_API_KEY}&units=metric"
    )
    response = requests.get(url)
    data = response.json()

    if response.status_code != 200:
        return jsonify(data), response.status_code

    return jsonify({
        "city": data["name"],
        "country": data["sys"]["country"],
        "temp": data["main"]["temp"],
        "feels_like": data["main"]["feels_like"],
        "humidity": data["main"]["humidity"],
        "wind": data["wind"]["speed"],
        "description": data["weather"][0]["description"],
        "icon": data["weather"][0]["icon"]
    })


# ---------------- RUN SERVER ---------------- #
if __name__ == "__main__":
    app.run(debug=True)