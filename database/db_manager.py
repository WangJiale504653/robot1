import sqlite3
import os
import json

class DatabaseManager:
    def __init__(self, db_path="data/bot_database.db"):
        current_dir = os.path.dirname(os.path.abspath(__file__))
        project_root = os.path.dirname(current_dir)
        self.db_path = os.path.join(project_root, db_path)
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        self._init_db()

    def get_user_words(self, user_id):
        """获取用户存储的所有单词"""
        with self._get_connection() as conn:
            cursor = conn.execute(
                "SELECT ru_word, zh_word FROM words WHERE user_id = ? ORDER BY word_id DESC",
                (user_id,)
            )
            return cursor.fetchall()

    def _get_connection(self):
        return sqlite3.connect(self.db_path)

    def _init_db(self):
        """核心：在一个方法里初始化所有表，并确保缩进正确"""
        with self._get_connection() as conn:
            # 1. 创建用户表
            conn.execute('''
                CREATE TABLE IF NOT EXISTS users (
                    user_id INTEGER PRIMARY KEY,
                    username TEXT,
                    first_name TEXT,
                    level TEXT DEFAULT '未设置'
                )
            ''')

            # 2. 创建单词表 (注意这要在 class 里的方法内，但不能在另一个方法内)
            conn.execute('''
                CREATE TABLE IF NOT EXISTS words (
                    word_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER,
                    ru_word TEXT,
                    zh_word TEXT,
                    FOREIGN KEY (user_id) REFERENCES users (user_id)
                )
            ''')
            conn.commit()

    def add_word(self, user_id, ru, zh):
        """保存新单词：确保这个方法和 _init_db 是平级的"""
        with self._get_connection() as conn:
            conn.execute(
                "INSERT INTO words (user_id, ru_word, zh_word) VALUES (?, ?, ?)",
                (user_id, ru, zh)
            )
            conn.commit()

    def save_user(self, user_id, username, first_name):
        with self._get_connection() as conn:
            conn.execute(
                "INSERT OR IGNORE INTO users (user_id, username, first_name) VALUES (?, ?, ?)",
                (user_id, username, first_name)
            )
            conn.commit()

    def update_user_level(self, user_id, level):
        """更新用户的俄语水平"""
        with self._get_connection() as conn:
            conn.execute(
                "UPDATE users SET level = ? WHERE user_id = ?",
                (level, user_id)
            )
            conn.commit()

    def get_user_level(self, user_id):
        """查询用户的俄语水平"""
        with self._get_connection() as conn:
            cursor = conn.execute("SELECT level FROM users WHERE user_id = ?", (user_id,))
            result = cursor.fetchone()
            return result[0] if result else "未记录"

    def _create_word_bank_table(self):
        """创建单词库表"""
        with self._get_connection() as conn:
            conn.execute('''
                   CREATE TABLE IF NOT EXISTS word_bank (
                       id INTEGER PRIMARY KEY AUTOINCREMENT,
                       russian TEXT NOT NULL,
                       chinese TEXT NOT NULL,
                       level TEXT DEFAULT 'A0'
                   )
               ''')
            conn.commit()

            cursor = conn.execute("SELECT COUNT(*) FROM word_bank")
            if cursor.fetchone()[0] == 0:
                self._load_words_from_json(conn)

    def _load_words_from_json(self, conn):
        """从 JSON 文件加载单词库"""
        project_root = os.path.dirname(os.path.dirname(self.db_path))
        json_path = os.path.join(project_root, 'word_bank.json')

        if not os.path.exists(json_path):
            print(f"⚠️ 未找到单词库文件: {json_path}")
            self._load_minimal_words(conn)
            return

        try:
            with open(json_path, 'r', encoding='utf-8') as f:
                words_data = json.load(f)

            count = 0
            for level, words in words_data.items():
                for word in words:
                    conn.execute('''
                           INSERT INTO word_bank (russian, chinese, level)
                           VALUES (?, ?, ?)
                       ''', (word['ru'], word['zh'], level))
                    count += 1

            conn.commit()
            print(f"✅ 从 word_bank.json 加载了 {count} 个单词")
        except Exception as e:
            print(f"❌ 加载 JSON 失败: {e}")
            self._load_minimal_words(conn)

    def _load_minimal_words(self, conn):
        """最小备用单词库"""
        minimal_words = [
            ("Привет", "你好", "A0"),
            ("Спасибо", "谢谢", "A0"),
            ("Пока", "再见", "A0"),
            ("Как дела?", "你好吗", "A1"),
            ("Любовь", "爱", "A2"),
        ]
        for ru, zh, lvl in minimal_words:
            conn.execute('''
                   INSERT INTO word_bank (russian, chinese, level)
                   VALUES (?, ?, ?)
               ''', (ru, zh, lvl))
        conn.commit()
        print("✅ 加载了备用单词库")

    def ensure_word_bank(self):
        """确保单词库表存在"""
        self._create_word_bank_table()

    def get_random_words(self, count=50, level=None):
        """从单词库随机获取指定数量的单词"""
        self.ensure_word_bank()
        with self._get_connection() as conn:
            if level and level != '未设置':
                cursor = conn.execute('''
                       SELECT russian, chinese FROM word_bank 
                       WHERE level = ?
                       ORDER BY RANDOM() LIMIT ?
                   ''', (level, count))
            else:
                cursor = conn.execute('''
                       SELECT russian, chinese FROM word_bank 
                       ORDER BY RANDOM() LIMIT ?
                   ''', (count,))
            return cursor.fetchall()

    def get_word_count_by_level(self, level):
        """获取某个等级有多少单词"""
        if level == '未设置':
            return 0
        self.ensure_word_bank()
        with self._get_connection() as conn:
            cursor = conn.execute('SELECT COUNT(*) FROM word_bank WHERE level = ?', (level,))
            return cursor.fetchone()[0]