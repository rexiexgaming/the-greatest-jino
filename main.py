import sqlite3
import asyncio
import re
from telegram import ReplyKeyboardMarkup, Update
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    filters
)

# ================= CONFIG =================

TOKEN = "8523688074:AAFDOdAA55Bsk2m1f0KWvuzhJTA2ETSU7ko"
CHANNEL_ID = -1002894858341
ADD_PASSWORD = "nms43pass"
PASSWORD_BYPASS_USER_ID = 5581896830

# ================= DATABASE =================

conn = sqlite3.connect("database.db", check_same_thread=False)
cursor = conn.cursor()

# Write directly to the main database file instead of using WAL/SHM side files.
cursor.execute("PRAGMA journal_mode=DELETE")
cursor.execute("PRAGMA synchronous=FULL")
cursor.execute("PRAGMA temp_store=MEMORY")
cursor.execute("PRAGMA cache_size=-20000")


cursor.execute("""
CREATE TABLE IF NOT EXISTS items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    category TEXT,
    sub_category TEXT,
    button TEXT,
    type TEXT,
    value TEXT,
    date TEXT
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY
)
""")

cursor.execute("CREATE INDEX IF NOT EXISTS idx_items_cat_sub ON items(category, sub_category)")
cursor.execute("CREATE INDEX IF NOT EXISTS idx_items_button ON items(button)")
cursor.execute("CREATE INDEX IF NOT EXISTS idx_users_id ON users(user_id)")

conn.commit()

# ================= STATES =================

user_state = {}
add_state = {}
delete_state = {}
broadcast_state = {}

# ================= KEYBOARD =================

def build_keyboard(buttons, show_nav=True):
    keyboard = [[b] for b in buttons]

    if show_nav:
        keyboard.append(["🔙 رجوع"])
        keyboard.append(["🏠 الرئيسية"])

    return ReplyKeyboardMarkup(keyboard, resize_keyboard=True)


def has_admin_access(user_id: int, text: str | None = None) -> bool:
    return user_id == PASSWORD_BYPASS_USER_ID or text == ADD_PASSWORD

# ================= MAIN MENU =================

async def show_main(update):
    cursor.execute("""
        SELECT DISTINCT category
        FROM items
        ORDER BY category COLLATE NOCASE ASC
    """)
    categories = [r[0] for r in cursor.fetchall()]

    if not categories:
        await update.message.reply_text("⚠️ لا يوجد محتوى حالياً")
        return

    await update.message.reply_text(
        "اختر القسم 👇",
        reply_markup=build_keyboard(categories, show_nav=False)
    )

# ================= START =================

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id

    cursor.execute("INSERT OR IGNORE INTO users (user_id) VALUES (?)", (user_id,))
    if cursor.rowcount > 0:
        conn.commit()

    user_state[user_id] = "main"
    add_state.pop(user_id, None)
    delete_state.pop(user_id, None)
    broadcast_state.pop(user_id, None)

    await update.message.reply_text("❤️🥷اهلاً بيك يا دكتور انا جينو هكون مساعدك في الرحلة دي. لو احتاجت حاجة (ملخصات - اسئلة - تفريغات) هتلاقيني في الخدمة")

    await show_main(update)

# ================= COMMANDS ================

async def creator(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Dr/Beshoy Morkos")

async def main_channel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("MAIN CHANNEL-> https://t.me/ninjamedicalsquad43")

async def questions_channel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("QUESTIONS CHANNEL-> https://t.me/NMSmcq43mnu3")

async def website(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("OUR WEBSITE-> http://nms-med.web.app")

async def about(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("JINO is the bot of NMS MU 43 & MNU 3 who is your partner in your journey")

async def support(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("املأ الفورم ده -> https://forms.gle/zFV7SbTXvu3BHibZA")


# ================= ADD =================

async def add(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if has_admin_access(user_id):
        add_state[user_id] = {"step": "category"}
        await update.message.reply_text("اكتب اسم القسم:")
        return

    add_state[user_id] = {"step": "password"}
    await update.message.reply_text("🔐 ادخل الباسورد:")

# ================= DELETE =================

async def delete(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if has_admin_access(user_id):
        delete_state[user_id] = {"step": "category"}
        cursor.execute("""
            SELECT DISTINCT category
            FROM items
            ORDER BY category COLLATE NOCASE ASC
        """)
        categories = [r[0] for r in cursor.fetchall()]
        await update.message.reply_text(
            "اختر القسم 👇",
            reply_markup=build_keyboard(categories, show_nav=False)
        )
        return

    delete_state[user_id] = {"step": "password"}
    await update.message.reply_text("🔐 ادخل الباسورد للحذف:")

# ================= BROADCAST =================

async def broadcast(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if has_admin_access(user_id):
        broadcast_state[user_id] = {"step": "message"}
        await update.message.reply_text("✉️ اكتب رسالة التنبيه:")
        return

    broadcast_state[user_id] = {"step": "password"}
    await update.message.reply_text("🔐 ادخل الباسورد لإرسال التنبيه:")

# ================= RESET ALL =================

async def reset_all(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    password = " ".join(context.args).strip() if context.args else None

    if not has_admin_access(user_id, password):
        await update.message.reply_text("Access denied for /reset_all")
        return

    cursor.execute("DELETE FROM items")
    conn.commit()

    add_state.clear()
    delete_state.clear()
    broadcast_state.clear()

    for state_user_id in list(user_state.keys()):
        user_state[state_user_id] = "main"

    await update.message.reply_text(
        "All scientific bot data has been reset. Users list and /panel user count were kept."
    )

# ================= HANDLE =================

async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    text = update.message.text

    # ===== BROADCAST FLOW =====
    if user_id in broadcast_state:
        step = broadcast_state[user_id]["step"]

        if step == "password":
            if not has_admin_access(user_id, text):
                await update.message.reply_text("❌ باسورد غلط")
                del broadcast_state[user_id]
                return

            broadcast_state[user_id]["step"] = "message"
            await update.message.reply_text("✉️ اكتب رسالة التنبيه:")
            return


        elif step == "message":

            cursor.execute("SELECT user_id FROM users")
            users = cursor.fetchall()

            sent = 0
            msg = update.message
            blocked_users = []

            for u in users:
                try:
                    await context.bot.copy_message(
                        chat_id=u[0],
                        from_chat_id=update.effective_chat.id,
                        message_id=msg.message_id
                    )
                    sent += 1
                    await asyncio.sleep(0.03)

                except Exception as e:
                    if "bot was blocked" in str(e):
                        blocked_users.append((u[0],))
                    print("Broadcast error:", e)

            if blocked_users:
                cursor.executemany("DELETE FROM users WHERE user_id=?", blocked_users)
                conn.commit()

            del broadcast_state[user_id]
            await update.message.reply_text(f"✅ تم الإرسال إلى {sent} مستخدم")
            return
                  

# ===== ADD FLOW =====
    if user_id in add_state:
        step = add_state[user_id]["step"]

        if step == "password":
            if not has_admin_access(user_id, text):
                await update.message.reply_text("❌ باسورد غلط")
                del add_state[user_id]
                return

            add_state[user_id]["step"] = "category"
            await update.message.reply_text("اكتب اسم القسم:")
            return

        elif step == "category":
            add_state[user_id]["category"] = text
            add_state[user_id]["step"] = "sub"
            await update.message.reply_text("اكتب القسم الفرعي:")
            return

        elif step == "sub":
            add_state[user_id]["sub_category"] = text
            add_state[user_id]["step"] = "button"
            await update.message.reply_text("اكتب اسم الزر:")
            return

        elif step == "button":
            add_state[user_id]["button"] = text
            add_state[user_id]["step"] = "link"
            await update.message.reply_text("🔗 ابعت لينك الرسالة من التشانل:")
            return

        elif step == "link":

            if "t.me" not in text:
                await update.message.reply_text("❌ ابعت لينك رسالة صحيح.")
                return

            try:
                message_id = text.strip().split("/")[-1]
                message_id = int(message_id)
            except:
                await update.message.reply_text("❌ لم أستطع استخراج رقم الرسالة.")
                return

            cursor.execute("""
                INSERT INTO items (category, sub_category, button, type, value, date)
                VALUES (?, ?, ?, ?, ?, datetime('now'))
            """, (
                add_state[user_id]["category"],
                add_state[user_id]["sub_category"],
                add_state[user_id]["button"],
                "msg",
                str(message_id)
            ))

            conn.commit()
            del add_state[user_id]

            await update.message.reply_text("✅ تمت الإضافة")
            user_state[user_id] = "main"
            await show_main(update)
            return


    # ===== DELETE FLOW =====
    if user_id in delete_state:
        step = delete_state[user_id]["step"]

        if step == "password":
            if not has_admin_access(user_id, text):
                await update.message.reply_text("❌ باسورد غلط")
                del delete_state[user_id]
                return

            delete_state[user_id]["step"] = "category"
            cursor.execute("""
                SELECT DISTINCT category
                FROM items
                ORDER BY category COLLATE NOCASE ASC
            """)

            categories = [r[0] for r in cursor.fetchall()]
            await update.message.reply_text(
                "اختر القسم 👇",
                reply_markup=build_keyboard(categories, show_nav=False)
            )
            return

        elif step == "category":
            delete_state[user_id]["category"] = text
            delete_state[user_id]["step"] = "sub"

            cursor.execute("""
                SELECT DISTINCT sub_category
                FROM items
                WHERE category=?
                AND sub_category IS NOT NULL
                ORDER BY sub_category COLLATE NOCASE ASC
            """, (text,))

            subs = [r[0] for r in cursor.fetchall()]

            await update.message.reply_text(
                "اختر القسم الفرعي 👇",
                reply_markup=build_keyboard(subs, show_nav=False)
            )
            return

        elif step == "sub":
            delete_state[user_id]["sub_category"] = text
            delete_state[user_id]["step"] = "button"

            cursor.execute("""
                SELECT button
                FROM items
                WHERE category=? AND sub_category=?
                ORDER BY button COLLATE NOCASE ASC
            """, (delete_state[user_id]["category"], text))

            buttons = [r[0] for r in cursor.fetchall()]

            await update.message.reply_text(
                "اختر الزر للحذف 👇",
                reply_markup=build_keyboard(buttons, show_nav=False)
            )
            return

        elif step == "button":
            cursor.execute("""
                DELETE FROM items
                WHERE category=? AND sub_category=? AND button=?
            """, (
                delete_state[user_id]["category"],
                delete_state[user_id]["sub_category"],
                text
            ))
            conn.commit()
            del delete_state[user_id]

            await update.message.reply_text("🗑️ تم الحذف")
            user_state[user_id] = "main"
            await show_main(update)
            return


    # ===== NAVIGATION =====
    state = user_state.get(user_id, "main")

    if text == "🏠 الرئيسية":
        user_state[user_id] = "main"
        await show_main(update)
        return



    if text == "🔙 رجوع":
        if state.startswith("sub:"):
            parts = state.split(":")
            cat = parts[1]
            user_state[user_id] = f"cat:{cat}"

            cursor.execute("""
                SELECT DISTINCT sub_category
                FROM items
                WHERE category=?
                ORDER BY sub_category COLLATE NOCASE ASC
            """, (cat,))
            subs = [r[0] for r in cursor.fetchall()]

            await update.message.reply_text(
                "اختر المحتوى 👇",
                reply_markup=build_keyboard(subs)
            )
            return

        elif state.startswith("cat:"):
            user_state[user_id] = "main"
            await show_main(update)
            return

        else:
            await show_main(update)
            return
    

    if state == "main":
        cursor.execute("SELECT DISTINCT category FROM items ORDER BY category COLLATE NOCASE ASC")
        categories = [r[0] for r in cursor.fetchall()]
        if text not in categories:
            return

        user_state[user_id] = f"cat:{text}"

        cursor.execute("""
            SELECT DISTINCT sub_category
            FROM items
            WHERE category=?
            ORDER BY sub_category COLLATE NOCASE ASC
        """, (text,))
        subs = [r[0] for r in cursor.fetchall()]

        await update.message.reply_text(
            "اختر المحتوى 👇",
            reply_markup=build_keyboard(subs)
        )
        return

    if state.startswith("cat:"):
        cat = state.split(":")[1]

        cursor.execute("""
            SELECT DISTINCT sub_category
            FROM items
            WHERE category=?
            ORDER BY sub_category COLLATE NOCASE ASC
        """, (cat,))
        subs = [r[0] for r in cursor.fetchall()]

        if text not in subs:
            return

        user_state[user_id] = f"sub:{cat}:{text}"

        cursor.execute("""
            SELECT id, button, date
            FROM items
            WHERE category=? AND sub_category=?
        """, (cat, text))

        button_rows = cursor.fetchall()

        def smart_sort(item_row):
            item_id, name, created_at = item_row
            try:
                # Support prefixes like Lec6: ... and Week3: ...
                match = re.match(r"^\s*([A-Za-z]+)\s*(\d+)\s*:\s*(.+)$", name)
                if not match:
                    raise ValueError("unsupported title format")

                prefix = match.group(1).lower()
                item_number = int(match.group(2))
                title_part = match.group(3).strip()

                if "(" in title_part and ")" in title_part:
                    title = title_part.split("(")[0].strip()
                    part_number = int(title_part.split("(")[1].split(")")[0])
                    has_part = 1
                else:
                    title = title_part
                    part_number = 0
                    has_part = 0

                return (0, prefix, item_number, title.lower(), has_part, part_number, item_id)

            except:
                # Keep non-standard button names in their add order.
                return (1, created_at or "", item_id)

        button_rows.sort(key=smart_sort)
        buttons = [row[1] for row in button_rows]

        await update.message.reply_text(
            "اختر المحتوى 👇",
            reply_markup=build_keyboard(buttons)
        )
        return

    if state.startswith("sub:"):
        parts = state.split(":")
        cat = parts[1]
        sub = parts[2]

        cursor.execute("""
            SELECT value
            FROM items
            WHERE category=? AND sub_category=? AND button=?
        """, (cat, sub, text))
        result = cursor.fetchone()

        if result:
            try:
                await context.bot.forward_message(
                    chat_id=update.effective_chat.id,
                    from_chat_id=CHANNEL_ID,
                    message_id=int(result[0])
                )
            except:
                await update.message.reply_text("❌ الرسالة غير موجودة")

        return


# ===== panel =====
async def panel(update: Update, context: ContextTypes.DEFAULT_TYPE):

    cursor.execute("SELECT COUNT(*) FROM users")
    users_count = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM items")
    items_count = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(DISTINCT category) FROM items")
    categories_count = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(DISTINCT sub_category) FROM items")
    subs_count = cursor.fetchone()[0]

    text = f"""
📊 لوحة التحكم

👥 المستخدمين: {users_count}
📂 الأقسام: {categories_count}
📁 السكاشن: {subs_count}
📄 الملفات: {items_count}
"""

    await update.message.reply_text(text)
# ================= RUN =================

app = ApplicationBuilder().token(TOKEN).build()

app.add_handler(CommandHandler("start", start))
app.add_handler(CommandHandler("add", add))
app.add_handler(CommandHandler("delete", delete))
app.add_handler(CommandHandler("broadcast", broadcast))
app.add_handler(CommandHandler("reset_all", reset_all))
app.add_handler(CommandHandler("Creator", creator))
app.add_handler(CommandHandler("main_channel", main_channel))
app.add_handler(CommandHandler("questions_channel", questions_channel))
app.add_handler(CommandHandler("website", website))
app.add_handler(CommandHandler("about", about))
app.add_handler(CommandHandler("panel", panel))
app.add_handler(CommandHandler("support", support))
app.add_handler(
    MessageHandler(filters.ALL & ~filters.COMMAND, handle_text)
)

print("Bot running... 🔥")
app.run_polling()
