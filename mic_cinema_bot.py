from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, CallbackQueryHandler, ContextTypes, filters, ConversationHandler
import json, os
from threading import Thread
from http.server import HTTPServer, BaseHTTPRequestHandler

users = {}
rooms = {}
user_counter = 1

if os.path.exists("mic_data.json"):
    try:
        data = json.load(open("mic_data.json"))
        users = {int(k): v for k, v in data.get("users", {}).items()}
        rooms = data.get("rooms", {})
        user_counter = data.get("counter", 1)
    except:
        pass

def save():
    json.dump({"users": users, "rooms": rooms, "counter": user_counter}, open("mic_data.json", "w"))

ASK_NAME = 1
ASK_PHONE = 2

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"MicCinema Bot is running")
    def log_message(self, *args):
        pass

def keep_alive():
    port = int(os.environ.get("PORT", 10000))
    Thread(target=lambda: HTTPServer(("0.0.0.0", port), Handler).serve_forever(), daemon=True).start()

def main_menu():
    keyboard = [
        [InlineKeyboardButton("Create Room", callback_data="create")],
        [InlineKeyboardButton("Join Room", callback_data="ask_join")],
        [InlineKeyboardButton("My Rooms", callback_data="my_rooms")],
        [InlineKeyboardButton("My ID", callback_data="my_id")],
    ]
    return InlineKeyboardMarkup(keyboard)

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if user_id in users:
        await update.message.reply_text(
            "Welcome back " + users[user_id]["name"] + " Your ID: " + users[user_id]["mic_id"],
            reply_markup=main_menu()
        )
        return ConversationHandler.END
    await update.message.reply_text("Welcome to Mic Cinema. What is your name?")
    return ASK_NAME

async def ask_name(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["name"] = update.message.text.strip()
    await update.message.reply_text("Nice to meet you, " + context.user_data["name"] + " Enter your phone number here:")
    return ASK_PHONE

async def ask_phone(update: Update, context: ContextTypes.DEFAULT_TYPE):
    global user_counter
    user_id = update.effective_user.id
    phone = update.message.text.strip()
    clean_phone = phone.replace("+", "").replace(" ", "").replace("-", "")
    if not clean_phone.isdigit() or len(clean_phone) < 10:
        await update.message.reply_text("That does not look like a phone number. Please enter your phone number here, e.g. 08031234567:")
        return ASK_PHONE
    mic_id = "MIC-" + str(user_counter).zfill(4)
    user_counter = user_counter + 1
    users[user_id] = {"name": context.user_data["name"], "phone": phone, "mic_id": mic_id}
    save()
    await update.message.reply_text(
        "Registration complete. Name: " + context.user_data["name"] + " Phone: " + phone + " Your Mic Cinema ID: " + mic_id,
        reply_markup=main_menu()
    )
    return ConversationHandler.END

async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    data = query.data
    if user_id not in users:
        await query.edit_message_text("Please do /start first to register.")
        return
    mic_id = users[user_id]["mic_id"]

    if data == "create":
        permanent_code = "CINEMA-" + mic_id
        if permanent_code not in rooms:
            rooms[permanent_code] = {"host": user_id, "members": [user_id], "file_id": None, "title": "My Cinema"}
            save()
            context.user_data["room"] = permanent_code
            context.user_data["is_host"] = True
            await query.edit_message_text(
                "Your Permanent Room Created. Code: " + permanent_code + " You can reuse this code anytime. Now send your movie video here.",
                reply_markup=main_menu()
            )
        else:
            kb = [
                [InlineKeyboardButton("Reuse " + permanent_code, callback_data="reuse_" + permanent_code)],
                [InlineKeyboardButton("Create New Room", callback_data="create_new")],
            ]
            await query.edit_message_text(
                "You already have a permanent room: " + permanent_code + " What do you want to do?",
                reply_markup=InlineKeyboardMarkup(kb)
            )

    elif data == "create_new":
        count = 2
        new_code = "CINEMA-" + mic_id + "-" + str(count)
        while new_code in rooms:
            count = count + 1
            new_code = "CINEMA-" + mic_id + "-" + str(count)
        rooms[new_code] = {"host": user_id, "members": [user_id], "file_id": None, "title": "My Cinema"}
        save()
        context.user_data["room"] = new_code
        context.user_data["is_host"] = True
        await query.edit_message_text("New Room Created: " + new_code + " Now send your movie video here.", reply_markup=main_menu())

    elif data.startswith("reuse_"):
        code = data.replace("reuse_", "")
        context.user_data["room"] = code
        context.user_data["is_host"] = True
        await query.edit_message_text("Reusing Room: " + code + " Send a new movie, or tap PLAY if movie is already there.", reply_markup=main_menu())

    elif data == "my_rooms":
        my = [c for c, r in rooms.items() if r["host"] == user_id]
        if not my:
            await query.edit_message_text("You have no rooms yet. Tap Create Room.", reply_markup=main_menu())
        else:
            text = "Your Rooms (Permanent): " + ", ".join(my)
            await query.edit_message_text(text, reply_markup=main_menu())

    elif data == "my_id":
        u = users[user_id]
        await query.edit_message_text("Your Profile Name: " + u["name"] + " Phone: " + u["phone"] + " ID: " + u["mic_id"], reply_markup=main_menu())

    elif data == "ask_join":
        await query.edit_message_text("To join a room, type: /join CINEMA-MIC0001 Replace with the host room code.", reply_markup=main_menu())

    elif data == "play" or data == "pause":
        code = context.user_data.get("room")
        room = rooms.get(code)
        if not room or query.from_user.id != room["host"]:
            await query.edit_message_text("Only Host can control.")
            return
        if not room.get("file_id"):
            await query.edit_message_text("No movie in this room yet. Host should upload a movie first.")
            return
        if data == "play":
            text = "Host pressed PLAY - Play now"
            kb = [[InlineKeyboardButton("PAUSE", callback_data="pause")]]
        else:
            text = "Host pressed PAUSE - Pause now"
            kb = [[InlineKeyboardButton("PLAY", callback_data="play")]]
        for mid in room["members"]:
            try:
                await context.bot.send_video(mid, room["file_id"], caption=text, reply_markup=InlineKeyboardMarkup(kb))
            except:
                pass

async def join_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("Use: /join CINEMA-MIC-0001")
        return
    typed = context.args[0].upper().strip()
    typed_clean = typed.replace("-", "").replace(" ", "").replace("_", "")
    found_code = None
    for code in rooms.keys():
        code_clean = code.replace("-", "").replace(" ", "").replace("_", "")
        if code_clean == typed_clean:
            found_code = code
            break
        if code_clean == "CINEMA" + typed_clean:
            found_code = code
            break
    if found_code is None:
        await update.message.reply_text("Room not found. Check the code. Example: /join CINEMA-MIC-0001")
        return
    code = found_code
    if update.effective_user.id not in rooms[code]["members"]:
        rooms[code]["members"].append(update.effective_user.id)
    save()
    context.user_data["room"] = code
    context.user_data["is_host"] = False
    await update.message.reply_text("You joined " + code + " Waiting for Host to start...")

async def receive_video(update: Update, context: ContextTypes.DEFAULT_TYPE):
    code = context.user_data.get("room")
    if not code or not context.user_data.get("is_host"):
        await update.message.reply_text("Only Host can upload. Tap Create Room first.")
        return
    rooms[code]["file_id"] = update.message.video.file_id
    rooms[code]["title"] = "Movie"
    save()
    kb = [[InlineKeyboardButton("PLAY", callback_data="play")]]
    await update.message.reply_text("Movie saved to " + code + " Share code: " + code + " Tap PLAY when everyone is in.", reply_markup=InlineKeyboardMarkup(kb))

TOKEN = os.environ.get("BOT_TOKEN", "YOUR_BOT_TOKEN")
app = ApplicationBuilder().token(TOKEN).build()

conv = ConversationHandler(
    entry_points=[CommandHandler("start", start)],
    states={
        ASK_NAME: [MessageHandler(filters.TEXT & ~filters.COMMAND, ask_name)],
        ASK_PHONE: [MessageHandler(filters.TEXT & ~filters.COMMAND, ask_phone)],
    },
    fallbacks=[]
)

app.add_handler(conv)
app.add_handler(CallbackQueryHandler(button_handler))
app.add_handler(CommandHandler("join", join_cmd))
app.add_handler(MessageHandler(filters.VIDEO, receive_video))

print("Mic Cinema Bot is running...")
keep_alive()
app.run_polling()
