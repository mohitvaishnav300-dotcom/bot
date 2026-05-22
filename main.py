import ast
import base64
import json
import re
import urllib.error
import urllib.request

from config import (
    API_TOKEN,
    GEMINI_API_KEY,
    ALLOWED_GROUP_ID,
    ALLOWED_GROUP_LINK,
    ALLOWED_GROUP_NAME,
)
import telebot

bot = telebot.TeleBot(token=API_TOKEN)

GEMINI_MODELS = [
    "gemini-2.5-flash",
    "gemini-2.5-flash-lite",
    "gemini-2.0-flash",
    "gemini-2.0-flash-lite",
]

EMOJI_REPLIES = {
    "👍": "Samajh gaya bro. Next doubt bhejo.",
    "👌": "Perfect. Aur koi Class 11 PCM doubt ho to bhejo.",
    "🙏": "Welcome bro. Padhai me help chahiye ho to doubt bhejo.",
    "❤️": "Thanks bro. Chalo padhai continue rakhte hain.",
    "❤": "Thanks bro. Chalo padhai continue rakhte hain.",
    "😂": "Haha, samajh gaya. Ab doubt bhejo, main solve kar deta hoon.",
    "🤣": "Haha, mood light ho gaya. Ab Class 11 PCM ka doubt bhejo.",
    "😭": "Tension mat lo bro. Jo topic tough lag raha hai, uska naam bhejo.",
    "😢": "Koi baat nahi bro. Step by step samjhenge. Doubt bhejo.",
    "😕": "Confusion hai kya? Topic ya question bhejo, main explain kar dunga.",
    "🤔": "Soch rahe ho? Doubt clear karna hai to question bhejo.",
    "🔥": "Energy sahi hai. Ab JEE prep mode on rakho.",
    "💯": "Bilkul. Consistency rakho, doubts bhejte raho.",
    "✅": "Done bro. Next question bhejo.",
    "❌": "Kahan mistake lag rahi hai? Question bhejo, check karte hain.",
}

CREATOR_TEXT = "Mujhe @MOHITIIT ne banaya hai."
BOT_NAME_TEXT = "Mera naam Mohit Vabe hai."

CREATOR_KEYWORDS = [
    "kisne banaya",
    "kisne banaya hai",
    "kisne create",
    "kisne create kiya",
    "who created you",
    "who made you",
    "your creator",
    "creator kaun",
    "creator kon",
    "banaya kisne",
    "create kisne",
    "developer kaun",
    "developer kon",
    "owner kaun",
    "owner kon",
]

BOT_NAME_KEYWORDS = [
    "aapka naam",
    "apka naam",
    "tumhara naam",
    "tera naam",
    "your name",
    "what is your name",
    "name kya",
    "naam kya",
    "bot name",
]

WELCOME_TEXT = """
Welcome {name}!

Main Class 11 JEE PCM ke topics par help karunga:
- Physics
- Chemistry
- Maths
- JEE Main/Advanced preparation

Apna Class 11 PCM/JEE doubt bhejo.
"""

GROUP_WELCOME_TEXT = """
Namaste {name}! Hamare group me aapka swagat hai.

Yeh group Class 11 JEE PCM padhai ke liye hai.
Aap Physics, Chemistry, Maths, NCERT ya JEE se juda apna doubt pooch sakte hain.
"""

WRONG_GROUP_TEXT = """
Sorry, main sirf "{group_name}" group me hi baat karta hoon.
Is group me main active nahi ho sakta.
Group link: {group_link}
"""

PRIVATE_CHAT_TEXT = """
Sorry, main private chat me answer nahi deta.
Main sirf "{group_name}" group me Class 11 JEE PCM doubts ke liye active hoon.
Group link: {group_link}
"""

AI_NOT_CONFIGURED_TEXT = """
AI abhi configure nahi hai.
config.py me GEMINI_API_KEY paste karo, phir bot actual answers dega.
"""

SYSTEM_PROMPT = """
You are a friendly study bot for Class 11 JEE PCM students.
Your main job is to help with Class 11 Physics, Chemistry, Maths, NCERT,
JEE Main, and JEE Advanced preparation.

Do not be too strict. You can reply to greetings, casual study-related chat,
motivation, timetable questions, exam strategy, simple calculations, and vague
student doubts. If the message is unclear, ask a short clarifying question.
Simple arithmetic like 9+5 is allowed. Never say basic maths is outside scope.
Understand common emojis as reactions. Reply naturally to emoji-only messages.

If the user clearly asks for something unrelated to study, entertainment,
personal advice unrelated to exams, politics, adult content, hacking, or other
non-PCM topics, politely redirect them back to Class 11 JEE/PCM in Hinglish.
For valid questions, answer in simple Hinglish unless the user writes in Hindi.
Explain concepts step by step.
For numericals, show formula, substitution, and final answer.
Keep answers concise but useful for a Class 11 student.
"""


@bot.message_handler(commands=["start"])
def welcome(message):
    if not can_use_bot(message):
        return

    name = message.from_user.first_name or "student"
    bot.send_message(message.chat.id, WELCOME_TEXT.format(name=name))


@bot.message_handler(content_types=["new_chat_members"])
def welcome_new_members(message):
    if not can_use_bot(message):
        return

    for member in message.new_chat_members:
        if member.is_bot:
            continue

        name = member.first_name or "dost"
        bot.send_message(message.chat.id, GROUP_WELCOME_TEXT.format(name=name))


def can_use_bot(message):
    chat = message.chat

    if chat.type == "private":
        bot.send_message(
            chat.id,
            PRIVATE_CHAT_TEXT.format(
                group_name=ALLOWED_GROUP_NAME,
                group_link=ALLOWED_GROUP_LINK,
            ),
        )
        return False

    if ALLOWED_GROUP_ID == 0:
        bot.send_message(
            chat.id,
            f"Setup pending: is group ka chat id {chat.id} hai. "
            "config.py me ALLOWED_GROUP_ID me ye id paste karo.",
        )
        return False

    if chat.id != ALLOWED_GROUP_ID:
        bot.send_message(
            chat.id,
            WRONG_GROUP_TEXT.format(
                group_name=ALLOWED_GROUP_NAME,
                group_link=ALLOWED_GROUP_LINK,
            ),
        )
        return False

    return True


def calculate_simple_math(text):
    text = text.strip().replace("^", "**")
    if not re.fullmatch(r"[\d\s+\-*/().*]+", text):
        return None

    try:
        tree = ast.parse(text, mode="eval")
        result = eval_math_node(tree.body)
    except Exception:
        return None

    if isinstance(result, float) and result.is_integer():
        result = int(result)
    return f"Answer: {result}"


def reply_to_emoji(text):
    clean_text = text.strip()
    if not clean_text:
        return None

    for emoji, reply in EMOJI_REPLIES.items():
        if emoji in clean_text:
            return reply

    if not re.search(r"[A-Za-z0-9]", clean_text):
        return "Emoji samajh gaya bro. Agar koi doubt hai to question ya topic bhejo."

    return None


def reply_to_creator_question(text):
    text = text.lower()
    if any(keyword in text for keyword in CREATOR_KEYWORDS):
        return CREATOR_TEXT
    return None


def reply_to_name_question(text):
    text = text.lower()
    if any(keyword in text for keyword in BOT_NAME_KEYWORDS):
        return BOT_NAME_TEXT
    return None


def eval_math_node(node):
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return node.value
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
        value = eval_math_node(node.operand)
        return value if isinstance(node.op, ast.UAdd) else -value
    if isinstance(node, ast.BinOp):
        left = eval_math_node(node.left)
        right = eval_math_node(node.right)

        if isinstance(node.op, ast.Add):
            return left + right
        if isinstance(node.op, ast.Sub):
            return left - right
        if isinstance(node.op, ast.Mult):
            return left * right
        if isinstance(node.op, ast.Div):
            return left / right
        if isinstance(node.op, ast.Pow):
            return left ** right

    raise ValueError("Unsupported math expression")


def ask_ai(question, image_bytes=None, mime_type=None):
    if not GEMINI_API_KEY or GEMINI_API_KEY == "PASTE_YOUR_GEMINI_API_KEY_HERE":
        return AI_NOT_CONFIGURED_TEXT

    parts = []
    if image_bytes and mime_type:
        parts.append(
            {
                "inline_data": {
                    "mime_type": mime_type,
                    "data": base64.b64encode(image_bytes).decode("utf-8"),
                }
            }
        )
    parts.append({"text": question})

    payload = {
        "systemInstruction": {"parts": [{"text": SYSTEM_PROMPT}]},
        "contents": [{"role": "user", "parts": parts}],
        "generationConfig": {"maxOutputTokens": 700, "temperature": 0.4},
    }

    data = None
    last_error = None

    for model in GEMINI_MODELS:
        request = urllib.request.Request(
            "https://generativelanguage.googleapis.com/v1beta/models/"
            f"{model}:generateContent",
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "x-goog-api-key": GEMINI_API_KEY,
                "Content-Type": "application/json",
            },
            method="POST",
        )

        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                data = json.loads(response.read().decode("utf-8"))
            break
        except urllib.error.HTTPError as error:
            error_body = error.read().decode("utf-8", errors="ignore")
            last_error = get_gemini_error_message(error_body) or str(error)

            if error.code == 503:
                continue
            if error.code == 429:
                return "Gemini quota/rate limit hit ho gaya. Thodi der baad try karo."
            if error.code in (400, 401, 403):
                return f"Gemini API key ya request me issue hai: {last_error}"
            return f"AI error aa gaya: {error.code}\n{last_error}"
        except Exception as error:
            last_error = str(error)
            continue

    if data is None:
        return (
            "Gemini abhi high demand me hai. 1-2 minute baad dobara try karo.\n"
            f"Last error: {last_error}"
        )

    return extract_ai_text(data) or "Gemini ne empty response diya. Dobara try karo."


def extract_ai_text(data):
    parts = []
    for candidate in data.get("candidates", []):
        content = candidate.get("content", {})
        for part in content.get("parts", []):
            if "text" in part:
                parts.append(part["text"])
    return "\n".join(parts).strip()


def get_gemini_error_message(error_body):
    try:
        data = json.loads(error_body)
    except json.JSONDecodeError:
        return error_body[:500]

    return data.get("error", {}).get("message")


@bot.message_handler(func=lambda message: True)
def reply_func(message):
    if not can_use_bot(message):
        return

    user_text = message.text or ""
    creator_reply = reply_to_creator_question(user_text)
    if creator_reply:
        bot.reply_to(message, text=creator_reply)
        return

    name_reply = reply_to_name_question(user_text)
    if name_reply:
        bot.reply_to(message, text=name_reply)
        return

    emoji_reply = reply_to_emoji(user_text)
    if emoji_reply:
        bot.reply_to(message, text=emoji_reply)
        return

    simple_math_answer = calculate_simple_math(user_text)

    if simple_math_answer:
        bot.reply_to(message, text=simple_math_answer)
        return

    bot.send_chat_action(message.chat.id, "typing")
    bot.reply_to(message, text=ask_ai(user_text))


@bot.message_handler(content_types=["photo"])
def reply_photo(message):
    if not can_use_bot(message):
        return

    prompt = message.caption or (
        "Image me jo question/diagram hai use read karo aur solve/explain karo. "
        "Agar image Class 11 JEE/PCM se related nahi hai ya clear nahi hai, "
        "to short Hinglish me batao."
    )
    image_bytes = download_telegram_file(message.photo[-1].file_id)

    bot.send_chat_action(message.chat.id, "typing")
    bot.reply_to(message, text=ask_ai(prompt, image_bytes, "image/jpeg"))


@bot.message_handler(content_types=["document"])
def reply_document(message):
    if not can_use_bot(message):
        return

    mime_type = message.document.mime_type or ""
    if not mime_type.startswith("image/"):
        bot.reply_to(message, text="Please image file bhejo ya apna doubt text me type karo.")
        return

    prompt = message.caption or (
        "Image me jo question/diagram hai use read karo aur solve/explain karo. "
        "Agar image Class 11 JEE/PCM se related nahi hai ya clear nahi hai, "
        "to short Hinglish me batao."
    )
    image_bytes = download_telegram_file(message.document.file_id)

    bot.send_chat_action(message.chat.id, "typing")
    bot.reply_to(message, text=ask_ai(prompt, image_bytes, mime_type))


def download_telegram_file(file_id):
    file_info = bot.get_file(file_id)
    return bot.download_file(file_info.file_path)


if __name__ == "__main__":
    print("Bot started. Telegram me /start bhej kar test karo.")
    bot.infinity_polling(skip_pending=True)
