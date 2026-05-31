import telebot
from telebot import types
from database.db_manager import DatabaseManager

# 负责人 Token
TOKEN = '8712720637:AAE-ZK-13eC5x5eatyf_NWr8c1JhpIJ_Cf4'

class RusHelperBot:
    def __init__(self):
        self.bot = telebot.TeleBot(TOKEN)
        self.db = DatabaseManager()
        # 用于记录用户状态：{user_id: 'AWAITING_WORD'}
        self.user_states = {}
        self.temp_study_data = {}
        self._setup_handlers()

    def _setup_handlers(self):
        # --- [0] 公共逻辑提取：展示生词本 ---
        def show_my_vocabulary(chat_id, user_id):
            words = self.db.get_user_words(user_id)
            if not words:
                self.bot.send_message(chat_id, "您的生词本还是空的哦，快去添加吧！")
            else:
                response = "📖 --- 您的生词本 --- 📖\n\n"
                for i, (ru, zh) in enumerate(words, 1):
                    response += f"{i}. 🇷🇺 {ru}  ➡️  🇨🇳 {zh}\n"
                self.bot.send_message(chat_id, response)

        # --- [1] 指令处理器 ---

        # 新增指令查看
        @self.bot.message_handler(commands=['view_words'])
        def handle_view_cmd(message):
            show_my_vocabulary(message.chat.id, message.from_user.id)

        @self.bot.message_handler(commands=['start'])
        def send_welcome(message):
            user = message.from_user
            self.db.save_user(user.id, user.username, user.first_name)
            self.bot.reply_to(message, f"你好，{user.first_name}！我是俄语助手机器人。\n输入 /help 查看主菜单。")

        @self.bot.message_handler(commands=['help'])
        def handle_help(message):
            markup = types.InlineKeyboardMarkup(row_width=2)
            btn_lang = types.InlineKeyboardButton("🌐 语言设置", callback_data="set_lang")
            btn_level = types.InlineKeyboardButton("📊 我的水平", callback_data="show_level_menu")
            btn_add = types.InlineKeyboardButton("➕ 生词本", callback_data="add_word_start")
            btn_view = types.InlineKeyboardButton("📖 查看生词本", callback_data="view_words")
            btn_help = types.InlineKeyboardButton("❓ 获取帮助", callback_data="get_help")
            btn_study = types.InlineKeyboardButton("📚 单词学习", callback_data="study_words")

            # 按钮一次性添加完成
            markup.add(btn_lang, btn_level, btn_add, btn_view, btn_help,btn_study)
            self.bot.send_message(message.chat.id, "--- 🤖 机器人功能菜单 ---", reply_markup=markup)

        @self.bot.message_handler(commands=['level'])
        def quick_check_level(message):
            level = self.db.get_user_level(message.from_user.id)
            self.bot.reply_to(message, f"🔍 您当前的记录水平为：{level}")

        @self.bot.message_handler(commands=['cancel'])
        def handle_cancel(message):
            self.user_states[message.from_user.id] = None
            self.bot.reply_to(message, "已退出当前状态。")

        # --- [2] 按钮回调处理器 ---

        @self.bot.callback_query_handler(func=lambda call: True)
        def callback_inline(call):
            user_id = call.from_user.id

            if call.data == "show_level_menu":
                self.bot.answer_callback_query(call.id)
                level = self.db.get_user_level(user_id)
                markup = types.InlineKeyboardMarkup()
                markup.add(
                    types.InlineKeyboardButton("小白 A0", callback_data="setlv_A0"),
                    types.InlineKeyboardButton("初级 A1", callback_data="setlv_A1"),
                    types.InlineKeyboardButton("中级 A2", callback_data="setlv_A2")
                )
                self.bot.send_message(call.message.chat.id, f"您当前等级：{level}\n请选择修改：", reply_markup=markup)

            elif call.data.startswith("setlv_"):
                new_level = call.data.split("_")[1]
                self.db.update_user_level(user_id, new_level)
                self.bot.answer_callback_query(call.id, "成功！")
                self.bot.edit_message_text(f"✅ 等级已设为：{new_level}", call.message.chat.id, call.message.message_id)

            elif call.data == "add_word_start":
                self.bot.answer_callback_query(call.id)
                self.user_states[user_id] = 'AWAITING_WORD'
                self.bot.send_message(call.message.chat.id,
                                      "请输入要添加的单词，格式为：\n俄语,中文\n(例如: Привет,你好)\n退出请发 /cancel")


            elif call.data == "set_lang":

                self.bot.answer_callback_query(call.id)

                # 修正了引号闭合问题，并使用 \n 换行让手机端显示更整齐

                notice_text = (

                    "🌐 语言设置 / Language Settings\n\n"

                    "目前仅支持中文，英语模块开发中。\n"

                    "Current version: Chinese only. English support coming soon!"

                )

                self.bot.send_message(call.message.chat.id, notice_text)

            elif call.data == "view_words":
                self.bot.answer_callback_query(call.id)
                # 修正：直接调用公共函数
                show_my_vocabulary(call.message.chat.id, user_id)

            elif call.data == "get_help":
                self.bot.answer_callback_query(call.id)
                self.bot.send_message(call.message.chat.id, "我是你的俄语助手。发中文复读，发英文拦截。")

            elif call.data == "study_words":
                self.bot.answer_callback_query(call.id)

                user_level = self.db.get_user_level(user_id)

                if user_level == '未设置' or self.db.get_word_count_by_level(user_level) < 10:
                    words = self.db.get_random_words(50)
                    level_info = "（使用全部词库）"
                else:
                    words = self.db.get_random_words(50, user_level)
                    level_info = f"（根据您的 {user_level} 等级推荐）"

                if not words:
                    self.bot.send_message(call.message.chat.id, "📚 单词库暂时为空，请联系管理员。")
                    return

                self.temp_study_data[user_id] = words

                page_size = 10
                total_pages = (len(words) + page_size - 1) // page_size

                response = f"📖 --- 单词学习 {level_info} --- 📖\n\n"
                response += f"📚 第 1/{total_pages} 页\n"
                response += "─" * 20 + "\n"

                for i, (ru, zh) in enumerate(words[:10], 1):
                    response += f"{i}. 🇷🇺 {ru}  →  🇨🇳 {zh}\n"

                response += "\n💡 点击下方按钮翻页"

                markup = types.InlineKeyboardMarkup(row_width=2)
                if total_pages > 1:
                    markup.add(types.InlineKeyboardButton("下一页 ▶️", callback_data="study_page_1"))
                markup.add(types.InlineKeyboardButton("🔙 返回菜单", callback_data="back_to_menu"))

                self.bot.send_message(call.message.chat.id, response, reply_markup=markup)

            elif call.data.startswith("study_page_"):
                self.bot.answer_callback_query(call.id)
                page_num = int(call.data.split("_")[2])

                if user_id not in self.temp_study_data:
                    self.bot.send_message(call.message.chat.id, "会话已过期，请重新开始学习。")
                    return

                words = self.temp_study_data[user_id]
                page_size = 10
                total_pages = (len(words) + page_size - 1) // page_size

                start = page_num * page_size
                end = min(start + page_size, len(words))
                page_words = words[start:end]

                response = f"📖 --- 单词学习 --- 📖\n\n"
                response += f"📚 第 {page_num + 1}/{total_pages} 页\n"
                response += "─" * 20 + "\n"

                for i, (ru, zh) in enumerate(page_words, start + 1):
                    response += f"{i}. 🇷🇺 {ru}  →  🇨🇳 {zh}\n"

                response += "\n💡 点击下方按钮翻页"

                markup = types.InlineKeyboardMarkup(row_width=2)
                if page_num > 0:
                    markup.add(types.InlineKeyboardButton("◀️ 上一页", callback_data=f"study_page_{page_num - 1}"))
                if page_num < total_pages - 1:
                    markup.add(types.InlineKeyboardButton("下一页 ▶️", callback_data=f"study_page_{page_num + 1}"))
                markup.add(types.InlineKeyboardButton("🔙 返回菜单", callback_data="back_to_menu"))

                self.bot.edit_message_text(response, call.message.chat.id, call.message.message_id, reply_markup=markup)

            elif call.data == "back_to_menu":
                self.bot.answer_callback_query(call.id)
                markup = types.InlineKeyboardMarkup(row_width=2)
                btn_lang = types.InlineKeyboardButton("🌐 语言设置", callback_data="set_lang")
                btn_level = types.InlineKeyboardButton("📊 我的水平", callback_data="show_level_menu")
                btn_add = types.InlineKeyboardButton("➕ 生词本", callback_data="add_word_start")
                btn_view = types.InlineKeyboardButton("📖 查看生词本", callback_data="view_words")
                btn_help = types.InlineKeyboardButton("❓ 获取帮助", callback_data="get_help")
                btn_study = types.InlineKeyboardButton("📚 单词学习", callback_data="study_words")
                markup.add(btn_lang, btn_level, btn_add, btn_view, btn_help, btn_study)

                try:
                    self.bot.edit_message_text("--- 🤖 机器人功能菜单 ---", call.message.chat.id,
                                               call.message.message_id, reply_markup=markup)
                except:
                    self.bot.send_message(call.message.chat.id, "--- 🤖 机器人功能菜单 ---", reply_markup=markup)

        # --- [3] 普通文本处理器 ---

        @self.bot.message_handler(func=lambda message: True)
        def handle_text(message):
            user_id = message.from_user.id
            text = message.text

            # A. 状态检查：是否在录入单词
            if self.user_states.get(user_id) == 'AWAITING_WORD':
                try:
                    parts = text.replace('，', ',').split(',')
                    if len(parts) == 2:
                        ru, zh = parts[0].strip(), parts[1].strip()
                        self.db.add_word(user_id, ru, zh)
                        self.user_states[user_id] = None  # 录入完重置状态
                        self.bot.reply_to(message, f"✅ 成功录入生词本：\n俄语：{ru}\n中文：{zh}")
                    else:
                        self.bot.reply_to(message, "⚠️ 格式错误！请按“俄语,中文”发送。退出请发 /cancel")
                except Exception:
                    self.bot.reply_to(message, "保存出错，请检查数据库配置。")
                return

            # B. 指令拦截
            if text.startswith('/'):
                return

            # C. 英语拦截与复读
            has_english = any('a' <= c.lower() <= 'z' for c in text)
            if has_english:
                self.bot.reply_to(message, "暂不支持纯英语交流哦。")
            else:
                self.bot.reply_to(message, text)

    def start(self):
        print(">>> 俄语助手已启动，正在监听...")
        self.bot.infinity_polling()

if __name__ == "__main__":
    my_bot = RusHelperBot()
    my_bot.bot.remove_webhook()
    my_bot.start()