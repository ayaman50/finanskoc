"""
Mobil Bütçe ve Finans Koçu (Mobile Budget & Finance Coach)
Tek dosya Flet + SQLite Uygulaması
Flet 1.0+ (ft.Alignment / ft.Border / ft.Padding / ft.NavigationBarDestination / ft.Button) ve eski sürümlerle %100 uyumludur.
"""
import flet as ft
import sqlite3
import datetime
import calendar
import random

import os
import sys as _sys
# Tarayıcıda (flet build web / Pyodide) çalışırken thread, soket ve alt süreç yoktur
IS_PYODIDE = _sys.platform == "emscripten"

# Veritabanı Dosyası (Android APK ve Masaüstü Tam Uyumlu - Her zaman uygulama klasörünü baz alır)
_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
_STORAGE_DIR = os.environ.get("FLET_APP_STORAGE_DATA") or os.environ.get("FLET_APP_STORAGE_TEMP") or _SCRIPT_DIR
os.makedirs(_STORAGE_DIR, exist_ok=True)
DB_NAME = os.path.join(_STORAGE_DIR, "budget.db")

# --- FLET SÜRÜM UYUMLULUK KATMANI ---
class SafeIcons:
    def __getattr__(self, name: str):
        if hasattr(ft, "Icons"):
            icons_obj = getattr(ft, "Icons")
            try:
                val = getattr(icons_obj, name)
                if val is not None:
                    return val
            except (AttributeError, KeyError):
                pass
        if hasattr(ft, "icons"):
            icons_obj = getattr(ft, "icons")
            try:
                val = getattr(icons_obj, name)
                if val is not None:
                    return val
            except (AttributeError, KeyError):
                pass
        return name.lower()

Icons = SafeIcons()

class SafeAlignment:
    def __getattr__(self, name: str):
        if hasattr(ft, "Alignment"):
            align_cls = getattr(ft, "Alignment")
            upper_name = name.upper()
            if hasattr(align_cls, upper_name):
                return getattr(align_cls, upper_name)
        if hasattr(ft, "alignment"):
            mod = getattr(ft, "alignment")
            if hasattr(mod, name.lower()):
                return getattr(mod, name.lower())
        coords = {
            "top_left": (-1.0, -1.0),
            "top_center": (0.0, -1.0),
            "top_right": (1.0, -1.0),
            "center_left": (-1.0, 0.0),
            "center": (0.0, 0.0),
            "center_right": (1.0, 0.0),
            "bottom_left": (-1.0, 1.0),
            "bottom_center": (0.0, 1.0),
            "bottom_right": (1.0, 1.0),
        }
        x, y = coords.get(name.lower(), (0.0, 0.0))
        if hasattr(ft, "Alignment"):
            return ft.Alignment(x, y)
        return (x, y)

align = SafeAlignment()

class SafeBorder:
    def all(self, width=1, color=None):
        if color is None:
            color = current_theme()["line"]
        if hasattr(ft, "Border") and hasattr(ft.Border, "all"):
            return ft.Border.all(width, color)
        elif hasattr(ft, "border") and hasattr(ft.border, "all"):
            return ft.border.all(width, color)
        return None

border = SafeBorder()

class SafePadding:
    def all(self, val):
        if hasattr(ft, "Padding") and hasattr(ft.Padding, "all"):
            return ft.Padding.all(val)
        elif hasattr(ft, "padding") and hasattr(ft.padding, "all"):
            return ft.padding.all(val)
        return val

    def symmetric(self, vertical=0, horizontal=0):
        if hasattr(ft, "Padding") and hasattr(ft.Padding, "symmetric"):
            return ft.Padding.symmetric(vertical=vertical, horizontal=horizontal)
        elif hasattr(ft, "padding") and hasattr(ft.padding, "symmetric"):
            return ft.padding.symmetric(vertical=vertical, horizontal=horizontal)
        return {"vertical": vertical, "horizontal": horizontal}

    def only(self, left=0, top=0, right=0, bottom=0):
        if hasattr(ft, "Padding") and hasattr(ft.Padding, "only"):
            return ft.Padding.only(left=left, top=top, right=right, bottom=bottom)
        elif hasattr(ft, "padding") and hasattr(ft.padding, "only"):
            return ft.padding.only(left=left, top=top, right=right, bottom=bottom)
        return {"left": left, "top": top, "right": right, "bottom": bottom}

pad = SafePadding()

def Button(text=None, **kwargs):
    """Flet 1.0 (ft.Button) ve Flet 0.x (ft.ElevatedButton) evrensel uyumluluk sarmalayıcısı"""
    import inspect
    btn_cls = getattr(ft, "ElevatedButton", None) or getattr(ft, "Button", None)
    if btn_cls is not None:
        sig_params = inspect.signature(btn_cls.__init__).parameters
        if "text" in sig_params:
            return btn_cls(text=text, **kwargs)
        if text is not None and "content" not in kwargs:
            kwargs["content"] = text
        return btn_cls(**kwargs)
    return ft.Text(text or "")

def TextButton(text=None, **kwargs):
    """Flet 1.0 ve Flet 0.x TextButton uyumluluk sarmalayıcısı"""
    import inspect
    if hasattr(ft, "TextButton"):
        sig_params = inspect.signature(ft.TextButton.__init__).parameters
        if "text" in sig_params:
            return ft.TextButton(text=text, **kwargs)
        if text is not None and "content" not in kwargs:
            kwargs["content"] = text
        return ft.TextButton(**kwargs)
    return Button(text=text, **kwargs)

def Option(key, text=None):
    """Flet 1.0 (ft.DropdownOption) ve Flet 0.x (ft.dropdown.Option) uyumluluğu"""
    if text is None:
        text = str(key)
    if hasattr(ft, "DropdownOption"):
        return ft.DropdownOption(key=str(key), text=str(text))
    elif hasattr(ft, "dropdown") and hasattr(ft.dropdown, "Option"):
        return ft.dropdown.Option(str(key), str(text))
    return str(key)

def NavDestination(**kwargs):
    """Flet 1.0 (ft.NavigationBarDestination) ve Flet 0.x (ft.NavigationDestination) uyumluluğu"""
    if hasattr(ft, "NavigationBarDestination"):
        return ft.NavigationBarDestination(**kwargs)
    elif hasattr(ft, "NavigationDestination"):
        return ft.NavigationDestination(**kwargs)
    return None


def init_db():
    conn = sqlite3.connect(DB_NAME)
    cur = conn.cursor()
    
    # 1. Hesaplar ve Kredi Kartları Tablosu (Hesap Kesim Günü ve Son Ödeme Günü Destekli)
    cur.execute("""
    CREATE TABLE IF NOT EXISTS accounts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        type TEXT NOT NULL, -- 'Nakit', 'Banka', 'Kredi Kartı'
        balance REAL NOT NULL DEFAULT 0.0,
        total_limit REAL NOT NULL DEFAULT 0.0,
        current_debt REAL NOT NULL DEFAULT 0.0, -- Taksitler dahil toplam kullanılan (bloke) limit / güncel borç
        period_debt REAL NOT NULL DEFAULT 0.0,  -- Sadece bu ay ödenecek dönem (ekstre) borcu
        cutoff_day INTEGER NOT NULL DEFAULT 15, -- Hesap Kesim Günü (1-31)
        due_day INTEGER NOT NULL DEFAULT 25,    -- Son Ödeme Günü (1-31)
        color TEXT DEFAULT '#2563EB',
        icon TEXT DEFAULT 'account_balance_wallet'
    )
    """)

    # Mevcut veritabanı için otomatik kolon yükseltmesi (Migration)
    for col_sql in [
        "ALTER TABLE accounts ADD COLUMN total_limit REAL NOT NULL DEFAULT 0.0",
        "ALTER TABLE accounts ADD COLUMN current_debt REAL NOT NULL DEFAULT 0.0",
        "ALTER TABLE accounts ADD COLUMN period_debt REAL NOT NULL DEFAULT 0.0",
        "ALTER TABLE accounts ADD COLUMN cutoff_day INTEGER NOT NULL DEFAULT 15",
        "ALTER TABLE accounts ADD COLUMN due_day INTEGER NOT NULL DEFAULT 25",
    ]:
        try:
            cur.execute(col_sql)
        except Exception:
            pass
    # Eski kredi kartlarında bakiye olarak girilmiş değerleri toplam limite aktar, bakiyeyi 0 yap (Limit kesinlikle nakit bakiye değildir)
    cur.execute("""
    UPDATE accounts 
    SET total_limit = balance, current_debt = 0.0, period_debt = 0.0, balance = 0.0 
    WHERE type = 'Kredi Kartı' AND total_limit = 0.0 AND balance > 0.0
    """)
    cur.execute("UPDATE accounts SET balance = 0.0 WHERE type = 'Kredi Kartı' AND balance != 0.0")
    
    # 2. İşlemler Tablosu (Taksit ve Ortak Harcama Destekli)
    cur.execute("""
    CREATE TABLE IF NOT EXISTS transactions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        account_id INTEGER,
        title TEXT NOT NULL,
        amount REAL NOT NULL,
        category TEXT NOT NULL,
        date TEXT NOT NULL, -- YYYY-MM-DD
        type TEXT NOT NULL, -- 'Gider', 'Gelir'
        total_installments INTEGER DEFAULT 1,
        installment_index INTEGER DEFAULT 1,
        parent_id INTEGER,
        is_shared INTEGER DEFAULT 0,
        shared_person_count INTEGER DEFAULT 1,
        my_share REAL DEFAULT 0.0,
        receivable_amount REAL DEFAULT 0.0,
        FOREIGN KEY (account_id) REFERENCES accounts(id)
    )
    """)
    
    # 3. Abonelikler / Düzenli Giderler Tablosu (Otomatik Ödeme Destekli)
    cur.execute("""
    CREATE TABLE IF NOT EXISTS subscriptions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        amount REAL NOT NULL,
        billing_day INTEGER NOT NULL, -- Ayın kaçıncı günü (1-31)
        category TEXT NOT NULL,
        account_id INTEGER,
        last_paid_month TEXT DEFAULT '', -- YYYY-MM formatında son otomatik ödeme ayı
        FOREIGN KEY (account_id) REFERENCES accounts(id)
    )
    """)
    try:
        cur.execute("ALTER TABLE subscriptions ADD COLUMN last_paid_month TEXT DEFAULT ''")
    except Exception:
        pass
    
    # 4. Alacak / Verecek (Ortak Harcama Bölüşümü)
    cur.execute("""
    CREATE TABLE IF NOT EXISTS receivables (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT NOT NULL,
        person_name TEXT NOT NULL,
        amount REAL NOT NULL,
        is_collected INTEGER DEFAULT 0,
        date TEXT NOT NULL
    )
    """)
    
    # 5. Birikim Hedefleri
    cur.execute("""
    CREATE TABLE IF NOT EXISTS savings_goals (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT NOT NULL,
        target_amount REAL NOT NULL,
        current_amount REAL NOT NULL DEFAULT 0.0,
        icon TEXT DEFAULT 'flag'
    )
    """)

    # 5B. Değerli Maden Takibi (Eski tablo uyumluluğu) ve 5C. Özel Yatırım Varlıkları Portföyü (Hisse, Fon, Kripto, Döviz, Altın/Gümüş, Gayrimenkul vb. - Fiyat Takipsiz, Sadece Miktar/Adet)
    cur.execute("""
    CREATE TABLE IF NOT EXISTS precious_metals (
        metal_type TEXT PRIMARY KEY,
        grams REAL NOT NULL DEFAULT 0.0,
        updated_at TEXT DEFAULT ''
    )
    """)
    cur.execute("""
    CREATE TABLE IF NOT EXISTS custom_investments (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,           -- Örn: THYAO Hisse, Eurobond, Gram Altın, Bitcoin, Kira Getirili Daire
        category TEXT NOT NULL,       -- Örn: Hisse Senedi, Yatırım Fonu, Kripto Varlık, Döviz / Eurobond, Değerli Maden, Gayrimenkul, Diğer Yatırım
        quantity REAL NOT NULL DEFAULT 0.0,
        unit TEXT NOT NULL DEFAULT 'Adet', -- Örn: Adet, Lot, Gram, Pay, USD, EUR, Kontrat
        updated_at TEXT DEFAULT ''
    )
    """)
    # Eğer daha önce precious_metals tablosuna girilmiş > 0 gram altın/gümüş varsa ve custom_investments boşsa otomatik taşı
    cur.execute("SELECT COUNT(*) FROM custom_investments")
    if (cur.fetchone()[0] or 0) == 0:
        cur.execute("SELECT metal_type, grams, updated_at FROM precious_metals WHERE grams > 0")
        for m_row in cur.fetchall():
            m_name = f"Gram {m_row[0]}"
            cur.execute(
                "INSERT INTO custom_investments (name, category, quantity, unit, updated_at) VALUES (?, 'Değerli Maden (Altın/Gümüş)', ?, 'Gram', ?)",
                (m_name, float(m_row[1] or 0.0), m_row[2] or "")
            )

    # 6. Uygulama Ayarları / Kurulum Durumu / Yatırım Havuzu & Gizlilik Modu
    cur.execute("""
    CREATE TABLE IF NOT EXISTS app_settings (
        key TEXT PRIMARY KEY,
        value TEXT
    )
    """)
    cur.execute("INSERT OR IGNORE INTO app_settings (key, value) VALUES ('investment_pool_balance', '0.0')")
    cur.execute("INSERT OR IGNORE INTO app_settings (key, value) VALUES ('privacy_mode', '0')")

    # 7. FinansKoç Asistan Botu Sohbet Geçmişi Tablosu (Offline NLP & Kalıcı Mesajlar)
    cur.execute("""
    CREATE TABLE IF NOT EXISTS assistant_messages (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        sender TEXT NOT NULL, -- 'user' veya 'bot'
        message TEXT NOT NULL,
        created_at TEXT NOT NULL
    )
    """)

    # 8. Kripto Cüzdan İzleme (yalnızca herkese açık adres; gizli anahtar ASLA saklanmaz)
    cur.execute("""
    CREATE TABLE IF NOT EXISTS crypto_wallets (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        label TEXT NOT NULL,
        address TEXT NOT NULL UNIQUE,
        network TEXT NOT NULL,           -- btc / evm / sol / tron
        holdings_json TEXT DEFAULT '[]',
        total_try REAL DEFAULT 0.0,
        updated_at TEXT DEFAULT '',
        last_error TEXT DEFAULT ''
    )
    """)
    
    # Varsayılan başlangıç verileri (yalnızca ilk kurulumda yüklenir)
    cur.execute("SELECT value FROM app_settings WHERE key = 'is_seeded'")
    seeded = cur.fetchone()
    if not seeded:
        cur.executemany("""
        INSERT INTO accounts (name, type, balance, total_limit, current_debt, period_debt, cutoff_day, due_day, color, icon) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, [
            ("Cüzdan (Nakit)", "Nakit", 1450.00, 0.0, 0.0, 0.0, 1, 10, "#10B981", "payments"),
            ("Garanti BBVA", "Banka", 18500.00, 0.0, 0.0, 0.0, 1, 10, "#0284C7", "account_balance"),
            ("İş Bankası Maximum", "Kredi Kartı", 0.0, 30000.00, 1200.00, 1200.00, 15, 25, "#6366F1", "credit_card")
        ])
        
        cur.executemany("""
        INSERT INTO subscriptions (name, amount, billing_day, category, account_id) VALUES (?, ?, ?, ?, ?)
        """, [
            ("Netflix Premium", 229.99, 14, "Eğlence", 3),
            ("Spotify Aile", 99.00, 20, "Müzik", 3),
            ("Ev İnterneti", 380.00, 25, "Fatura", 2),
            ("Kira & Aidat", 12500.00, 1, "Konut", 2)
        ])
        
        cur.executemany("""
        INSERT INTO savings_goals (title, target_amount, current_amount, icon) VALUES (?, ?, ?, ?)
        """, [
            ("Yeni Laptop", 45000.00, 31500.00, "laptop_mac"),
            ("Yaz Tatili Fonu", 25000.00, 12500.00, "beach_access"),
            ("Acil Durum Fonu", 50000.00, 48000.00, "shield")
        ])
        
        today = datetime.date.today().strftime("%Y-%m-%d")
        cur.executemany("""
        INSERT INTO transactions (account_id, title, amount, category, date, type, total_installments, installment_index, is_shared, my_share, receivable_amount) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, [
            (1, "Süpermarket Alışverişi", 840.0, "Market", today, "Gider", 1, 1, 0, 840.0, 0.0),
            (2, "Aylık Maaş Ödemesi", 42500.0, "Maaş", today, "Gelir", 1, 1, 0, 42500.0, 0.0),
            (3, "Restoran Akşam Yemeği", 1200.0, "Yeme & İçme", today, "Gider", 1, 1, 1, 400.0, 800.0)
        ])
        
        cur.execute("""
        INSERT INTO receivables (title, person_name, amount, is_collected, date) VALUES (?, ?, ?, ?, ?)
        """, ("Restoran Akşam Yemeği Payı", "Ahmet & Burak (2 kişi)", 800.0, 0, today))
        
        cur.execute("INSERT OR REPLACE INTO app_settings (key, value) VALUES ('is_seeded', '1')")
        
    conn.commit()
    conn.close()

init_db()

# Türkçe Takvim Sabitleri ve Tarih Yardımcıları
TURKISH_MONTHS = [
    "", "Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran",
    "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"
]
TURKISH_DAYS = ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar"]
TURKISH_DAYS_SHORT = ["Pzt", "Sal", "Çar", "Per", "Cum", "Cmt", "Paz"]

def format_turkish_date(d: datetime.date, include_day_name=True):
    month_name = TURKISH_MONTHS[d.month]
    if include_day_name:
        day_name = TURKISH_DAYS[d.weekday()]
        return f"{d.day} {month_name} {d.year}, {day_name}"
    return f"{d.day} {month_name} {d.year}"

# Gizlilik Modu (Maskeleme) ve Formatlayıcı Fonksiyonlar
PRIVACY_STATE = {"masked": False}

def load_privacy_state():
    try:
        conn = sqlite3.connect(DB_NAME)
        cur = conn.cursor()
        cur.execute("SELECT value FROM app_settings WHERE key = 'privacy_mode'")
        row = cur.fetchone()
        conn.close()
        PRIVACY_STATE["masked"] = bool(row and str(row[0]) == "1")
    except Exception:
        PRIVACY_STATE["masked"] = False
    return PRIVACY_STATE["masked"]

def set_privacy_state(masked: bool):
    PRIVACY_STATE["masked"] = bool(masked)
    try:
        conn = sqlite3.connect(DB_NAME)
        cur = conn.cursor()
        cur.execute("INSERT OR REPLACE INTO app_settings (key, value) VALUES ('privacy_mode', ?)", ("1" if masked else "0",))
        conn.commit()
        conn.close()
    except Exception:
        pass

# ==========================================
# KOYU / AÇIK TEMA (seçim SQLite app_settings tablosunda 'theme_mode' anahtarıyla saklanır)
# ==========================================
THEMES = {
    "dark": {
        "bg": "#0F172A", "card": "#1E293B", "card_alt": "#162032", "card_border": "#1E293B",
        "line": "#334155", "nav": "#0F172A",
        "text": "#F8FAFC", "text2": "#CBD5E1", "muted": "#94A3B8",
        "accent": "#10B981", "primary": "#4F46E5", "warning": "#F59E0B", "danger": "#EF4444", "gold": "#D4AF37",
        "ok_text": "#A7F3D0", "warn_text": "#FDE68A", "indigo_text": "#C7D2FE", "info": "#38BDF8", "indigo": "#818CF8",
    },
    "light": {
        "bg": "#F4F6F9", "card": "#FFFFFF", "card_alt": "#F1F5F9", "card_border": "#E2E8F0",
        "line": "#E2E8F0", "nav": "#FFFFFF",
        "text": "#0F172A", "text2": "#334155", "muted": "#475569",
        "accent": "#0F766E", "primary": "#4338CA", "warning": "#D97706", "danger": "#DC2626", "gold": "#B7791F",
        "ok_text": "#047857", "warn_text": "#92400E", "indigo_text": "#3730A3", "info": "#0284C7", "indigo": "#4F46E5",
    },
}
# Yılbaşı teması: "Gece Yarısı Geri Sayımı" (#0B132B #1C2541 #3A506B #F3C969 #F8F5E7) +
# "Kızılcık & Çam" (#C9363E kırmızı, #1F4D3A çam yeşili) paletlerinin birleşimi; logodaki altınla uyumlu.
THEMES["dark_ny"] = {
    "bg": "#0B132B", "card": "#1C2541", "card_alt": "#16203A", "card_border": "#2B3A5C",
    "line": "#3A506B", "nav": "#0B132B",
    "text": "#F8F5E7", "text2": "#E6DCC4", "muted": "#A9B4C8",
    "accent": "#2FA36B", "primary": "#C9363E", "warning": "#F59E0B", "danger": "#EF4444", "gold": "#F3C969",
    "ok_text": "#A7F3D0", "warn_text": "#FDE68A", "indigo_text": "#C7D2FE", "info": "#7FB7E6", "indigo": "#A5B4FC",
}
# Açık temanın yılbaşı hâli: kullanıcının açık paleti korunur, ana vurgu kızılcık kırmızısı ve altın olur
THEMES["light_ny"] = dict(THEMES["light"], primary="#B91C1C", gold="#B7791F", nav="#FFFFFF")
THEME_ORDER = ["dark", "light"]
THEME_NAMES = {"dark": "Koyu", "light": "Açık"}


def newyear_season_active(today=None) -> bool:
    """Yılbaşı süsleri her yıl 1 Aralık – 15 Ocak arasında Koyu ve Açık temada kendiliğinden açıktır (seçilmez)."""
    force = os.environ.get("FK_YILBASI")
    if force in ("0", "1"):
        return force == "1"
    d = today or datetime.date.today()
    return d.month == 12 or (d.month == 1 and d.day <= 15)
THEME_STATE = {"mode": "dark"}
# Yılbaşı açılış ekranı için gömülü logo (160 px PNG; APK ve masaüstünde ek dosya gerektirmez)
ICON_YILBASI_B64 = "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"
_APP_RESTORE = {}
SNOW_STATE = {"gen": 0, "gen_tw": 0}
_BRIDGE_TARGETS = {}

def current_theme() -> dict:
    mode = THEME_STATE["mode"] if THEME_STATE["mode"] in THEME_ORDER else "dark"
    if newyear_season_active():
        return THEMES[mode + "_ny"]
    return THEMES[mode]

def load_theme_mode() -> str:
    try:
        conn = sqlite3.connect(DB_NAME)
        cur = conn.cursor()
        cur.execute("SELECT value FROM app_settings WHERE key = 'theme_mode'")
        row = cur.fetchone()
        conn.close()
        THEME_STATE["mode"] = str(row[0]) if (row and str(row[0]) in THEME_ORDER) else "dark"
    except Exception:
        THEME_STATE["mode"] = "dark"
    return THEME_STATE["mode"]

def set_theme_mode(mode: str):
    THEME_STATE["mode"] = mode if mode in THEME_ORDER else "dark"
    try:
        conn = sqlite3.connect(DB_NAME)
        cur = conn.cursor()
        cur.execute("INSERT OR REPLACE INTO app_settings (key, value) VALUES ('theme_mode', ?)", (THEME_STATE["mode"],))
        conn.commit()
        conn.close()
    except Exception:
        pass

load_privacy_state()

def format_tl(val, force_show=False):
    if PRIVACY_STATE.get("masked") and not force_show:
        return "**** ₺"
    return f"{float(val or 0.0):,.2f} ₺".replace(",", "X").replace(".", ",").replace("X", ".")

def format_gram(val, metal_label="Gram", force_show=False):
    if PRIVACY_STATE.get("masked") and not force_show:
        return f"**** {metal_label}".strip()
    v = round(float(val or 0.0), 4)
    if v == int(v):
        num_str = str(int(v))
    else:
        num_str = f"{v:.4f}".rstrip("0").rstrip(".").replace(".", ",")
    return f"{num_str} {metal_label}".strip()

def format_asset_quantity(val, unit="Adet", force_show=False):
    """Kullanıcının girdiği yatırım varlığı miktarını/adetini (TL fiyatı olmadan) formatlar ve gizlilik modunda (****) maskeler."""
    return format_gram(val, unit, force_show=force_show)

def mask_chat_text_for_privacy(text: str) -> str:
    """Gizlilik modu açıkken sohbet balonlarındaki geçmiş TL ve varlık miktarlarını **** olarak maskeler."""
    if not PRIVACY_STATE.get("masked"):
        return text
    import re
    masked = re.sub(r"\d[\d\.,]*\s*(?:₺|TL|tl)", "**** ₺", text)
    masked = re.sub(
        r"\d[\d\.,]*\s*(?=(?:Gram|gram|Adet|adet|Lot|lot|Pay|pay|Coin|coin|Birim|birim|USD|EUR|m²)\b)",
        "**** ",
        masked
    )
    return masked

def get_custom_investments():
    """Veritabanından kullanıcının eklediği tüm yatırım varlıklarını (Hisse, Fon, Kripto, Döviz, Altın/Gümüş, Gayrimenkul vb.) döndürür."""
    items = []
    try:
        conn = sqlite3.connect(DB_NAME)
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()
        cur.execute("SELECT id, name, category, quantity, unit, updated_at FROM custom_investments ORDER BY id DESC")
        items = [dict(r) for r in cur.fetchall()]
        conn.close()
    except Exception:
        pass
    return items

# ==========================================
# KRİPTO CÜZDAN İZLEME (SADECE OKUMA / WATCH-ONLY)
# Kullanıcı yalnızca HERKESE AÇIK cüzdan adresini girer. Gizli anahtar / kurtarma kelimeleri
# asla istenmez ve saklanmaz. Bakiyeler ücretsiz, anahtarsız herkese açık blokzincir
# servislerinden, TL fiyatları CoinGecko'dan (yedek: Binance TRY pariteleri) okunur.
# ==========================================
import json as _cj
import re as _cre
import urllib.request as _cur
import concurrent.futures as _cfut

CRYPTO_UA = {"User-Agent": "FinansKoc/1.0", "Accept": "application/json", "Content-Type": "application/json"}

# EVM ağları: (ad, RPC adresi, yerel coin sembolü, fiyat kimliği, [(token, kontrat, ondalık), ...])
EVM_CHAINS = [
    ("Ethereum", "https://ethereum-rpc.publicnode.com", "ETH", "ethereum", [
        ("USDT", "0xdAC17F958D2ee523a2206206994597C13D831ec7", 6),
        ("USDC", "0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48", 6)]),
    ("BNB Chain", "https://bsc-rpc.publicnode.com", "BNB", "binancecoin", [
        ("USDT", "0x55d398326f99059fF775485246999027B3197955", 18),
        ("USDC", "0x8AC76a51cc950d9822D68b83fE1Ad97B32Cd580d", 18)]),
    ("Polygon", "https://polygon-bor-rpc.publicnode.com", "POL", "polygon-ecosystem-token", [
        ("USDT", "0xc2132D05D31c914a87C6611C10748AEb04B58e8F", 6),
        ("USDC", "0x3c499c542cEF5E3811e1192ce70d8cC03d5c3359", 6)]),
    ("Avalanche", "https://avalanche-c-chain-rpc.publicnode.com", "AVAX", "avalanche-2", [
        ("USDT", "0x9702230A8Ea53601f5cD2dc00fDBc13d4dF4A8c7", 6),
        ("USDC", "0xB97EF9Ef8734C71904D8002F8b6Bc66Dd9c48a6E", 6)]),
    ("Arbitrum", "https://arbitrum-one-rpc.publicnode.com", "ETH", "ethereum", [
        ("USDT", "0xFd086bC7CD5C481DCC9C85ebE478A1C0b69FCbb9", 6),
        ("USDC", "0xaf88d065e77c8cC2239327C5EDb3A432268e5831", 6)]),
    ("Base", "https://base-rpc.publicnode.com", "ETH", "ethereum", [
        ("USDC", "0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913", 6)]),
]
SOLANA_RPCS = ["https://solana-rpc.publicnode.com", "https://api.mainnet-beta.solana.com"]
SOLANA_TOKENS = [("USDT", "Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB"),
                 ("USDC", "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v")]
TRON_USDT = "TR7NHqjeKQxGTCi8q8ZY4pL8otSzgjLj6t"
TOKEN_PRICE_IDS = {"USDT": "tether", "USDC": "usd-coin"}
BINANCE_TRY_SYMBOLS = {"bitcoin": "BTCTRY", "ethereum": "ETHTRY", "binancecoin": "BNBTRY", "solana": "SOLTRY",
                       "tron": "TRXTRY", "avalanche-2": "AVAXTRY", "tether": "USDTTRY", "usd-coin": "USDTTRY",
                       "polygon-ecosystem-token": "POLTRY"}
CRYPTO_NETWORK_LABELS = {"btc": "Bitcoin", "evm": "EVM (Ethereum, BNB, Polygon, Avalanche, Arbitrum, Base)",
                         "sol": "Solana", "tron": "Tron"}

_B58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"


def detect_crypto_network(address: str):
    """Adresin biçiminden ağı tahmin eder. Tanınmazsa None döner."""
    a = (address or "").strip()
    if not a:
        return None
    if _cre.fullmatch(r"0x[0-9a-fA-F]{40}", a):
        return "evm"
    if _cre.fullmatch(r"bc1[02-9ac-hj-np-z]{11,87}", a.lower()) and a == a.lower() or _cre.fullmatch(r"BC1[02-9AC-HJ-NP-Z]{11,87}", a):
        return "btc"
    if _cre.fullmatch(r"[13][1-9A-HJ-NP-Za-km-z]{25,34}", a):
        return "btc"
    if _cre.fullmatch(r"T[1-9A-HJ-NP-Za-km-z]{33}", a):
        return "tron"
    if 32 <= len(a) <= 44 and all(ch in _B58 for ch in a):
        return "sol"
    return None


def looks_like_secret(text: str) -> bool:
    """Kullanıcı yanlışlıkla kurtarma kelimeleri veya gizli anahtar yapıştırırsa yakalar (asla kaydedilmez)."""
    t = (text or "").strip()
    words = [w for w in _cre.split(r"\s+", t) if w]
    if len(words) in (12, 15, 18, 21, 24) and all(w.isalpha() and w.islower() for w in words):
        return True
    if _cre.fullmatch(r"(0x)?[0-9a-fA-F]{64}", t):
        return True
    if _cre.fullmatch(r"[1-9A-HJ-NP-Za-km-z]{80,90}", t):  # Solana gizli anahtar (base58, 64 bayt)
        return True
    if _cre.fullmatch(r"[5KL][1-9A-HJ-NP-Za-km-z]{50,51}", t):  # Bitcoin WIF
        return True
    if t.startswith(("xprv", "yprv", "zprv", "tprv")):
        return True
    return False


def _http_json(url, payload=None, timeout=15):
    data = None if payload is None else _cj.dumps(payload).encode("utf-8")
    req = _cur.Request(url, data=data, headers=CRYPTO_UA, method="POST" if data is not None else "GET")
    with _cur.urlopen(req, timeout=timeout) as resp:
        return _cj.loads(resp.read().decode("utf-8"))


def _evm_chain_holdings(chain, address):
    name, rpc, sym, pid, tokens = chain
    addr_hex = address.lower().replace("0x", "").rjust(64, "0")
    batch = [{"jsonrpc": "2.0", "id": 0, "method": "eth_getBalance", "params": [address, "latest"]}]
    for i, (_tsym, contract, _dec) in enumerate(tokens, start=1):
        batch.append({"jsonrpc": "2.0", "id": i, "method": "eth_call",
                      "params": [{"to": contract, "data": "0x70a08231" + addr_hex}, "latest"]})
    res = _http_json(rpc, batch)
    if isinstance(res, dict):
        res = [res]
    by_id = {r.get("id"): r for r in res if isinstance(r, dict)}
    if 0 not in by_id or "result" not in by_id[0]:
        raise RuntimeError(f"{name}: yanıt alınamadı")
    out = []
    native = int(by_id[0]["result"] or "0x0", 16) / 1e18
    if native > 0:
        out.append({"symbol": sym, "chain": name, "amount": native, "price_id": pid})
    for i, (tsym, _contract, dec) in enumerate(tokens, start=1):
        r = by_id.get(i) or {}
        raw = r.get("result") or "0x0"
        try:
            val = int(raw, 16) / (10 ** dec) if raw not in ("0x", "") else 0.0
        except ValueError:
            val = 0.0
        if val > 0:
            out.append({"symbol": tsym, "chain": name, "amount": val, "price_id": TOKEN_PRICE_IDS[tsym]})
    return out


def _btc_holdings(address):
    last_err = None
    for base in ("https://mempool.space/api/address/", "https://blockstream.info/api/address/"):
        try:
            d = _http_json(base + address)
            cs, ms = d.get("chain_stats", {}), d.get("mempool_stats", {})
            sats = (cs.get("funded_txo_sum", 0) - cs.get("spent_txo_sum", 0)
                    + ms.get("funded_txo_sum", 0) - ms.get("spent_txo_sum", 0))
            return [{"symbol": "BTC", "chain": "Bitcoin", "amount": max(0, sats) / 1e8, "price_id": "bitcoin"}]
        except Exception as ex:
            last_err = ex
    raise RuntimeError(f"Bitcoin: {last_err}")


def _sol_holdings(address):
    last_err = None
    for rpc in SOLANA_RPCS:
        try:
            out = []
            r = _http_json(rpc, {"jsonrpc": "2.0", "id": 1, "method": "getBalance", "params": [address]})
            if "error" in r:
                raise RuntimeError(r["error"].get("message", "hata"))
            lam = (r.get("result") or {}).get("value", 0) or 0
            out.append({"symbol": "SOL", "chain": "Solana", "amount": lam / 1e9, "price_id": "solana"})
            for tsym, mint in SOLANA_TOKENS:
                try:
                    t = _http_json(rpc, {"jsonrpc": "2.0", "id": 1, "method": "getTokenAccountsByOwner",
                                         "params": [address, {"mint": mint}, {"encoding": "jsonParsed"}]})
                    total = 0.0
                    for acc in (t.get("result") or {}).get("value", []):
                        info = acc["account"]["data"]["parsed"]["info"]["tokenAmount"]
                        total += float(info.get("uiAmount") or 0)
                    if total > 0:
                        out.append({"symbol": tsym, "chain": "Solana", "amount": total, "price_id": TOKEN_PRICE_IDS[tsym]})
                except Exception:
                    pass
            return [h for h in out if h["amount"] > 0] or out[:1]
        except Exception as ex:
            last_err = ex
    raise RuntimeError(f"Solana: {last_err}")


def _tron_holdings(address):
    d = _http_json(f"https://api.trongrid.io/v1/accounts/{address}")
    rows = d.get("data") or []
    out = []
    if not rows:
        return [{"symbol": "TRX", "chain": "Tron", "amount": 0.0, "price_id": "tron"}]
    acc = rows[0]
    out.append({"symbol": "TRX", "chain": "Tron", "amount": (acc.get("balance") or 0) / 1e6, "price_id": "tron"})
    for item in acc.get("trc20") or []:
        if TRON_USDT in item:
            try:
                val = int(item[TRON_USDT]) / 1e6
            except Exception:
                val = 0.0
            if val > 0:
                out.append({"symbol": "USDT", "chain": "Tron", "amount": val, "price_id": "tether"})
    return out


def fetch_crypto_prices_try(price_ids):
    """Fiyat kimlikleri için TL fiyatlarını döndürür. Önce CoinGecko, eksikler için Binance TRY pariteleri."""
    ids = sorted({p for p in price_ids if p})
    prices = {}
    if not ids:
        return prices
    try:
        d = _http_json("https://api.coingecko.com/api/v3/simple/price?ids=" + ",".join(ids) + "&vs_currencies=try")
        for k, v in (d or {}).items():
            if isinstance(v, dict) and v.get("try"):
                prices[k] = float(v["try"])
    except Exception:
        pass
    missing = [p for p in ids if p not in prices and p in BINANCE_TRY_SYMBOLS]
    if missing:
        syms = sorted({BINANCE_TRY_SYMBOLS[p] for p in missing})
        for s in syms:
            try:
                d = _http_json(f"https://api.binance.com/api/v3/ticker/price?symbol={s}")
                for p in missing:
                    if BINANCE_TRY_SYMBOLS[p] == s:
                        prices[p] = float(d["price"])
            except Exception:
                pass
    return prices


def fetch_wallet_holdings(address: str, network: str):
    """(varlıklar, uyarılar) döndürür. EVM adresinde 6 ağ aynı anda taranır."""
    address = (address or "").strip()
    warnings = []
    if network == "btc":
        return _btc_holdings(address), warnings
    if network == "sol":
        return _sol_holdings(address), warnings
    if network == "tron":
        return _tron_holdings(address), warnings
    if network == "evm":
        holdings = []
        with _cfut.ThreadPoolExecutor(max_workers=6) as ex:
            futs = {ex.submit(_evm_chain_holdings, ch, address): ch[0] for ch in EVM_CHAINS}
            for f in _cfut.as_completed(futs):
                try:
                    holdings.extend(f.result())
                except Exception:
                    warnings.append(futs[f])
        if len(warnings) == len(EVM_CHAINS):
            raise RuntimeError("Hiçbir EVM ağına ulaşılamadı")
        order = {c[0]: i for i, c in enumerate(EVM_CHAINS)}
        holdings.sort(key=lambda h: (order.get(h["chain"], 99), h["symbol"] not in ("ETH", "BNB", "POL", "AVAX")))
        if not holdings:
            holdings = [{"symbol": "ETH", "chain": "Ethereum", "amount": 0.0, "price_id": "ethereum"}]
        return holdings, warnings
    raise ValueError("Desteklenmeyen ağ")


def refresh_wallet_values(address: str, network: str):
    """Bakiye + TL fiyatı çeker; {'holdings', 'total_try', 'warnings', 'missing_prices'} döndürür."""
    holdings, warnings = fetch_wallet_holdings(address, network)
    prices = fetch_crypto_prices_try([h["price_id"] for h in holdings])
    total = 0.0
    missing = []
    for h in holdings:
        p = prices.get(h["price_id"])
        h["price_try"] = p
        h["value_try"] = (h["amount"] * p) if p is not None else None
        if p is None and h["amount"] > 0:
            missing.append(h["symbol"])
        total += h["value_try"] or 0.0
    return {"holdings": holdings, "total_try": total, "warnings": warnings, "missing_prices": missing}


def get_crypto_wallets():
    items = []
    try:
        conn = sqlite3.connect(DB_NAME)
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()
        cur.execute("SELECT * FROM crypto_wallets ORDER BY id")
        for r in cur.fetchall():
            d = dict(r)
            try:
                d["holdings"] = _cj.loads(d.get("holdings_json") or "[]")
            except Exception:
                d["holdings"] = []
            items.append(d)
        conn.close()
    except Exception:
        pass
    return items


def save_crypto_wallet(label, address, network):
    conn = sqlite3.connect(DB_NAME)
    cur = conn.cursor()
    cur.execute("SELECT id FROM crypto_wallets WHERE address = ?", (address,))
    if cur.fetchone():
        conn.close()
        return None
    cur.execute("INSERT INTO crypto_wallets (label, address, network) VALUES (?, ?, ?)", (label, address, network))
    wid = cur.lastrowid
    conn.commit()
    conn.close()
    return wid


def store_crypto_wallet_result(wid, result=None, error=None):
    conn = sqlite3.connect(DB_NAME)
    cur = conn.cursor()
    now = datetime.datetime.now().strftime("%d.%m.%Y %H:%M")
    if result is not None:
        cur.execute("UPDATE crypto_wallets SET holdings_json = ?, total_try = ?, updated_at = ?, last_error = ? WHERE id = ?",
                    (_cj.dumps(result["holdings"]), float(result["total_try"]), now, "", wid))
    else:
        cur.execute("UPDATE crypto_wallets SET last_error = ? WHERE id = ?", (str(error or "")[:200], wid))
    conn.commit()
    conn.close()


def delete_crypto_wallet(wid):
    conn = sqlite3.connect(DB_NAME)
    conn.execute("DELETE FROM crypto_wallets WHERE id = ?", (wid,))
    conn.commit()
    conn.close()


def format_crypto_amount(val, symbol, force_show=False):
    if PRIVACY_STATE.get("masked") and not force_show:
        return f"**** {symbol}"
    v = float(val or 0)
    if v == 0:
        s = "0"
    elif v >= 1000:
        s = f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    elif v >= 1:
        s = f"{v:.4f}".rstrip("0").rstrip(".").replace(".", ",")
    else:
        s = f"{v:.8f}".rstrip("0").rstrip(".").replace(".", ",")
    return f"{s} {symbol}"


def short_address(a):
    a = a or ""
    return a if len(a) <= 14 else f"{a[:6]}…{a[-4:]}"


def get_precious_metals():
    """Eski çağrılarla geriye dönük uyumluluk için korunur."""
    gold_g = 0.0
    silver_g = 0.0
    try:
        conn = sqlite3.connect(DB_NAME)
        cur = conn.cursor()
        cur.execute("SELECT metal_type, grams FROM precious_metals")
        for m_type, g_val in cur.fetchall():
            if m_type == "Altın":
                gold_g = float(g_val or 0.0)
            elif m_type == "Gümüş":
                silver_g = float(g_val or 0.0)
        conn.close()
    except Exception:
        pass
    return {"gold": max(0.0, gold_g), "silver": max(0.0, silver_g)}

def get_investment_pool_balance() -> float:
    """Ana harcama bütçesinden ayrılan 'Yatırım İçin Ayrılan Bütçe' havuz tutarını döndürür."""
    try:
        conn = sqlite3.connect(DB_NAME)
        cur = conn.cursor()
        cur.execute("SELECT value FROM app_settings WHERE key = 'investment_pool_balance'")
        row = cur.fetchone()
        conn.close()
        if row and row[0] is not None:
            return max(0.0, float(row[0]))
    except Exception:
        pass
    return 0.0

def set_investment_pool_balance(new_val: float):
    try:
        conn = sqlite3.connect(DB_NAME)
        cur = conn.cursor()
        cur.execute("INSERT OR REPLACE INTO app_settings (key, value) VALUES ('investment_pool_balance', ?)", (str(max(0.0, float(new_val))),))
        conn.commit()
        conn.close()
    except Exception:
        pass

def get_db():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    return conn

def get_active_date() -> datetime.date:
    """Sistem takvimini veya kullanıcının takvimden kalibre ettiği tarihi döndürür."""
    sys_today = datetime.date.today()
    try:
        conn = sqlite3.connect(DB_NAME)
        cur = conn.cursor()
        cur.execute("SELECT value FROM app_settings WHERE key = 'date_offset_days'")
        row = cur.fetchone()
        conn.close()
        if row and row[0]:
            offset = int(row[0])
            return sys_today + datetime.timedelta(days=offset)
    except Exception:
        pass
    return sys_today

def set_active_date(target_date: datetime.date):
    """Kullanıcı takvimden bugünün tarihini kalibre ettiğinde farkı kaydeder."""
    sys_today = datetime.date.today()
    offset = (target_date - sys_today).days
    conn = sqlite3.connect(DB_NAME)
    cur = conn.cursor()
    cur.execute("INSERT OR REPLACE INTO app_settings (key, value) VALUES ('date_offset_days', ?)", (str(offset),))
    conn.commit()
    conn.close()

def calculate_days_until_day(target_day: int, ref_date: datetime.date):
    """
    Verilen referans tarihten (bugün) itibaren ayın 'target_day' (1-31) gününe
    kaç gün kaldığını ve tam tarihini hesaplar.
    """
    t_day = max(1, min(31, int(target_day or 15)))
    _, max_curr = calendar.monthrange(ref_date.year, ref_date.month)
    eff_curr_day = min(t_day, max_curr)
    candidate = datetime.date(ref_date.year, ref_date.month, eff_curr_day)
    if candidate >= ref_date:
        return (candidate - ref_date).days, candidate
    # Bu ayki gün geçtiyse gelecek ayki günü hesapla
    ny, nm = (ref_date.year + 1, 1) if ref_date.month == 12 else (ref_date.year, ref_date.month + 1)
    _, max_next = calendar.monthrange(ny, nm)
    eff_next_day = min(t_day, max_next)
    next_candidate = datetime.date(ny, nm, eff_next_day)
    return (next_candidate - ref_date).days, next_candidate

def main(page: ft.Page):
    page.title = "FinansKoç • Akıllı Mobil Finans Asistanı"
    load_theme_mode()
    T = current_theme()
    IS_LIGHT = THEME_STATE["mode"] == "light"
    IS_NEWYEAR = newyear_season_active()   # 15 Ocak'a kadar iki temada da otomatik
    page.theme_mode = ft.ThemeMode.LIGHT if IS_LIGHT else ft.ThemeMode.DARK
    page.bgcolor = T["bg"]
    try:
        try:
            _dlg_theme = ft.DialogTheme(bgcolor=T["card"])
            page.theme = ft.Theme(color_scheme_seed=T["accent"], dialog_theme=_dlg_theme)
            page.dark_theme = ft.Theme(color_scheme_seed=T["accent"], dialog_theme=_dlg_theme)
        except Exception:
            page.theme = ft.Theme(color_scheme_seed=T["accent"])
            page.dark_theme = ft.Theme(color_scheme_seed=T["accent"])
    except Exception:
        pass
    page.padding = 0
    page.spacing = 0
    
    # Pencere Boyutlandırma ve Uygulama Simgesi (icon.png / icon.ico)
    _app_dir = os.path.dirname(os.path.abspath(__file__))
    _icon_ico = os.path.join(_app_dir, "icon.ico")
    _icon_png = os.path.join(_app_dir, "icon.png")
    _chosen_icon = _icon_ico if os.path.exists(_icon_ico) else (_icon_png if os.path.exists(_icon_png) else None)
    if IS_NEWYEAR:
        for _ny in ("icon_yilbasi.ico", "icon_yilbasi.png"):
            if os.path.exists(os.path.join(_app_dir, _ny)):
                _chosen_icon = os.path.join(_app_dir, _ny)
                break

    if os.environ.get("FLET_PLATFORM") not in ("android", "ios"):
        try:
            page.window.width = 440
            page.window.height = 840
            page.window.resizable = True
            if _chosen_icon:
                page.window.icon = _chosen_icon
        except Exception:
            try:
                page.window_width = 440
                page.window_height = 840
                page.window_resizable = True
                if _chosen_icon:
                    page.window_icon = _chosen_icon
            except Exception:
                pass

    # Renk Paleti
    PRIMARY = T["primary"]
    ACCENT = T["accent"]       # Ana vurgu (koyu #10B981 / açık #0F766E)
    GOLD = T["gold"]           # Şampanya Altını (FinansKoç Asistan Botu & Lüks Vurgular)
    CARD_BG = T["card"]
    TEXT_MUTED = T["muted"]
    DANGER = T["danger"]
    WARNING = T["warning"]

    current_tab_index = 0

    # Evrensel Dialog Açma / Kapatma (Flet 1.x ve 0.x için ayrı, güvenli yollar)
    # ESKİ HATA: Kapatırken pencere aynı anda dialog yığınından da siliniyordu. Flet 1.x'te bu, kapanma
    # animasyonu bitmeden pencereyi "sahipsiz" bırakıyor; 'İptal'e basınca pencere kapanmıyor ve arka
    # plan (alt menü dahil) kilitleniyordu. Artık yalnızca open=False gönderiliyor; yığından çıkarmayı
    # Flet'in kendi kapanma (on_dismiss) mekanizması yapıyor.
    _FORM_DEFAULTS = {}

    def _iter_inputs(ctrl, depth=0):
        if ctrl is None or depth > 12:
            return
        if isinstance(ctrl, (ft.TextField, ft.Dropdown, ft.Checkbox, ft.Switch)):
            yield ctrl
        for attr in ("content", "controls", "title"):
            sub = getattr(ctrl, attr, None)
            if isinstance(sub, list):
                for c in sub:
                    yield from _iter_inputs(c, depth + 1)
            elif sub is not None and not isinstance(sub, (str, int, float)):
                yield from _iter_inputs(sub, depth + 1)

    def _snapshot_form_defaults(dialogs):
        for dlg in dialogs:
            _FORM_DEFAULTS[id(dlg)] = [(c, getattr(c, "value", None), getattr(c, "error_text", None)) for c in _iter_inputs(getattr(dlg, "content", None))]

    def _reset_form(dialog_control):
        for c, val, err in _FORM_DEFAULTS.get(id(dialog_control), []):
            try:
                c.value = val
                if hasattr(c, "error_text"):
                    c.error_text = err
            except Exception:
                pass

    # 🎄 YILBAŞI SÜSLERİ: yanıp sönen ampul dizisi (tüm ekranların ve pencerelerin üstünde)
    _GARLAND_COLORS = ["#EF4444", "#F3C969", "#2FA36B", "#60A5FA", "#F472B6"]
    _GARLAND_BULBS = []

    def garland_strip(count=14, height=20):
        bulbs = []
        for i in range(count):
            col = _GARLAND_COLORS[i % len(_GARLAND_COLORS)]
            bulb = ft.Container(
                width=8, height=11, border_radius=6, bgcolor=col,
                shadow=ft.BoxShadow(blur_radius=8, spread_radius=1, color=col),
                opacity=1.0, animate_opacity=ft.Animation(700, ft.AnimationCurve.EASE_IN_OUT),
            )
            _GARLAND_BULBS.append(bulb)
            bulbs.append(ft.Column([
                ft.Container(width=4, height=3, bgcolor="#3F4A3C", border_radius=1),
                bulb,
            ], spacing=0, horizontal_alignment=ft.CrossAxisAlignment.CENTER, tight=True))
        return ft.Container(
            height=height,
            content=ft.Stack([
                ft.Container(height=1.5, bgcolor="#94A3B8" if IS_LIGHT else "#2E3B2B", top=4, left=0, right=0),
                ft.Row(bulbs, alignment=ft.MainAxisAlignment.SPACE_EVENLY, top=2, left=0, right=0),
            ]),
        )

    def _decorate_dialog_for_newyear(dlg):
        if not IS_NEWYEAR or getattr(dlg, "_ny_done", False):
            return
        try:
            dlg.title = ft.Column([garland_strip(count=10, height=18), dlg.title], spacing=6, tight=True)
            dlg.shape = ft.RoundedRectangleBorder(radius=18)
            dlg._ny_done = True
        except Exception:
            pass

    async def _twinkle_loop(my_gen):
        import asyncio, random
        while _snow_state["gen_tw"] == my_gen:
            def _mounted(c):
                try:
                    return c.page is not None
                except Exception:
                    return False
            bulbs = [b for b in list(_GARLAND_BULBS) if _mounted(b)]
            del _GARLAND_BULBS[:]
            _GARLAND_BULBS.extend(bulbs)
            if bulbs:
                for b in random.sample(bulbs, max(1, len(bulbs) // 3)):
                    b.opacity = 0.3 if (b.opacity or 1) > 0.6 else 1.0
                    try:
                        b.update()
                    except Exception:
                        pass
            await asyncio.sleep(0.9)

    def show_popup(dialog_control):
        _decorate_dialog_for_newyear(dialog_control)
        if hasattr(page, "show_dialog"):                       # Flet 1.x
            stack = getattr(getattr(page, "_dialogs", None), "controls", None)
            if stack is not None and dialog_control in stack:
                if getattr(dialog_control, "open", False):
                    return                                     # zaten açık: ikinci kez açma
                try:
                    stack.remove(dialog_control)               # kapanmış ama yığından henüz düşmemiş kopya
                except Exception:
                    pass
            dialog_control.open = False
            try:
                page.show_dialog(dialog_control)
                return
            except Exception:
                pass
        if hasattr(page, "open"):                              # Flet 0.2x
            try:
                page.open(dialog_control)
                return
            except Exception:
                pass
        page.dialog = dialog_control
        dialog_control.open = True
        page.update()

    def close_popup(dialog_control=None, reset=True):
        if dialog_control is None:
            if hasattr(page, "pop_dialog"):
                try:
                    page.pop_dialog()
                except Exception:
                    pass
            page.update()
            return
        if hasattr(page, "show_dialog"):                       # Flet 1.x: sadece kapat
            if getattr(dialog_control, "open", False):
                dialog_control.open = False
                try:
                    dialog_control.update()
                except Exception:
                    page.update()
        elif hasattr(page, "close"):                           # Flet 0.2x
            try:
                page.close(dialog_control)
            except Exception:
                dialog_control.open = False
                page.update()
        else:
            dialog_control.open = False
            page.update()
        if reset:
            _reset_form(dialog_control)

    # Bildirim (SnackBar)
    def notify(msg, color=None):
        color = color or ACCENT
        sb = ft.SnackBar(
            content=ft.Text(msg, color="white", weight=ft.FontWeight.W_500),
            bgcolor=color,
            duration=2500
        )
        if hasattr(page, "show_dialog"):
            try:
                page.show_dialog(sb)
            except Exception:
                page.snack_bar = sb
                sb.open = True
                page.update()
        elif hasattr(page, "open"):
            try:
                page.open(sb)
            except Exception:
                page.snack_bar = sb
                sb.open = True
                page.update()
        else:
            page.snack_bar = sb
            sb.open = True
            page.update()

    # --- 1. OTOMATİK ABONELİK TAKİBİ VE OTOMATİK ÖDEME MOTORU ---
    def process_due_subscriptions(silent=True):
        """
        Ödeme günü (billing_day) gelmiş veya geçmiş olan abonelikleri kontrol eder.
        Bu ay henüz işlenmemişse tutarı bağlı hesaptan (veya varsayılan nakit/banka hesabından)
        otomatik düşer ve geçmiş hareketlere 'Otomatik Ödeme' olarak kaydeder.
        """
        today = get_active_date()
        current_ym = today.strftime("%Y-%m")
        _, max_day_in_month = calendar.monthrange(today.year, today.month)

        conn = get_db()
        cur = conn.cursor()
        cur.execute("""
            SELECT * FROM subscriptions
            WHERE billing_day <= ? AND (last_paid_month IS NULL OR last_paid_month != ?)
        """, (today.day, current_ym))
        due_subs = cur.fetchall()

        processed_names = []
        for s in due_subs:
            sub_id = s["id"]
            sub_name = s["name"]
            sub_amt = float(s["amount"] or 0.0)
            b_day = min(int(s["billing_day"] or 1), max_day_in_month)
            pay_date_str = datetime.date(today.year, today.month, b_day).strftime("%Y-%m-%d")

            # Bağlı hesabı bul, yoksa ilk Banka/Nakit hesabını seç
            acc = None
            if s["account_id"]:
                cur.execute("SELECT * FROM accounts WHERE id = ?", (s["account_id"],))
                acc = cur.fetchone()
            if not acc:
                cur.execute("SELECT * FROM accounts WHERE type IN ('Banka', 'Nakit') ORDER BY id ASC LIMIT 1")
                acc = cur.fetchone()
            if not acc:
                cur.execute("SELECT * FROM accounts ORDER BY id ASC LIMIT 1")
                acc = cur.fetchone()

            acc_id = acc["id"] if acc else None
            if acc:
                if acc["type"] == "Kredi Kartı":
                    cur.execute(
                        "UPDATE accounts SET current_debt = current_debt + ?, period_debt = period_debt + ? WHERE id = ?",
                        (sub_amt, sub_amt, acc_id)
                    )
                else:
                    cur.execute(
                        "UPDATE accounts SET balance = balance - ? WHERE id = ?",
                        (sub_amt, acc_id)
                    )

            cur.execute("""
                INSERT INTO transactions (
                    account_id, title, amount, category, date, type,
                    total_installments, installment_index, is_shared, my_share, receivable_amount
                ) VALUES (?, ?, ?, ?, ?, 'Gider', 1, 1, 0, ?, 0.0)
            """, (
                acc_id,
                f"⚡ Otomatik Ödeme: {sub_name}",
                sub_amt,
                "Faturalar & Abonelik",
                pay_date_str,
                sub_amt
            ))
            cur.execute("UPDATE subscriptions SET last_paid_month = ? WHERE id = ?", (current_ym, sub_id))
            processed_names.append(f"{sub_name} ({format_tl(sub_amt)})")

        if processed_names:
            conn.commit()
        conn.close()

        if processed_names and not silent:
            notify(f"⚡ Otomatik Ödeme İşlendi: {', '.join(processed_names)}", ACCENT)
        return processed_names

    # --- 2. AKILLI FİNANS KOÇU & GÜNLÜK HARCAMA LİMİTİ MOTORU ---
    def calculate_coach_metrics():
        # Önce günü gelen aboneliklerin otomatik ödemelerini işle
        auto_paid = process_due_subscriptions(silent=True)

        conn = get_db()
        cur = conn.cursor()
        
        # Kredi kartı limitleri nakit para / gelir DEĞİLDİR! Sadece Nakit ve Banka bakiyeleri toplanır.
        cur.execute("SELECT SUM(balance) FROM accounts WHERE type IN ('Nakit', 'Banka')")
        liquid_assets = cur.fetchone()[0] or 0.0
        investment_pool = get_investment_pool_balance()
        metals = get_precious_metals()

        # Kredi kartı toplam limit, güncel borç, dönem borcu, hesap kesim ve son ödeme günleri analizi
        cur.execute("SELECT id, name, total_limit, current_debt, period_debt, cutoff_day, due_day FROM accounts WHERE type = 'Kredi Kartı'")
        cc_rows = cur.fetchall()
        total_cc_limit = 0.0
        total_cc_debt = 0.0
        total_cc_period_debt = 0.0

        today = get_active_date()
        current_ym = today.strftime("%Y-%m")
        _, num_days = calendar.monthrange(today.year, today.month)
        remaining_days = max(0, num_days - today.day)
        calc_days = max(1, remaining_days)
        month_name = TURKISH_MONTHS[today.month]

        cc_schedule_alerts = []
        urgent_due_debt = 0.0
        nearest_due_days = None

        for cc in cc_rows:
            t_lim = float(cc["total_limit"] or 0.0)
            c_debt = float(cc["current_debt"] or 0.0)
            p_debt = float(cc["period_debt"] if "period_debt" in cc.keys() and cc["period_debt"] is not None else c_debt)
            p_debt = min(c_debt, max(0.0, p_debt))
            eff_debt = p_debt if p_debt > 0 else c_debt

            total_cc_limit += t_lim
            total_cc_debt += c_debt
            total_cc_period_debt += eff_debt

            c_day = int(cc["cutoff_day"] if "cutoff_day" in cc.keys() and cc["cutoff_day"] else 15)
            d_day = int(cc["due_day"] if "due_day" in cc.keys() and cc["due_day"] else 25)
            days_to_cutoff, next_cutoff_dt = calculate_days_until_day(c_day, today)
            days_to_due, next_due_dt = calculate_days_until_day(d_day, today)

            if eff_debt > 0:
                if nearest_due_days is None or days_to_due < nearest_due_days:
                    nearest_due_days = days_to_due
                if days_to_due <= 7:
                    urgent_due_debt += eff_debt
                if days_to_due == 0:
                    cc_schedule_alerts.append(
                        f"🚨 BUGÜN SON ÖDEME GÜNÜ: '{cc['name']}' kartının {format_tl(eff_debt)} borcu bugün (Ayın {d_day}'i) ödenmeli! Gecikme faizi işlememesi için hemen ödeyin."
                    )
                elif days_to_due <= 5:
                    cc_schedule_alerts.append(
                        f"⏳ Yaklaşan Son Ödeme ({days_to_due} Gün Kaldı): '{cc['name']}' kartının {format_tl(eff_debt)} borcu için son ödeme tarihi {format_turkish_date(next_due_dt, False)}."
                    )
                elif days_to_cutoff <= 3:
                    cc_schedule_alerts.append(
                        f"✂️ Hesap Kesimine {days_to_cutoff} Gün Kaldı: '{cc['name']}' ekstresi ayın {c_day}'inde kesilecek (Güncel Borç: {format_tl(c_debt)})."
                    )

        # Sadece bu ay henüz ödenmemiş (günü gelmemiş) abonelikleri bekleyen sabit gider olarak al
        cur.execute("""
            SELECT SUM(amount) FROM subscriptions
            WHERE billing_day > ? AND (last_paid_month IS NULL OR last_paid_month != ?)
        """, (today.day, current_ym))
        upcoming_subs = cur.fetchone()[0] or 0.0
        
        cur.execute("""
        SELECT SUM(amount) FROM transactions 
        WHERE strftime('%Y-%m', date) = ? AND type = 'Gider'
        """, (current_ym,))
        month_spent = cur.fetchone()[0] or 0.0

        # Net Güvenli Bütçe = Kalan Nakit/Banka Parası - Bekleyen Abonelikler - Kredi Kartı Ödenecek Borçları
        safe_budget = max(0.0, liquid_assets - upcoming_subs - total_cc_period_debt)
        # Yaklaşan kredi kartı son ödeme tarihi varsa (<= 5 gün) ve nakit kritikse günlük harcama limitini koruyucu modda sıkılaştır
        effective_horizon_days = calc_days
        if nearest_due_days is not None and nearest_due_days <= 5 and urgent_due_debt > (liquid_assets * 0.5):
            effective_horizon_days = max(calc_days, calc_days + 5)
        daily_safe_limit = safe_budget / effective_horizon_days

        cur.execute("""
        SELECT category, SUM(amount) as cat_total 
        FROM transactions 
        WHERE type = 'Gider' AND strftime('%Y-%m', date) = ? 
        GROUP BY category ORDER BY cat_total DESC
        """, (current_ym,))
        cat_stats = cur.fetchall()

        advice_list = []
        if auto_paid:
            advice_list.append(f"⚡ Ödeme günü gelen {len(auto_paid)} abonelik ({', '.join(auto_paid)}) otomatik olarak bakiyeden düşüldü ve 'Otomatik Ödeme' olarak işlendi.")

        for alert_msg in cc_schedule_alerts:
            advice_list.append(alert_msg)

        if total_cc_period_debt > 0:
            if total_cc_period_debt > liquid_assets:
                deficit = total_cc_period_debt - liquid_assets
                advice_list.append(f"🚨 KRİTİK UYARI: Kredi kartı ödenecek borcun ({format_tl(total_cc_period_debt)}), toplam nakit/banka bakiyenden ({format_tl(liquid_assets)}) {format_tl(deficit)} daha fazla! Kart kullanımını hemen durdurmalısın.")
            else:
                due_note = f" (En yakın son ödeme: {nearest_due_days} gün sonra)" if nearest_due_days is not None else ""
                advice_list.append(f"💳 Kredi kartı borcun ({format_tl(total_cc_period_debt)}){due_note} günlük harcama limitinden düşülerek nakit bütçenden koruma altına alındı.")

        if cat_stats:
            top_cat = cat_stats[0]
            if top_cat["cat_total"] > (month_spent * 0.35) and month_spent > 0:
                advice_list.append(f"💡 En büyük giderin '{top_cat['category']}' ({format_tl(top_cat['cat_total'])}). Bu alanda %15 kısarak ayda {format_tl(top_cat['cat_total']*0.15)} tasarruf edebilirsin!")
        
        if total_cc_limit > 0 and (total_cc_debt / total_cc_limit) > 0.40:
            utilization_pct = int((total_cc_debt / total_cc_limit) * 100)
            advice_list.append(f"📊 Kredi kartı limit kullanım oranın %{utilization_pct} ({format_tl(total_cc_debt)} güncel borç / {format_tl(max(0.0, total_cc_limit - total_cc_debt))} kalan limit). Kredi notunu korumak için bu oranı %30-40 altında tutman önerilir.")

        if upcoming_subs > 0:
            advice_list.append(f"📅 {month_name} ayı sonuna kadar {format_tl(upcoming_subs)} tutarında bekleyen otomatik abonelik ödemen var; güvenli bütçenden ayrıldı.")
        
        if daily_safe_limit > 500:
            advice_list.append(f"🎯 Günlük güvenli harcama limitin gayet rahat ({format_tl(daily_safe_limit)}/gün). Artan tutarı birikim hedefine aktarabilirsin.")
        else:
            advice_list.append(f"⚠️ Dikkat: Kalan {remaining_days} gün için güvenli harcama limitin {format_tl(daily_safe_limit)}/gün. Yaklaşan kart ödemeleri ve sabit giderler için acil olmayan harcamaları ertelemeni öneririm.")

        conn.close()
        return {
            "liquid_assets": liquid_assets,
            "investment_pool": investment_pool,
            "gold_grams": metals["gold"],
            "silver_grams": metals["silver"],
            "total_cc_limit": total_cc_limit,
            "total_cc_debt": total_cc_debt,
            "total_cc_period_debt": total_cc_period_debt,
            "safe_budget": safe_budget,
            "daily_safe_limit": daily_safe_limit,
            "remaining_days": remaining_days,
            "num_days": num_days,
            "today": today,
            "month_name": month_name,
            "upcoming_subs": upcoming_subs,
            "month_spent": month_spent,
            "nearest_due_days": nearest_due_days,
            "cc_schedule_alerts": cc_schedule_alerts,
            "advice": advice_list
        }

    # Flet 1.0: page.update() düz threading.Thread içinden çağrılınca ekrana yansımıyor (oturum bağlamı taşınmıyor).
    # page.run_thread bağlamı taşır; Flet 0.x'te de mevcut. Yoksa klasik thread'e düşülür.
    def _is_mobile_platform() -> bool:
        """Android/iOS APK içinde mi çalışıyoruz? (FLET_PLATFORM veya page.platform)"""
        if os.environ.get("FLET_PLATFORM") in ("android", "ios"):
            return True
        try:
            plat = getattr(page, "platform", None)
            plat = getattr(plat, "value", plat)
            return str(plat or "").lower() in ("android", "ios", "android_tv")
        except Exception:
            return False

    def _run_bg(fn, *args):
        if IS_PYODIDE:
            try:
                fn(*args)
            except Exception:
                pass
            return
        try:
            if hasattr(page, "run_thread"):
                page.run_thread(fn, *args)
                return
        except Exception:
            pass
        import threading
        threading.Thread(target=fn, args=args, daemon=True).start()

    # --- YARDIMCI: KATEGORİ TAHMİN & SAYI AYRIŞTIRICI (OCR VE EKSTRE ANALİZİ İÇİN) ---
    # Not: Fiş/ekstre metinleri genelde BÜYÜK HARF gelir ("MARTI", "AKARYAKIT").
    # Python'da "I".lower() == "i" olduğu için Türkçe karakterleri ASCII'ye katlayıp karşılaştırıyoruz.
    _TR_FOLD_MAP = str.maketrans({
        "ı": "i", "İ": "i", "I": "i", "ş": "s", "Ş": "s", "ğ": "g", "Ğ": "g",
        "ü": "u", "Ü": "u", "ö": "o", "Ö": "o", "ç": "c", "Ç": "c",
        "â": "a", "Â": "a", "î": "i", "û": "u",
    })

    def _fold_tr(s) -> str:
        return str(s or "").translate(_TR_FOLD_MAP).lower()

    import re as _re_mod
    _CATEGORY_RULES = [
        ("Market", ["migros", "bim", "a101", "a 101", "sok", "sok market", "carrefour", "carrefoursa", "market", "marketi",
                    "gida", "file", "bakkal", "supermarket", "macrocenter", "hakmar", "kiler", "manav", "kasap",
                    "metro gross", "metro grossmarket", "onur market", "happy center", "getir buyuk"]),
        ("Yeme & İçme", ["starbucks", "kahve", "kahvecisi", "coffee", "restoran", "restaurant", "kafe", "cafe", "burger",
                         "burger king", "pizza", "dominos", "yemek", "yemeksepeti", "getir", "getir yemek", "trendyol yemek",
                         "trendyol go", "lokanta", "kebap", "kebab", "doner", "durum", "pastane", "pastanesi", "simit",
                         "mcdonald", "mcdonalds", "kfc", "popeyes", "tavuk dunyasi", "baklava", "kunefe", "kahvaltı",
                         "kahvalti", "mantici", "pideci", "pide", "cigkofte", "kofte", "espresso lab", "kahve dunyasi",
                         "kantin", "kantini", "otomat", "bufe", "sekerleme", "lokantasi", "cafe", "kafeterya", "yemekhane"]),
        ("Ulaşım / Akaryakıt", ["shell", "opet", "bp", "petrol", "petrol ofisi", "totalenergies", "aytemiz", "akaryakit",
                                "benzin", "motorin", "lpg", "otobus", "metro", "tramvay", "kayseray", "kentkart", "taksi",
                                "uber", "bitaksi", "marti", "hop", "binbin", "bilet", "obilet", "ulasim", "otopark",
                                "thy", "turk hava yollari", "pegasus", "ajet", "havayollari", "kamil koc", "metro turizm",
                                "hgs", "ogs", "kopru", "otoyol"]),
        ("Faturalar & Abonelik", ["fatura", "faturasi", "elektrik", "enerjisa", "kayseri su", "kaski", "su faturasi",
                                  "dogalgaz", "kayserigaz", "igdas", "internet", "turkcell", "vodafone", "turk telekom",
                                  "telekom", "superonline", "turknet", "netflix", "spotify", "youtube", "youtube premium",
                                  "apple.com", "icloud", "google one", "disney", "amazon prime", "prime video", "exxen",
                                  "blutv", "tabii", "chatgpt", "openai", "claude", "anthropic", "aidat", "kira", "sigorta", "applecombill", "apple.com/bill"]),
        ("Alışveriş & Giyim", ["hediye", "yilbasi hediye", "teknosa", "mediamarkt", "media markt", "vatan", "vatan bilgisayar", "zara", "lcw",
                               "lc waikiki", "defacto", "boyner", "giyim", "magaza", "magazasi", "trendyol", "hepsiburada",
                               "amazon", "n11", "ciceksepeti", "koton", "mavi", "ikea", "english home", "flo",
                               "decathlon", "watsons", "gratis", "rossmann", "pazarama", "temu", "aliexpress", "kitap", "avm", "a.v.m",
                               "d&r", "idefix", "bershka", "pull&bear", "h&m"]),
        ("Eğlence", ["sinema", "cinemaximum", "paribu cineverse", "oyun", "steam", "steamgames", "steampowered", "playstation", "epic games",
                     "konser", "eglence", "tiyatro", "biletix", "passo", "bowling", "lunapark"]),
    ]
    _CATEGORY_REGEX = [
        (cat, _re_mod.compile(r"(?<![a-z0-9])(?:" + "|".join(_re_mod.escape(_fold_tr(k)) for k in sorted(keys, key=len, reverse=True)) + r")(?=[a-z]{0,5}(?![a-z0-9]))"))
        for cat, keys in _CATEGORY_RULES
    ]

    def guess_category_from_text(text_val: str, is_income=False) -> str:
        if is_income:
            return "Maaş / Gelir"
        t = _fold_tr(text_val)
        for cat, rx in _CATEGORY_REGEX:
            if rx.search(t):
                return cat
        return "Diğer"

    def parse_turkish_amount(raw_num: str) -> float:
        """'1.250,00' / '845,50' / '1250.00' / '*411,15' / '1.250' / '-2.000,00' → pozitif float"""
        s = str(raw_num).strip()
        for tok in ("₺", "TRY", "TL", "tl", "*", " ", " "):
            s = s.replace(tok, "")
        s = s.strip("+-")
        if "," in s and "." in s:
            if s.rfind(",") > s.rfind("."):
                s = s.replace(".", "").replace(",", ".")
            else:
                s = s.replace(",", "")
        elif "," in s:
            if s.count(",") > 1:
                s = s.replace(",", "")
            else:
                s = s.replace(",", ".")
        elif "." in s:
            parts = s.split(".")
            # "1.250" veya "12.500.000" → binlik ayracı
            if len(parts) > 2 or (len(parts) == 2 and len(parts[1]) == 3):
                s = s.replace(".", "")
        return abs(float(s))

    # Tutar yakalayıcı: "1.250,00" "845,50" "1250.00" "-2.000,00" "*411,15" "2.000,00-"
    # (Eski desen boşluklardan sonra gelen '-2.000,00' tutarını '-2' olarak yakalıyordu.)
    _MONEY_RE = _re_mod.compile(
        r"(?<![\w.,%])(?P<sign>[+\-])?\s?\*?\s?"
        r"(?P<num>\d{1,3}(?:\.\d{3})+(?:,\d{1,2})?|\d{1,3}(?:,\d{3})+\.\d{2}|\d+,\d{1,2}|\d+\.\d{2})"
        r"(?![\d]|[.,]\d|\s?%)(?P<trail>-(?=\s|$))?"
    )

    def _has_money(text: str) -> bool:
        return bool(_re_mod.search(r"\d[.,]\d{2}(?![\d]|[.,]\d)", text or ""))

    def _normalize_ocr_text(t: str) -> str:
        """OCR'ın böldüğü tutarları onarır: '*411, 15' → '*411,15', '*189 , 90' → '*189,90', '* 44' → '*44'."""
        if not t:
            return ""
        t = t.replace("\r", "")
        t = _re_mod.sub(r"\*[ \t]+(?=\d)", "*", t)
        t = _re_mod.sub(r"(?<=\d)[ \t]*([.,])[ \t]+(?=\d{2}(?![\d]))", r"\1", t)
        t = _re_mod.sub(r"(?<=\d)[ \t]+([.,])(?=\d{2}(?![\d]))", r"\1", t)
        # Yıldızlı fiş tutarında virgül hiç okunmamışsa: '*32    50' → '*32,50'
        t = _re_mod.sub(r"\*(\d{1,6})[ \t]+(\d{2})(?![\d.,])", r"*\1,\2", t)
        return t.strip()

    # Son OCR/PDF okumasının hangi motorla yapıldığı (arayüzde gösterilir)
    _ocr_meta = {"engine": "", "locked": False, "crypto_missing": False, "too_big": False}

    # Windows yerleşik OCR (internetsiz). Büyük telefon fotoğraflarını küçültür, EXIF dönüşünü uygular,
    # taranmış PDF sayfalarını Windows.Data.Pdf ile görüntüye çevirip okur ve kelimeleri
    # konumlarına göre satırlara dizer ("TOPLAM" ile "*411,15" aynı satırda kalır).
    _WIN_OCR_PS = r'''
param([string]$InputPath, [string]$Password = "", [int]$MaxPages = 6, [switch]$Words)
$ErrorActionPreference = "Stop"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null = [Windows.Storage.StorageFile, Windows.Storage, ContentType=WindowsRuntime]
$null = [Windows.Storage.Streams.InMemoryRandomAccessStream, Windows.Storage.Streams, ContentType=WindowsRuntime]
$null = [Windows.Graphics.Imaging.BitmapDecoder, Windows.Graphics.Imaging, ContentType=WindowsRuntime]
$null = [Windows.Globalization.Language, Windows.Globalization, ContentType=WindowsRuntime]
$null = [Windows.Media.Ocr.OcrEngine, Windows.Foundation.UniversalApiContract, ContentType=WindowsRuntime]
$null = [Windows.Data.Pdf.PdfDocument, Windows.Data.Pdf, ContentType=WindowsRuntime]
$methods = [System.WindowsRuntimeSystemExtensions].GetMethods()
$asTaskOp = ($methods | Where-Object { $_.Name -eq "AsTask" -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
$asTaskAct = ($methods | Where-Object { $_.Name -eq "AsTask" -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncAction' })[0]
function Await($op, $type) { $t = $asTaskOp.MakeGenericMethod($type).Invoke($null, @($op)); $t.Wait(-1) | Out-Null; $t.Result }
function AwaitAction($op) { $t = $asTaskAct.Invoke($null, @($op)); $t.Wait(-1) | Out-Null }

$lang = New-Object Windows.Globalization.Language("tr")
if ([Windows.Media.Ocr.OcrEngine]::IsLanguageSupported($lang)) { $engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage($lang) }
else { $engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages() }
if ($null -eq $engine) { exit 3 }
$maxDim = [double][Windows.Media.Ocr.OcrEngine]::MaxImageDimension

function Get-Bitmap($stream) {
    $dec = Await ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
    $big = [double][Math]::Max($dec.PixelWidth, $dec.PixelHeight)
    $scale = 1.0
    if ($big -gt $maxDim) { $scale = $maxDim / $big }
    elseif ($big -lt 1400) { $scale = [Math]::Min(2.0, 1800.0 / $big) }
    $tr = New-Object Windows.Graphics.Imaging.BitmapTransform
    $tr.ScaledWidth = [uint32][Math]::Floor($dec.PixelWidth * $scale)
    $tr.ScaledHeight = [uint32][Math]::Floor($dec.PixelHeight * $scale)
    $tr.InterpolationMode = [Windows.Graphics.Imaging.BitmapInterpolationMode]::Fant
    Await ($dec.GetSoftwareBitmapAsync([Windows.Graphics.Imaging.BitmapPixelFormat]::Bgra8, [Windows.Graphics.Imaging.BitmapAlphaMode]::Premultiplied, $tr, [Windows.Graphics.Imaging.ExifOrientationMode]::RespectExifOrientation, [Windows.Graphics.Imaging.ColorManagementMode]::DoNotColorManage)) ([Windows.Graphics.Imaging.SoftwareBitmap])
}

$script:PageNo = 0
function Write-Words($res) {
    # Tablo okuma için: sayfa, satır no, sol, üst, genişlik, yükseklik, kelime (tam sayı; bölge ayarından bağımsız)
    $li = 0
    foreach ($ln in $res.Lines) {
        $li++
        foreach ($w in $ln.Words) {
            $r = $w.BoundingRect
            "{0}`t{1}`t{2}`t{3}`t{4}`t{5}`t{6}" -f $script:PageNo, $li, [int]$r.X, [int]$r.Y, [int]$r.Width, [int]$r.Height, $w.Text
        }
    }
}

function Write-Rows($res) {
    if ($Words) { Write-Words $res; return }
    # Fotoğraf eğikse eğimi kelime konumlarından ölç (geniş satırların medyan eğimi) ve düzelt
    $slopes = @()
    foreach ($ln in $res.Lines) {
        $ws = @($ln.Words); if ($ws.Count -lt 2) { continue }
        $f = $ws[0].BoundingRect; $l = $ws[$ws.Count - 1].BoundingRect
        $dx = ($l.X + $l.Width / 2) - ($f.X + $f.Width / 2)
        if ($dx -gt (3 * [Math]::Max(1.0, $f.Height))) { $slopes += ((($l.Y + $l.Height / 2) - ($f.Y + $f.Height / 2)) / $dx) }
    }
    $k = 0.0
    if ($slopes.Count -gt 0) { $sorted = @($slopes | Sort-Object); $k = [double]$sorted[[int][Math]::Floor($sorted.Count / 2)] }
    if ([Math]::Abs($k) -gt 0.35) { $k = 0.0 }
    $segs = @()
    foreach ($ln in $res.Lines) {
        $ws = @($ln.Words); if ($ws.Count -eq 0) { continue }
        $sy = 0.0; $sh = 0.0
        foreach ($w in $ws) { $r = $w.BoundingRect; $cx = $r.X + $r.Width / 2; $cy = $r.Y + $r.Height / 2; $sy += ($cy - $cx * $k); $sh += $r.Height }
        $segs += [pscustomobject]@{ Y = $sy / $ws.Count; H = [Math]::Max(1.0, $sh / $ws.Count); X = $ws[0].BoundingRect.X; T = $ln.Text }
    }
    $rows = New-Object System.Collections.ArrayList
    foreach ($s in ($segs | Sort-Object Y)) {
        $placed = $false
        if ($rows.Count -gt 0) {
            $last = $rows[$rows.Count - 1]
            if ([Math]::Abs($s.Y - $last.Y) -le ([Math]::Max($s.H, $last.H) * 0.7)) { $last.Items += $s; $placed = $true }
        }
        if (-not $placed) { [void]$rows.Add([pscustomobject]@{ Y = $s.Y; H = $s.H; Items = @($s) }) }
    }
    foreach ($row in $rows) { (@($row.Items | Sort-Object X) | ForEach-Object { $_.T }) -join "    " }
}

$file = Await ([Windows.Storage.StorageFile]::GetFileFromPathAsync($InputPath)) ([Windows.Storage.StorageFile])
if ([IO.Path]::GetExtension($InputPath).ToLower() -eq ".pdf") {
    if ($Password) { $doc = Await ([Windows.Data.Pdf.PdfDocument]::LoadFromFileAsync($file, $Password)) ([Windows.Data.Pdf.PdfDocument]) }
    else { $doc = Await ([Windows.Data.Pdf.PdfDocument]::LoadFromFileAsync($file)) ([Windows.Data.Pdf.PdfDocument]) }
    $n = [Math]::Min([int]$doc.PageCount, $MaxPages)
    for ($i = 0; $i -lt $n; $i++) {
        $pg = $doc.GetPage([uint32]$i)
        $ms = New-Object Windows.Storage.Streams.InMemoryRandomAccessStream
        $opt = New-Object Windows.Data.Pdf.PdfPageRenderOptions
        $opt.DestinationWidth = [uint32]2200
        AwaitAction ($pg.RenderToStreamAsync($ms, $opt))
        $bmp = Get-Bitmap $ms
        $script:PageNo = $i
        Write-Rows (Await ($engine.RecognizeAsync($bmp)) ([Windows.Media.Ocr.OcrResult]))
        $pg.Dispose()
    }
} else {
    $stream = Await ($file.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
    $bmp = Get-Bitmap $stream
    Write-Rows (Await ($engine.RecognizeAsync($bmp)) ([Windows.Media.Ocr.OcrResult]))
}
'''
    _win_ocr_script = {"path": None}

    def _windows_ocr(file_path: str, password: str = "", timeout: int = 60, words: bool = False) -> str:
        """Windows 10/11 yerleşik Türkçe OCR — tamamen çevrimdışı. Windows dışında boş döner."""
        if os.name != "nt" or not file_path or not os.path.exists(file_path):
            return ""
        try:
            import subprocess
            import tempfile
            sp = _win_ocr_script["path"]
            if not sp or not os.path.exists(sp):
                sp = os.path.join(tempfile.gettempdir(), "finanskoc_win_ocr_v3.ps1")
                with open(sp, "w", encoding="utf-8-sig") as tf:
                    tf.write(_WIN_OCR_PS)
                _win_ocr_script["path"] = sp
            args = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", sp, os.path.abspath(file_path)]
            if password:
                args += ["-Password", password]
            if words:
                args += ["-Words", "-MaxPages", "15"]
            flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
            res = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="ignore",
                                 timeout=timeout, creationflags=flags)
            if res.returncode == 0:
                return (res.stdout or "").strip()
        except Exception:
            pass
        return ""

    def _shrink_image_for_upload(img_path: str, max_bytes: int = 950 * 1024) -> str:
        """Fotoğrafı EXIF yönüne göre çevirir, küçültür ve ≤ ~1 MB JPEG yapar. Pillow yoksa orijinali döndürür."""
        try:
            if os.path.getsize(img_path) <= max_bytes and img_path.lower().endswith((".jpg", ".jpeg")):
                return img_path
            from PIL import Image, ImageOps
            import tempfile
            with Image.open(img_path) as im:
                im = ImageOps.exif_transpose(im)
                if im.mode not in ("RGB", "L"):
                    im = im.convert("RGB")
                out = os.path.join(tempfile.gettempdir(), "finanskoc_ocr_upload.jpg")
                for side, q in ((2200, 85), (1800, 80), (1500, 75), (1200, 70), (1000, 65)):
                    tmp = im.copy()
                    tmp.thumbnail((side, side))
                    tmp.save(out, "JPEG", quality=q, optimize=True)
                    if os.path.getsize(out) <= max_bytes:
                        return out
                return out
        except Exception:
            return img_path

    def _rows_from_ocr_overlay(overlay: dict) -> str:
        """
        OCR.space kelime koordinatlarından satırları yeniden kurar. Eğik fotoğrafta
        "TOPLAM" ile "*411,15" ayrı satırlara (hatta ters sıraya) düşmesin diye eğim ölçülüp düzeltilir.
        """
        try:
            lines = overlay.get("Lines") or []
            segs, slopes = [], []
            for ln in lines:
                ws = [w for w in (ln.get("Words") or []) if (w.get("WordText") or "").strip()]
                if not ws:
                    continue
                ws.sort(key=lambda w: float(w.get("Left", 0)))
                f, l = ws[0], ws[-1]
                fh = max(1.0, float(f.get("Height", 1)))
                dx = (float(l["Left"]) + float(l["Width"]) / 2) - (float(f["Left"]) + float(f["Width"]) / 2)
                if len(ws) >= 2 and dx > 3 * fh:
                    slopes.append(((float(l["Top"]) + float(l["Height"]) / 2) - (float(f["Top"]) + float(f["Height"]) / 2)) / dx)
                segs.append(ws)
            if not segs:
                return ""
            k = 0.0
            if slopes:
                slopes.sort()
                k = slopes[len(slopes) // 2]
                if abs(k) > 0.35:
                    k = 0.0
            items = []
            for ws in segs:
                ys = [(float(w["Top"]) + float(w["Height"]) / 2) - (float(w["Left"]) + float(w["Width"]) / 2) * k for w in ws]
                hs = [float(w.get("Height", 1)) for w in ws]
                items.append({"y": sum(ys) / len(ys), "h": max(1.0, sum(hs) / len(hs)), "x": float(ws[0]["Left"]),
                              "t": " ".join(w["WordText"] for w in ws)})
            items.sort(key=lambda it: it["y"])
            rows = []
            for it in items:
                if rows and abs(it["y"] - rows[-1]["y"]) <= 0.7 * max(it["h"], rows[-1]["h"]):
                    rows[-1]["items"].append(it)
                else:
                    rows.append({"y": it["y"], "h": it["h"], "items": [it]})
            return "\n".join("    ".join(i["t"] for i in sorted(r["items"], key=lambda i: i["x"])) for r in rows)
        except Exception:
            return ""

    def _ocr_space_request(file_path: str, is_pdf: bool = False, timeout: int = 40) -> str:
        """Çevrimiçi yedek OCR (OCR.space ücretsiz demo anahtarı, dosya ≤ 1 MB). İnternet yoksa boş döner."""
        try:
            import urllib.request
            import urllib.parse
            import base64
            import json
            if not is_pdf:
                file_path = _shrink_image_for_upload(file_path)
            with open(file_path, "rb") as f:
                raw_bytes = f.read()
            if not raw_bytes or len(raw_bytes) > 1024 * 1024:
                _ocr_meta["too_big"] = True
                return ""
            if is_pdf:
                mime = "application/pdf"
            else:
                ext = os.path.splitext(file_path)[1].lower().lstrip(".") or "jpg"
                mime = "image/jpeg" if ext in ("jpg", "jpeg") else f"image/{ext}"
            fields = {
                "apikey": "helloworld",
                "base64Image": f"data:{mime};base64,{base64.b64encode(raw_bytes).decode('ascii')}",
                "language": "tur",
                "isOverlayRequired": "true",
                "isTable": "true",
                "scale": "true",
                "OCREngine": "2",
            }
            if is_pdf:
                fields["filetype"] = "PDF"
            req = urllib.request.Request(
                "https://api.ocr.space/parse/image",
                data=urllib.parse.urlencode(fields).encode("utf-8"),
                headers={"User-Agent": "Mozilla/5.0"}
            )
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                res = json.loads(resp.read().decode("utf-8"))
            if res.get("IsErroredOnProcessing"):
                return ""
            pages = []
            for pr in (res.get("ParsedResults") or []):
                rows = _rows_from_ocr_overlay(pr.get("TextOverlay") or {})
                pages.append(rows or (pr.get("ParsedText") or "").strip())
            return "\n".join(p for p in pages if p).strip()
        except Exception:
            return ""

    def run_real_image_ocr(img_path: str) -> str:
        """
        Gerçek fiş/fatura fotoğrafından Türkçe metin okur. Kesinlikle sahte metin üretmez.
        1) Windows yerleşik OCR (çevrimdışı, fotoğraf boyutu sınırı yok)
        2) Sonuçta tutar bulunamazsa → OCR.space (çevrimiçi yedek, ≤1 MB)
        """
        _ocr_meta["engine"] = ""
        if not img_path or not os.path.exists(img_path):
            return ""
        offline = _normalize_ocr_text(_windows_ocr(img_path))
        if offline and _has_money(offline):
            _ocr_meta["engine"] = "Çevrimdışı OCR"
            return offline
        online = _normalize_ocr_text(_ocr_space_request(img_path))
        if online and (_has_money(online) or not offline):
            _ocr_meta["engine"] = "Çevrimiçi OCR"
            return online
        if offline:
            _ocr_meta["engine"] = "Çevrimdışı OCR"
        return offline or ""

    def extract_text_from_pdf_file(pdf_path: str, password: str = "", layout: bool = False, allow_ocr: bool = True) -> str:
        """
        Gerçek PDF'den (banka ekstresi, hesap dökümü, e-fatura/e-arşiv) metin çıkarır.
        1) pypdf metin katmanı (şifreli PDF'lerde verilen parola ile açar)
        2) Taranmış (görsel) PDF ise Windows çevrimdışı OCR, o da olmazsa OCR.space
        Kesinlikle rastgele veri üretmez.
        """
        _ocr_meta.update({"engine": "", "locked": False, "crypto_missing": False})
        full_text = ""
        try:
            import pypdf
            reader = pypdf.PdfReader(pdf_path)
            if reader.is_encrypted:
                opened = False
                for pw in ([password] if password else []) + [""]:
                    try:
                        if reader.decrypt(pw):
                            opened = True
                            break
                    except Exception as dex:
                        if "cryptography" in str(dex).lower() or "pycryptodome" in str(dex).lower():
                            _ocr_meta["crypto_missing"] = True
                if not opened:
                    _ocr_meta["locked"] = True
                    # Windows PDF motoru şifreli dosyayı parola ile açabiliyor → OCR'a düş
                    if password:
                        ocr_txt = _windows_ocr(pdf_path, password=password, timeout=120)
                        if ocr_txt:
                            _ocr_meta.update({"engine": "Çevrimdışı OCR (şifreli PDF)", "locked": False})
                            return ocr_txt
                    return ""
            pages = []
            for pg in reader.pages:
                t = ""
                if layout:
                    try:
                        t = pg.extract_text(extraction_mode="layout") or ""
                    except Exception:
                        t = ""
                if not t.strip():
                    try:
                        t = pg.extract_text() or ""
                    except Exception:
                        t = ""
                if t.strip():
                    pages.append(t)
            full_text = "\n".join(pages).strip()
        except Exception:
            full_text = ""

        if len(full_text) >= 15 and _re_mod.search(r"\d", full_text):
            _ocr_meta["engine"] = "PDF metni"
            return full_text

        if not allow_ocr:
            return full_text
        # Taranmış (resim tabanlı) PDF
        ocr_txt = _normalize_ocr_text(_windows_ocr(pdf_path, password=password, timeout=120))
        if ocr_txt:
            _ocr_meta["engine"] = "Çevrimdışı OCR (taranmış PDF)"
            return ocr_txt
        ocr_txt = _normalize_ocr_text(_ocr_space_request(pdf_path, is_pdf=True, timeout=40))
        if ocr_txt:
            _ocr_meta["engine"] = "Çevrimiçi OCR (taranmış PDF)"
            return ocr_txt
        return full_text

    _LEGAL_SUFFIXES = {"as", "a.s", "a.s.", "ltd", "ltd.", "sti", "sti.", "ltdsti", "tic", "tic.", "ticaret", "san", "san.",
                       "sanayi", "ve", "paz", "paz.", "pazarlama", "ith", "ihr", "ithalat", "ihracat", "a", "s", "ltd.sti."}

    def _clean_store_name(line: str) -> str:
        words = _re_mod.sub(r"\s+", " ", line).strip(" -*•:.,").split(" ")
        while len(words) > 1 and _fold_tr(words[-1]).strip(".,") in {w.strip(".") for w in _LEGAL_SUFFIXES}:
            words.pop()
        name = " ".join(words).strip(" -*•:.,")
        if not name.isupper():
            return name
        # Türkçe uyumlu "Başlık Düzeni": str.title() 'MİGROS'u 'Mi̇gros' yapıyordu
        low_map = {"I": "i", "İ": "i"}
        out = []
        for w in name.split(" "):
            if not w:
                continue
            rest = "".join(low_map.get(c, c.lower()) for c in w[1:])
            out.append(w[0] + rest)
        return " ".join(out)

    def parse_receipt_ocr_text(raw_text: str):
        """
        Gerçek fiş/fatura metninden Harcama Yeri, Tarih, Tutar ve Kategoriyi ayıklar.
        Öncelik: GENEL TOPLAM > TOPLAM > ÖDENECEK > TUTAR > KART/NAKİT satırı.
        KDV, ARA TOPLAM, PARA ÜSTÜ, İNDİRİM satırları toplam sayılmaz. Asla tutar uydurmaz.
        """
        re = _re_mod
        lines = [ln.strip() for ln in (raw_text or "").splitlines() if ln.strip()]
        if not lines:
            return None
        folded = [_fold_tr(ln) for ln in lines]

        # 1. Harcama Yeri: ilk anlamlı başlık satırı
        store_name = ""
        header_skip = re.compile(r"^(hos ?geldiniz|tarih|saat|fis|fatura|e-arsiv|e-fatura|v\.?d|vergi|vkn|tckn|tel|mersis|www|adres|no\b|kasiyer|z no|ekii|ekü)")
        for ln, fl in list(zip(lines, folded))[:6]:
            if header_skip.search(fl):
                continue
            cand = _clean_store_name(re.sub(r"(FİŞ|FIS|FATURA)\s*NO.*|TAR[İI]H.*|SAAT.*", "", ln, flags=re.IGNORECASE))
            if len(cand) >= 3 and re.search(r"[A-Za-zÇĞİÖŞÜçğıöşü]{2,}", cand) and not _has_money(cand):
                store_name = cand
                break

        # 2. Tarih: 28.11.2026 / 2026-11-28 / 28/11/26
        detected_date = get_active_date()
        today = datetime.date.today()
        cand_dates = []
        for m in re.finditer(r"(?<!\d)(\d{1,2})[./\-](\d{1,2})[./\-](20\d{2}|\d{2})(?!\d)", raw_text):
            yr = int(m.group(3)); yr = yr + 2000 if yr < 100 else yr
            cand_dates.append((yr, int(m.group(2)), int(m.group(1))))
        for m in re.finditer(r"(?<!\d)(20\d{2})[./\-](\d{1,2})[./\-](\d{1,2})(?!\d)", raw_text):
            cand_dates.append((int(m.group(1)), int(m.group(2)), int(m.group(3))))
        for y, mo, d in cand_dates:
            try:
                dt = datetime.date(y, mo, d)
            except ValueError:
                continue
            if datetime.date(2015, 1, 1) <= dt <= today + datetime.timedelta(days=1):
                detected_date = dt
                break

        # 3. Toplam Tutar
        def amounts_in(s):
            out = []
            for m in _MONEY_RE.finditer(s):
                try:
                    v = parse_turkish_amount(m.group("num"))
                    if v > 0:
                        out.append(v)
                except Exception:
                    pass
            return out

        exclude_rx = re.compile(r"kdv|ara\s*toplam|para\s*ustu|indirim|iskonto|matrah|vergi|puan|bonus|taksit\s*tutar|kalan")
        priority_rx = [
            re.compile(r"genel\s*toplam|odenecek\s*tutar|toplam\s*tutar"),
            re.compile(r"(?<![a-z])(toplam|top)(?![a-z])|\btotal\b"),
            re.compile(r"odenecek|odenen|tahsil"),
            re.compile(r"(?<![a-z])tutar(?![a-z])"),
            re.compile(r"kredi\s*kart|banka\s*kart|kart(?![a-z])|nakit|pos"),
        ]
        detected_amount = 0.0
        for rx in priority_rx:
            for i in range(len(lines) - 1, -1, -1):
                fl = folded[i]
                if not rx.search(fl) or exclude_rx.search(fl):
                    continue
                vals = amounts_in(lines[i])
                # OCR anahtar kelime ile tutarı ayrı satıra bölmüşse bir alt satıra bak
                if not vals and i + 1 < len(lines) and not re.search(r"[a-z]{3,}", folded[i + 1]):
                    vals = amounts_in(lines[i + 1])
                if vals:
                    detected_amount = vals[-1]
                    break
            if detected_amount > 0:
                break

        if detected_amount <= 0:
            pool = []
            for ln, fl in zip(lines, folded):
                if not exclude_rx.search(fl):
                    pool.extend(amounts_in(ln))
            if pool:
                detected_amount = max(pool)

        category = guess_category_from_text(store_name, is_income=False)
        if category == "Diğer":
            category = guess_category_from_text(raw_text, is_income=False)
        return {
            "title": store_name,
            "amount": round(detected_amount, 2),
            "date": detected_date,
            "category": category
        }

    # --- TARANMIŞ EKSTRE TABLOSU OKUYUCU (sütun konumlu + bakiye zinciriyle doğrulama) ---
    # OCR kelimelerini koordinatlarıyla alır; "Tarih / Açıklama / Tutar / Bakiye" başlığından sütunları bulur,
    # iki satırlı açıklamaları doğru işleme bağlar ve her tutarı ardışık bakiye farkıyla doğrular.
    # (Örn. OCR "-220,00"ı "-220:00", "43.275,38"i "43.275738" okusa bile doğru değer bulunur.)
    _DATE_TOKEN_RE = _re_mod.compile(r"^(\d{2})[./\-](\d{2})[./\-](20\d{2})$")

    def _money_candidates(tok: str):
        """OCR'dan gelen bir para metni için olası değerler: [(değer, maliyet)]. İşaret ayrı döner."""
        t = (tok or "").replace("₺", "").replace("TL", "").replace(" ", "").strip()
        t = _re_mod.sub(r"^[_~—–]+", "-", t)  # OCR eksi işaretini "_" / "~" okuyabiliyor
        sign = -1 if (t.startswith("-") or t.endswith("-")) else 1
        core = t.strip("+-")
        digits = _re_mod.sub(r"\D", "", core)
        if not digits or len(digits) > 12:
            return sign, []
        cands = {}

        def add(v, c):
            if v is not None and v >= 0 and (v not in cands or c < cands[v]):
                cands[v] = c

        # A) sondan 3. karakter ondalık ayracı (",", "." ya da OCR hatası ":" ";" "'")
        if len(core) >= 4 and core[-3] in ",.:;'" and core[-2:].isdigit():
            ip = _re_mod.sub(r"\D", "", core[:-3])
            if ip or core[:-3] == "":
                add(int(ip or "0") + int(core[-2:]) / 100.0, 0.0 if core[-3] == "," else 0.15)
        # B) virgül bir rakam olarak okunmuş ("43.275738" → 43.275,38)
        if len(digits) >= 4:
            add(int(digits[:-3]) + int(digits[-2:]) / 100.0, 0.6)
        # C) ondalık ayracı hiç okunmamış ("22000" → 220,00)
        if len(digits) >= 3:
            add(int(digits) / 100.0, 0.7)
        # D) kuruşsuz tam sayı ("2.000")
        add(float(int(digits)), 0.8)
        return sign, sorted(cands.items(), key=lambda kv: kv[1])

    def _looks_money(tok: str, loose: bool = False) -> bool:
        t = _re_mod.sub(r"^[_~—–]+", "-", (tok or "").strip())
        if _re_mod.match(r"^[+\-]?\d[\d.,:;']*\d-?$", t) and any(ch in t for ch in ".,:;'"):
            return True
        if _re_mod.match(r"^[+\-]\d{2,}$", t):
            return True
        # Tutar/Bakiye sütununda ayraçsız okunmuş değerler ("40290" = 402,90) de aday sayılır
        return loose and bool(_re_mod.match(r"^[+\-]?\d{3,10}$", t))

    def _clean_statement_desc(text: str, owner_tokens=()) -> str:
        """Banka dökümü açıklamasından okunur başlık: 'POS ALIŞVERİŞ KART NO: 5124 **** İŞYERİ: SARPET GIDA MUTABAKAT: 123' → 'Sarpet Gıda'."""
        import difflib
        toks = (text or "").split()
        if not toks:
            return ""
        ft = [_fold_tr(t).strip(":;.,()-") for t in toks]
        # Para transferi: "RAMAZAN KILIÇ Ziraat Mobil Havale" → "Ramazan Kılıç (Havale)"
        kinds = [("havale", "Havale"), ("fast", "FAST"), ("eft", "EFT")]
        kind = next((lbl for key, lbl in kinds if any(f == key or f.startswith(key) for f in ft)), None)
        is_pos = any(f.startswith("isyer") or f in ("pos", "alisveris") for f in ft)
        if kind and not is_pos:
            stop = {"ziraat", "mobil", "havale", "fast", "eft", "giden", "gelen", "tarafindan", "gonderilen",
                    "aktarilan", "islemi", "islem", "referansli", "komisyonu", "tahsilati", "bankasi", "as", "a.s"}
            owner = {_fold_tr(o) for o in owner_tokens}
            name = []
            for t, f in zip(toks, ft):
                if f in stop or any(difflib.SequenceMatcher(None, f, w).ratio() >= 0.75 for w in ("ziraat", "mobil", "havale", "tarafindan", "gonderilen")):
                    if name:
                        break
                    continue
                if (not _re_mod.match(r"^[a-z]{2,}$", f) or any(difflib.SequenceMatcher(None, f, o).ratio() >= 0.8 for o in owner)
                        or (f.endswith("aat") and len(f) <= 6) or f.startswith("gond") or f.startswith("mob")):
                    continue
                if f not in (_fold_tr(x) for x in name):
                    name.append(t)
                if len(name) >= 3:
                    break
            if any(f.startswith("komisyon") for f in ft):
                return "Havale / EFT komisyonu"
            if name:
                nm = _clean_store_name(" ".join(name).upper())
                return f"{nm} ({kind})"
            if any(f.startswith("komisyon") for f in ft):
                return "Havale komisyonu"
        # İŞYERİ (OCR: "işYERfr", "işYERÜ", "İŞYERt" ...) sonrası = işyeri adı
        idx = next((i for i, f in enumerate(ft) if f.startswith("isyer") or f.startswith("isyer") or difflib.SequenceMatcher(None, f[:6], "isyeri").ratio() >= 0.8), None)
        if idx is not None and idx + 1 < len(toks):
            toks, ft = toks[idx + 1:], ft[idx + 1:]
        boiler = {"pos", "alisveris", "yurtici", "sanal", "kart", "no", "nu", "mutabakat", "isyeri", "ziraat", "mobil",
                  "islemi", "tarafindan", "referansli", "tutari", "provizyon"}
        out = []
        skip_num = False
        for t, f in zip(toks, ft):
            if f in ("mutabakat", "provizyon"):
                skip_num = True
                continue
            if skip_num and _re_mod.match(r"^[\d:;.\-]+$", f):
                skip_num = False
                continue
            skip_num = False
            if _re_mod.match(r"^[\d*.\-:;]+$", f) or not f:      # kart no parçaları, fiş/mutabakat numaraları
                continue
            if f in boiler or any(difflib.SequenceMatcher(None, f, b).ratio() >= 0.8 for b in ("ziraat", "mobil", "alisveris", "yurtici", "mutabakat")):
                continue
            out.append(t.strip(":;,"))
        title = " ".join(out).strip(" :-*.,") or " ".join(toks)
        if title.isupper() or sum(1 for c in title if c.isupper()) > len(title) * 0.6:
            title = _clean_store_name(title.upper())
        return title[:60]

    def parse_statement_table_words(words):
        """
        words: [(sayfa, satır_no, x, y, w, h, metin)] — Windows OCR veya OCR.space kelime kutuları.
        Dönüş: {"lines": [...], "closing_balance": float|None, "checked": n, "total": n} ya da None (tablo bulunamazsa).
        """
        if not words:
            return None
        pages = {}
        for wd in words:
            pages.setdefault(wd[0], []).append(wd)

        # 1) Her sayfayı satır eğimine göre düzelt (satır içindeki ilk/son kelimeden medyan eğim)
        def deskew(ws):
            by_line = {}
            for wd in ws:
                by_line.setdefault(wd[1], []).append(wd)
            slopes = []
            for lw in by_line.values():
                if len(lw) >= 2:
                    lw = sorted(lw, key=lambda w: w[2])
                    f, l = lw[0], lw[-1]
                    dx = (l[2] + l[4] / 2) - (f[2] + f[4] / 2)
                    if dx > 3 * max(1, f[5]):
                        slopes.append(((l[3] + l[5] / 2) - (f[3] + f[5] / 2)) / dx)
            k = sorted(slopes)[len(slopes) // 2] if slopes else 0.0
            if abs(k) > 0.35:
                k = 0.0
            return [{"x": w[2], "cx": w[2] + w[4] / 2, "y": (w[3] + w[5] / 2) - (w[2] + w[4] / 2) * k,
                     "w": w[4], "h": max(1, w[5]), "t": w[6], "ln": (w[0], w[1])} for w in ws]

        # 2) Sütun başlığı: Tarih + Açıklama + Tutar (+ Bakiye)
        cols = None
        rows = []
        owner_tokens = []
        for pno in sorted(pages):
            ws = deskew(pages[pno])
            if not owner_tokens:
                say = next((w for w in ws if _fold_tr(w["t"]).strip(":") in ("sayin", "sayn", "sayim", "musteri")), None)
                if say:
                    owner_tokens = [w["t"] for w in sorted(ws, key=lambda w: w["x"])
                                    if abs(w["y"] - say["y"]) < say["h"] * 0.7 and w["x"] > say["x"] and _re_mod.match(r"^[A-ZÇĞİÖŞÜ]{2,}$", w["t"])][:4]
            hdr = {}
            for w in ws:
                ft = _fold_tr(w["t"]).strip(":.")
                if ft in ("tarih", "fis", "aciklama", "tutar", "bakiye", "borc", "alacak") and ft not in hdr:
                    hdr[ft] = w
            header_y = None
            if "tarih" in hdr and "aciklama" in hdr and ("tutar" in hdr or "borc" in hdr):
                ys = [hdr[k]["y"] for k in hdr]
                if max(ys) - min(ys) < 2 * hdr["tarih"]["h"]:
                    cols = {k: v["x"] for k, v in hdr.items()}
                    header_y = max(ys)
            if not cols:
                continue
            desc_x = cols["aciklama"]
            amt_x = cols.get("tutar", cols.get("borc"))
            bal_x = cols.get("bakiye")
            body = [w for w in ws if header_y is None or w["y"] > header_y + w["h"] * 0.6]
            # Satır çapası: tarih + fiş no sütunundaki kelime kümesi (OCR tarihi bozsa bile fiş no satırı belli eder)
            left = sorted([w for w in body if w["x"] < desc_x - 10], key=lambda w: w["y"])
            clusters = []
            for w in left:
                if clusters and abs(clusters[-1][-1]["y"] - w["y"]) <= w["h"] * 0.6:
                    clusters[-1].append(w)
                else:
                    clusters.append([w])
            fis_x = cols.get("fis")
            anchors = []
            for cl in clusters:
                joined = "".join(w["t"] for w in cl)
                if sum(ch.isdigit() for ch in joined) < 2:
                    continue
                date_part = "".join(w["t"] for w in sorted(cl, key=lambda w: w["x"]) if fis_x is None or w["x"] < fis_x - 15)
                m = _DATE_TOKEN_RE.match(date_part.strip())
                digs = _re_mod.sub(r"\D", "", date_part)
                date_s = None
                if m:
                    date_s = date_part.strip()
                elif len(digs) == 8:
                    date_s = f"{digs[:2]}.{digs[2:4]}.{digs[4:]}"
                anchors.append({"y": sum(w["y"] for w in cl) / len(cl), "h": max(w["h"] for w in cl), "date": date_s,
                                "day": digs[:2] if len(digs) >= 2 else None, "members": cl})
            if not anchors:
                continue
            gaps = [b["y"] - a["y"] for a, b in zip(anchors, anchors[1:]) if b["y"] - a["y"] > 0]
            row_gap = sorted(gaps)[len(gaps) // 2] if gaps else anchors[0]["h"] * 3
            anchor_words = set(id(w) for a in anchors for w in a["members"])
            page_rows = [{"date": a["date"], "day": a["day"], "y": a["y"], "h": a["h"], "desc": [], "amt": [], "bal": []} for a in anchors]
            money_left = desc_x + 0.6 * (amt_x - desc_x)
            for w in body:
                if id(w) in anchor_words:
                    continue
                r = min(page_rows, key=lambda pr: abs(pr["y"] - w["y"]))
                dy = abs(r["y"] - w["y"])
                if dy > max(row_gap * 0.75, w["h"] * 1.6):
                    continue
                same_line = dy <= max(w["h"], r.get("h", w["h"])) * 0.7
                if bal_x is not None and w["x"] >= bal_x - 40:
                    if same_line and _looks_money(w["t"], loose=True):
                        r["bal"].append(w)
                elif w["x"] >= money_left and (bal_x is None or w["x"] < bal_x - 40) and (_looks_money(w["t"], loose=True) or w["t"].strip() in ("-", "+", "_")):
                    if same_line:
                        r["amt"].append(w)
                elif w["x"] >= desc_x - 25 and w["x"] < amt_x - 20:
                    r["desc"].append(w)
                # Fiş No sütunu (tarih ile açıklama arası) bilerek atlanır
            for r in page_rows:
                by_ln = {}
                for w in r["desc"]:
                    by_ln.setdefault(w["ln"], []).append(w)
                ordered = sorted(by_ln.values(), key=lambda lw: sum(w["y"] for w in lw) / len(lw))
                r["desc_text"] = " ".join(" ".join(w["t"] for w in sorted(lw, key=lambda w: w["x"])) for lw in ordered)
                r["amt_text"] = "".join(w["t"] for w in sorted(r["amt"], key=lambda w: w["x"]))
                r["bal_text"] = "".join(w["t"] for w in sorted(r["bal"], key=lambda w: w["x"]))
            rows.extend(page_rows)

        if len(rows) < 2:
            return None
        for i, r in enumerate(rows):
            if r["date"] and _DATE_TOKEN_RE.match(r["date"]):
                try:
                    m = _DATE_TOKEN_RE.match(r["date"])
                    datetime.date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
                    continue
                except ValueError:
                    pass
            nb = None
            for j in sorted(range(len(rows)), key=lambda j: abs(j - i)):
                if j != i and rows[j]["date"] and _DATE_TOKEN_RE.match(rows[j]["date"]):
                    nb = rows[j]["date"]
                    break
            if nb is None:
                r["date"] = None
                continue
            day = r.get("day")
            try:
                if day and 1 <= int(day) <= 31:
                    cand = f"{int(day):02d}{nb[2:]}"
                    m = _DATE_TOKEN_RE.match(cand)
                    datetime.date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
                    r["date"] = cand
                else:
                    r["date"] = nb
            except Exception:
                r["date"] = nb
        rows = [r for r in rows if r["date"] and (r["amt_text"] or r["bal_text"])]
        if len(rows) < 2:
            return None

        def _d(s_):
            m_ = _DATE_TOKEN_RE.match(s_)
            return datetime.date(int(m_.group(3)), int(m_.group(2)), int(m_.group(1)))
        try:
            desc_order = _d(rows[0]["date"]) >= _d(rows[-1]["date"])
            for i in range(1, len(rows) - 1):
                a_, b_, c_ = _d(rows[i - 1]["date"]), _d(rows[i]["date"]), _d(rows[i + 1]["date"])
                ok = (a_ >= b_ >= c_) if desc_order else (a_ <= b_ <= c_)
                if not ok and ((a_ >= c_) if desc_order else (a_ <= c_)):
                    rows[i]["date"] = rows[i - 1]["date"]
        except Exception:
            pass

        # 3) Bakiye zinciri: tutar_i = bakiye_i − bir önceki (daha eski) işlemin bakiyesi
        def ddate(s):
            m = _DATE_TOKEN_RE.match(s)
            return datetime.date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
        try:
            newest_first = ddate(rows[0]["date"]) >= ddate(rows[-1]["date"])
        except Exception:
            newest_first = True
        seq = rows if newest_first else list(reversed(rows))  # seq[i+1] her zaman daha eski

        amt_c, bal_c = [], []
        for r in seq:
            s, c = _money_candidates(r["amt_text"])
            opts = []
            for v, cost in c:
                opts.append((round(s * v, 2), cost))
                opts.append((round(-s * v, 2), cost + 0.4))
            amt_c.append(opts)
            _s, bc = _money_candidates(r["bal_text"])
            bal_c.append([(round(_s * v, 2), cost) for v, cost in bc] or [(None, 0.0)])

        n = len(seq)
        # Viterbi: durum = satırın bakiye adayı
        best = [dict() for _ in range(n)]
        for bi, (b, c) in enumerate(bal_c[n - 1]):
            best[n - 1][bi] = (c, None)
        for i in range(n - 2, -1, -1):
            for bi, (b, c) in enumerate(bal_c[i]):
                choice = None
                for bj, (cost_j, _) in best[i + 1].items():
                    b_old = bal_c[i + 1][bj][0]
                    if b is None or b_old is None:
                        trans = 1.0
                    else:
                        diff = round(b - b_old, 2)
                        m = [ac for av, ac in amt_c[i] if abs(av - diff) < 0.006]
                        trans = min(m) if m else 3.0
                    tot = c + trans + cost_j
                    if choice is None or tot < choice[0]:
                        choice = (tot, bj)
                best[i][bi] = choice
        bi = min(best[0], key=lambda k: best[0][k][0])
        path = []
        for i in range(n):
            path.append(bi)
            bi = best[i][bi][1] if i < n - 1 else None

        # 4) Satır tutarları (bakiye farkıyla eşleşen öncelikli) ve seçilen bakiyeler
        amts, bals = [], []
        for i in range(n):
            b = bal_c[i][path[i]][0]
            bals.append(b)
            amt = None
            if i < n - 1:
                b_old = bal_c[i + 1][path[i + 1]][0]
                if b is not None and b_old is not None:
                    diff = round(b - b_old, 2)
                    if any(abs(av - diff) < 0.006 for av, _ in amt_c[i]) or not amt_c[i]:
                        amt = diff
            if amt is None and amt_c[i]:
                amt = min(amt_c[i], key=lambda kv: kv[1])[0]
            amts.append(amt)

        # 5) Onarım: bakiye zincirindeki tutarsızlıkları tek rakam hatası / bakiye hatası / eksik satır olarak çöz
        def one_digit_apart(x, y):
            a_, b_ = f"{abs(x):.2f}", f"{abs(y):.2f}"
            return len(a_) == len(b_) and sum(1 for p, q in zip(a_, b_) if p != q) == 1
        extra = {}

        def seg_err(a, b):
            seg_sum = sum(x for x in amts[a:b] if x is not None) + sum(extra.get(k, 0.0) for k in range(a, b))
            return round((bals[a] - bals[b]) - seg_sum, 2)
        for _it in range(len(seq) + 5):
            known = [i for i in range(n) if bals[i] is not None]
            pairs = list(zip(known, known[1:]))
            bad = [(pi, a, b, seg_err(a, b)) for pi, (a, b) in enumerate(pairs) if abs(seg_err(a, b)) >= 0.006]
            if not bad:
                break
            pi, a, b, err = bad[0]
            if pi + 1 < len(pairs):
                b2, c2 = pairs[pi + 1]
                if abs(err + seg_err(b2, c2)) < 0.006:      # ortak bakiye yanlış okunmuş → düzelt
                    bals[b] = round(bals[b] + err, 2)
                    continue
            k_fix = next((k for k in range(a, b) if amts[k] is not None and one_digit_apart(amts[k], amts[k] + err)), None)
            if k_fix is not None:                           # tek rakamı yanlış okunmuş tutar
                amts[k_fix] = round(amts[k_fix] + err, 2)
                continue
            extra[b - 1] = round(extra.get(b - 1, 0.0) + err, 2)   # OCR'ın görmediği satır

        lines, checked = [], 0
        known = [i for i in range(n) if bals[i] is not None]
        ok_rows = set()
        for a, b in zip(known, known[1:]):
            seg_sum = round(sum(x for x in amts[a:b] if x is not None) + sum(extra.get(k, 0.0) for k in range(a, b)), 2)
            if abs((bals[a] - bals[b]) - seg_sum) < 0.006:
                ok_rows.update(range(a, b))
        closing = next((bals[i] for i in range(n) if bals[i] is not None), None)

        def fmt(v):
            return ("+" if v > 0 else "-") + f"{abs(v):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
        for i, r in enumerate(seq):
            amt = amts[i]
            r["amount"], r["bal_val"], r["verified"] = amt, bals[i], i in ok_rows
            if amt is not None and abs(amt) >= 0.005:
                checked += 1 if i in ok_rows else 0
                title = _clean_statement_desc(r["desc_text"], owner_tokens) or "Banka işlemi"
                lines.append(f"{r['date']} | {title} | {fmt(amt)}")
            if i in extra and abs(extra[i]) >= 0.005:
                lines.append(f"{r['date']} | Okunamayan işlem (bakiye farkı) | {fmt(extra[i])}")
        if not newest_first:
            lines.reverse()
        return {"lines": lines, "closing_balance": closing, "checked": checked, "total": len(lines), "rows": seq}

    # --- Kelime koordinatlı OCR (taranmış ekstre tabloları için) ---
    def _parse_word_tsv(out: str):
        words = []
        for ln in (out or "").splitlines():
            p_ = ln.split("\t")
            if len(p_) >= 7:
                try:
                    words.append((int(p_[0]), int(p_[1]), int(p_[2]), int(p_[3]), int(p_[4]), int(p_[5]), "\t".join(p_[6:]).strip()))
                except ValueError:
                    pass
        return words

    def _ocr_space_words_from_image(img_path: str, page_no: int = 0):
        """OCR.space kelime kutuları (telefon / Windows dışı). Fotoğraf önce ≤1 MB'a küçültülür."""
        try:
            import urllib.request, urllib.parse, base64, json
            up = _shrink_image_for_upload(img_path)
            with open(up, "rb") as f:
                raw = f.read()
            if not raw or len(raw) > 1024 * 1024:
                return []
            fields = {"apikey": "helloworld", "base64Image": f"data:image/jpeg;base64,{base64.b64encode(raw).decode('ascii')}",
                      "language": "tur", "isOverlayRequired": "true", "isTable": "true", "scale": "true", "OCREngine": "2"}
            req = urllib.request.Request("https://api.ocr.space/parse/image", data=urllib.parse.urlencode(fields).encode("utf-8"),
                                         headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=60) as resp:
                res = json.loads(resp.read().decode("utf-8"))
            words = []
            for pr in (res.get("ParsedResults") or []):
                for li, ln in enumerate((pr.get("TextOverlay") or {}).get("Lines") or [], 1):
                    for w in ln.get("Words") or []:
                        try:
                            words.append((page_no, li, int(w["Left"]), int(w["Top"]), int(w["Width"]), int(w["Height"]), str(w["WordText"])))
                        except Exception:
                            pass
            return words
        except Exception:
            return []

    def _pdf_page_images(pdf_path: str, password: str = ""):
        """Taranmış PDF'in her sayfasındaki en büyük gömülü görseli geçici dosyaya çıkarır (pypdf ile, telefonda da çalışır)."""
        out = []
        try:
            import pypdf, tempfile
            reader = pypdf.PdfReader(pdf_path)
            if reader.is_encrypted:
                try:
                    reader.decrypt(password or "")
                except Exception:
                    return []
            for pno, pg in enumerate(reader.pages[:15]):
                try:
                    imgs = list(pg.images)
                except Exception:
                    imgs = []
                if not imgs:
                    continue
                best = max(imgs, key=lambda im: len(im.data))
                ext = os.path.splitext(best.name)[1] or ".jpg"
                pth = os.path.join(tempfile.gettempdir(), f"finanskoc_sayfa_{pno}{ext}")
                with open(pth, "wb") as wf:
                    wf.write(best.data)
                out.append((pno, pth))
        except Exception:
            pass
        return out

    def ocr_statement_words(pdf_path: str, password: str = ""):
        """Taranmış ekstre için kelime+koordinat listesi: önce Windows çevrimdışı OCR, olmazsa sayfa sayfa OCR.space."""
        if os.name == "nt":
            w = _parse_word_tsv(_windows_ocr(pdf_path, password=password, timeout=300, words=True))
            if w:
                _ocr_meta["engine"] = "Çevrimdışı OCR (tablo)"
                return w
        words = []
        for pno, img in _pdf_page_images(pdf_path, password):
            words.extend(_ocr_space_words_from_image(img, pno))
        if words:
            _ocr_meta["engine"] = "Çevrimiçi OCR (tablo)"
        return words

    # ==========================================
    # MODAL DİYALOGLARI
    # ==========================================
    
    # 1. YENİ HARCAMA / GELİR EKLE DIALOGU (TAKVİM SEÇİCİ & GERÇEK KAMERA FİŞ OCR DESTEKLİ)
    selected_trans_date = {"date": get_active_date()}
    input_title = ft.TextField(label="Açıklama / Başlık", prefix_icon=Icons.EDIT, border_radius=10)
    input_amount = ft.TextField(label="Tutar (₺)", prefix_icon=Icons.ATTACH_MONEY, keyboard_type=ft.KeyboardType.NUMBER, border_radius=10)
    input_category = ft.Dropdown(
        label="Kategori",
        options=[
            Option("Market"),
            Option("Yeme & İçme"),
            Option("Ulaşım / Akaryakıt"),
            Option("Alışveriş & Giyim"),
            Option("Faturalar & Abonelik"),
            Option("Eğlence"),
            Option("Maaş / Gelir"),
            Option("Diğer"),
        ],
        value="Market",
        border_radius=10
    )
    input_type = ft.RadioGroup(
        content=ft.Row([
            ft.Radio(value="Gider", label="Gider"),
            ft.Radio(value="Gelir", label="Gelir"),
        ]),
        value="Gider"
    )
    input_account = ft.Dropdown(label="Hesap / Kart", border_radius=10)
    
    input_installments = ft.Dropdown(
        label="Taksit Sayısı",
        options=[
            Option("1", "Tek Çekim (Peşin)"),
            Option("2", "2 Taksit"),
            Option("3", "3 Taksit"),
            Option("4", "4 Taksit"),
            Option("6", "6 Taksit"),
            Option("9", "9 Taksit"),
            Option("12", "12 Taksit"),
        ],
        value="1",
        border_radius=10
    )

    trans_date_label = ft.Text(f"📅 İşlem Tarihi: {format_turkish_date(selected_trans_date['date'], False)}", size=12.5, color=T["text"], weight=ft.FontWeight.W_500)

    def on_trans_date_picked(e):
        if trans_date_picker.value:
            picked = trans_date_picker.value
            if isinstance(picked, datetime.datetime):
                picked = picked.date()
            selected_trans_date["date"] = picked
            trans_date_label.value = f"📅 İşlem Tarihi: {format_turkish_date(picked, False)}"
            page.update()

    trans_date_picker = ft.DatePicker(
        first_date=datetime.date(2023, 1, 1),
        last_date=datetime.date(2030, 12, 31),
        help_text="İşlem Tarihini Seçin",
        cancel_text="İptal",
        confirm_text="Seç",
        on_change=on_trans_date_picked
    )

    def open_trans_date_picker(e=None):
        trans_date_picker.value = selected_trans_date["date"]
        show_popup(trans_date_picker)

    trans_date_row = ft.Container(
        content=ft.Row([
            trans_date_label,
            TextButton("Takvimden Seç", on_click=open_trans_date_picker)
        ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
        padding=pad.symmetric(horizontal=12, vertical=4),
        border_radius=10,
        bgcolor=T["bg"],
        border=border.all(1, T["line"])
    )
    
    is_shared_check = ft.Checkbox(value=False)
    input_split_persons = ft.TextField(label="Toplam Kişi Sayısı", value="2", keyboard_type=ft.KeyboardType.NUMBER, visible=False, border_radius=10)
    input_other_person_name = ft.TextField(label="Alacaklı Kişi/Grup Adı", value="Arkadaşlar", visible=False, border_radius=10)

    def on_shared_toggle(e=None):
        input_split_persons.visible = bool(is_shared_check.value)
        input_other_person_name.visible = bool(is_shared_check.value)
        page.update()

    is_shared_check.on_change = on_shared_toggle

    shared_toggle_row = ft.Container(
        content=ft.Row([
            is_shared_check,
            ft.Text("Ortak Harcama (Hesabı Arkadaşlarla Bölüş)", size=12.5, color=T["text"], expand=True)
        ], spacing=8),
        on_click=lambda e: (setattr(is_shared_check, "value", not is_shared_check.value), on_shared_toggle())
    )

    # 4. GERÇEK KAMERA İLE FİŞ / FATURA TARAMA (OCR / VISION) MODÜLÜ (SIFIR RASTGELE VERİ)
    camera_permission_granted = {"granted": False}
    camera_watcher_state = {"watching": False}
    ocr_progress = ft.ProgressBar(visible=False, color=ACCENT)
    ocr_status_text = ft.Text("", size=12, color=TEXT_MUTED, italic=True)
    ocr_raw_input = ft.TextField(
        label="Okunan Fiş / Fatura OCR Metni",
        multiline=True,
        min_lines=4,
        max_lines=6,
        text_size=11.5,
        border_radius=10,
        visible=False
    )

    def apply_parsed_receipt_to_form(parsed, source_label="Kamera OCR"):
        ocr_progress.visible = False
        if not parsed or (not parsed.get("title") and parsed.get("amount", 0) <= 0):
            ocr_status_text.value = "⚠️ Görselde okunabilir bir fiş tutarı veya işyeri adı tespit edilemedi."
            ocr_status_text.color = WARNING
            page.update()
            notify("⚠️ Fiş üzerinde tutar okunamadı. Lütfen daha net bir fotoğraf çekin veya seçin.", WARNING)
            return

        if parsed.get("title"):
            input_title.value = parsed["title"]
        if parsed.get("amount", 0) > 0:
            input_amount.value = f"{parsed['amount']:.2f}"
        input_category.value = parsed["category"]
        input_type.value = "Gider"
        selected_trans_date["date"] = parsed["date"]
        trans_date_label.value = f"📅 İşlem Tarihi: {format_turkish_date(parsed['date'], False)}"
        ocr_status_text.color = ACCENT
        ocr_status_text.value = (
            f"✅ [{source_label}] İşyeri: {parsed['title'] or 'Belirtilmedi'} • "
            f"Tarih: {format_turkish_date(parsed['date'], False)} • "
            f"Tutar: {format_tl(parsed['amount']) if parsed.get('amount', 0) > 0 else 'Okunamadı'}"
        )
        page.update()
        notify(f"📷 Fiş Okundu: {parsed['title'] or 'Fiş'} ({format_tl(parsed['amount'])}) forma dolduruldu! 🧾", ACCENT)

    def request_camera_permission():
        camera_permission_granted["granted"] = True
        return True

    def analyze_custom_ocr_text(e=None):
        raw_val = (ocr_raw_input.value or "").strip()
        if not raw_val:
            notify("Lütfen okunacak fiş metnini girin veya kamera/dosya ile fiş yükleyin!", WARNING)
            return
        parsed = parse_receipt_ocr_text(raw_val)
        apply_parsed_receipt_to_form(parsed, source_label="Fiş Metin Analizi")

    def process_receipt_file_path(f_path: str):
        """Seçilen veya kamerayla çekilen gerçek dosyayı (Görsel / PDF / Metin) okur. Asla rastgele veri üretmez."""
        if not f_path or not os.path.exists(f_path):
            ocr_progress.visible = False
            page.update()
            return

        f_name = os.path.basename(f_path)
        ext = os.path.splitext(f_name)[1].lower()
        ocr_progress.visible = True
        ocr_status_text.color = TEXT_MUTED
        ocr_status_text.value = f"🔍 '{f_name}' dosyası gerçek OCR ile okunuyor, lütfen bekleyin..."
        page.update()

        def _worker():
            extracted_text = ""
            if ext == ".pdf":
                extracted_text = extract_text_from_pdf_file(f_path)
            elif ext in (".jpg", ".jpeg", ".png", ".bmp", ".webp", ".gif", ".tif", ".tiff"):
                extracted_text = run_real_image_ocr(f_path)
            else:
                try:
                    with open(f_path, "r", encoding="utf-8") as rf:
                        extracted_text = rf.read()
                except UnicodeDecodeError:
                    try:
                        with open(f_path, "r", encoding="cp1254", errors="ignore") as rf:
                            extracted_text = rf.read()
                    except Exception:
                        extracted_text = ""
                except Exception:
                    extracted_text = ""

            extracted_text = (extracted_text or "").strip()
            if not extracted_text:
                ocr_progress.visible = False
                ocr_status_text.color = DANGER
                if ext == ".pdf" and _ocr_meta.get("locked"):
                    ocr_status_text.value = f"🔒 '{f_name}' şifreli bir PDF. Şifresiz e-fatura seçin veya fişin fotoğrafını yükleyin."
                elif os.name != "nt":
                    if _ocr_meta.get("too_big"):
                        ocr_status_text.value = f"❌ '{f_name}' çok büyük (1 MB üstü) ve küçültülemedi. Daha düşük çözünürlükte çekip tekrar deneyin."
                    else:
                        ocr_status_text.value = f"❌ '{f_name}' okunamadı. Telefonda fiş okuma internet ister: bağlantını kontrol edip tekrar dene (OCR servisi yoğunsa 1 dk sonra)."
                else:
                    ocr_status_text.value = f"❌ '{f_name}' dosyasından metin okunamadı. Lütfen net bir fiş fotoğrafı veya PDF seçin."
                page.update()
                notify(f"'{f_name}' içerisinden fiş metni okunamadı!", DANGER)
                return

            ocr_raw_input.value = extracted_text
            ocr_raw_input.visible = True
            parsed = parse_receipt_ocr_text(extracted_text)
            engine = _ocr_meta.get("engine") or "Metin"
            apply_parsed_receipt_to_form(parsed, source_label=f"{engine} • {f_name}")

        _run_bg(_worker)

    def get_bridge_base_url() -> str:
        if os.environ.get("FLET_PLATFORM") in ("android", "ios"):
            return "http://127.0.0.1:8551"
        try:
            import socket
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(("8.8.8.8", 80))
            ip = s.getsockname()[0]
            s.close()
            return f"http://{ip}:8551"
        except Exception:
            return "http://127.0.0.1:8551"

    # --- FLET 1.0+ UYUMLU DOSYA SEÇİCİ & URL AÇICI ---
    # Flet 1.0'da page.launch_url kaldırıldı; eski kodda web/telefon modunda butonlar hiçbir şey yapmıyordu.
    # Flet 1.0+ ise yerel FilePicker servisi (with_data=True) kullanılır: Masaüstü, tarayıcı (Cloudflare tüneli dahil)
    # ve telefonda dosya baytlarını doğrudan Python'a getirir, ayrı 8551 köprüsüne gerek kalmaz.
    _native_fp = {"fp": None}
    try:
        import inspect as _inspect_mod
        if hasattr(ft, "FilePicker") and _inspect_mod.iscoroutinefunction(getattr(ft.FilePicker, "pick_files", None)):
            _native_fp["fp"] = ft.FilePicker()
    except Exception:
        _native_fp["fp"] = None

    # Flet 0.x (APK, flet==0.28.3): FilePicker overlay kontrolüdür ve sonucu on_result ile gelir.
    # Android dosyayı uygulamanın önbelleğine kopyalar ve gerçek bir yol (path) verir.
    _legacy_fp = {"fp": None, "kind": "receipt"}

    def _on_legacy_pick_result(e):
        files = getattr(e, "files", None) or []
        kind = _legacy_fp["kind"]
        if not files:
            if kind == "statement":
                stmt_progress.visible = False
            else:
                ocr_progress.visible = False
                ocr_status_text.value = "ℹ️ Dosya seçimi iptal edildi."
            page.update()
            return
        f_path = getattr(files[0], "path", None)
        if not f_path or not os.path.exists(f_path):
            notify("Seçilen dosyaya erişilemedi. Dosyayı telefon hafızasına indirip tekrar seçin.", DANGER)
            return
        if kind == "statement":
            process_statement_file_path(f_path)
        else:
            process_receipt_file_path(f_path)

    if _native_fp["fp"] is None and _is_mobile_platform() and hasattr(ft, "FilePicker"):
        try:
            _legacy_fp["fp"] = ft.FilePicker(on_result=_on_legacy_pick_result)
            page.overlay.append(_legacy_fp["fp"])
        except Exception:
            _legacy_fp["fp"] = None

    def open_external_url(url: str) -> bool:
        try:
            if hasattr(page, "launch_url"):
                page.launch_url(url)  # Flet 0.x
                return True
            if hasattr(ft, "UrlLauncher") and hasattr(page, "run_task"):
                async def _go():
                    await ft.UrlLauncher().launch_url(url)
                page.run_task(_go)  # Flet 1.0+
                return True
        except Exception:
            pass
        return False

    def pick_file_native(kind: str) -> bool:
        """Flet 1.0+ FilePicker ile dosya seçtirir; uygun değilse False döner (eski yöntemlere düşülür)."""
        fp = _native_fp["fp"]
        if fp is None and _legacy_fp["fp"] is not None:
            try:
                _legacy_fp["kind"] = kind
                if kind == "statement":
                    exts, title = ["pdf", "csv", "txt"], "Hesap Dökümü / Ekstre Seçin"
                else:
                    exts, title = ["jpg", "jpeg", "png", "webp", "pdf"], "Fiş Fotoğrafı veya PDF Fatura Seçin"
                _legacy_fp["fp"].pick_files(
                    dialog_title=title,
                    file_type=ft.FilePickerFileType.CUSTOM,
                    allowed_extensions=exts,
                    allow_multiple=False,
                )
                return True
            except Exception as ex:
                notify(f"Dosya seçici açılamadı: {ex}", DANGER)
                return False
        if fp is None or not hasattr(page, "run_task"):
            return False

        async def _pick():
            import tempfile
            try:
                if kind == "statement":
                    exts = ["pdf", "csv", "txt"]
                    title = "Hesap Dökümü / Ekstre Seçin"
                else:
                    exts = ["jpg", "jpeg", "png", "webp", "bmp", "heic", "pdf", "txt"]
                    title = "Fiş Fotoğrafı veya PDF Fatura Seçin"
                ftype = getattr(getattr(ft, "FilePickerFileType", None), "CUSTOM", None)
                kwargs = {"dialog_title": title, "allow_multiple": False, "with_data": True}
                if ftype is not None:
                    kwargs.update({"file_type": ftype, "allowed_extensions": exts})
                files = await fp.pick_files(**kwargs)
                if not files:
                    if kind == "statement":
                        stmt_progress.visible = False
                    else:
                        ocr_progress.visible = False
                        ocr_status_text.value = "ℹ️ Dosya seçimi iptal edildi."
                    page.update()
                    return
                f = files[0]
                f_path = getattr(f, "path", None)
                if not (f_path and os.path.exists(f_path)):
                    data = getattr(f, "bytes", None)
                    if not data:
                        notify("Seçilen dosyanın içeriği alınamadı!", DANGER)
                        return
                    safe_name = os.path.basename(getattr(f, "name", "") or ("ekstre.pdf" if kind == "statement" else "fis.jpg"))
                    f_path = os.path.join(tempfile.gettempdir(), f"finanskoc_{safe_name}")
                    with open(f_path, "wb") as wf:
                        wf.write(bytes(data))
                if kind == "statement":
                    process_statement_file_path(f_path)
                else:
                    process_receipt_file_path(f_path)
            except Exception as ex:
                notify(f"Dosya seçici açılamadı: {ex}", DANGER)

        page.run_task(_pick)
        return True

    # --- UYGULAMA İÇİ KAMERA (flet-camera) ---
    # Eski APK'da "Kamerayı Aç" Chrome'u açıyordu; Chrome öndeyken Android FinansKoç'u donduruyor ve
    # çekilen fotoğraf uygulamaya hiç ulaşmıyordu (galeri çalışıyor, kamera çalışmıyor sorunu).
    # Artık kamera önizlemesi uygulamanın içinde açılır, çekilen kare doğrudan geçerli bir .jpg dosyasına yazılıp OCR'a verilir.
    try:
        import flet_camera as _fcam
    except Exception:
        _fcam = None
    _cam_state = {"ctrl": None, "busy": False, "ready": False}
    cam_status_text = ft.Text("", size=11.5, color=TEXT_MUTED, text_align=ft.TextAlign.CENTER)
    cam_holder = ft.Container(height=380, bgcolor="#000000", border_radius=12, alignment=ft.Alignment(0, 0),
                              clip_behavior=ft.ClipBehavior.HARD_EDGE)

    def _camera_supported() -> bool:
        return _fcam is not None and hasattr(page, "run_task") and (_is_mobile_platform() or bool(getattr(page, "web", False)))

    def _cam_message(msg, color=None):
        cam_status_text.value = msg
        cam_status_text.color = color or TEXT_MUTED
        try:
            page.update()
        except Exception:
            pass

    def _cam_release():
        _cam_state.update({"ctrl": None, "busy": False, "ready": False})
        cam_holder.content = None

    def _close_camera_dialog(e=None, msg=None):
        _cam_release()
        close_popup(camera_dialog, reset=False)
        if msg:
            ocr_progress.visible = False
            ocr_status_text.color = WARNING
            ocr_status_text.value = msg
            try:
                page.update()
            except Exception:
                pass

    def _friendly_camera_error(ex) -> str:
        t = str(ex or "").lower()
        if "denied" in t or "permission" in t or "access" in t:
            return "🚫 Kamera izni verilmedi. Ayarlar > Uygulamalar > FinansKoç > İzinler'den Kamera'ya izin verin ya da 'Galeriden Seç'i kullanın."
        if "timeout" in t or isinstance(ex, TimeoutError):
            return "⏳ Kamera yanıt vermedi. İzin penceresini onayladıysanız 'Tekrar Dene'ye basın."
        if "no_camera" in t or "notfound" in t or "not found" in t:
            return "📷 Bu cihazda kullanılabilir kamera bulunamadı. 'Galeriden Seç' ile devam edin."
        return f"❌ Kamera açılamadı ({str(ex)[:80]}). 'Galeriden Seç' ile devam edebilirsiniz."

    async def _cam_invoke(cam, method, args=None, timeout=90):
        try:
            return await cam._invoke_method(method, args, timeout=timeout)
        except TypeError:
            return await cam._invoke_method(method, args)

    async def _cam_start():
        if _cam_state["busy"]:
            return
        _cam_state["busy"] = True
        _cam_state["ready"] = False
        _cam_message("📷 Kamera başlatılıyor... (ilk kullanımda kamera iznini onaylayın)")
        try:
            cam = _fcam.Camera(expand=True, preview_enabled=True)
            _cam_state["ctrl"] = cam
            cam_holder.content = cam
            page.update()
            cams = await cam.get_available_cameras()
            if not cams:
                raise RuntimeError("no_camera")
            back = next((c for c in cams if getattr(c, "lens_direction", None) == _fcam.CameraLensDirection.BACK), cams[0])
            await _cam_invoke(cam, "initialize", {
                "description": back,
                "resolution_preset": _fcam.ResolutionPreset.HIGH,
                "enable_audio": False,
                "fps": None, "video_bitrate": None, "audio_bitrate": None,
                "image_format_group": None,
            })
            try:
                await cam.set_focus_mode(_fcam.FocusMode.AUTO)
            except Exception:
                pass
            _cam_state["ready"] = True
            _cam_message("✅ Fişi çerçeveye sığdırın ve '📸 Çek'e basın.", ACCENT)
        except Exception as ex:
            _cam_state["ready"] = False
            cam_holder.content = ft.Icon(Icons.NO_PHOTOGRAPHY, color=TEXT_MUTED, size=48)
            _cam_message(_friendly_camera_error(ex), DANGER)
        finally:
            _cam_state["busy"] = False

    def _save_captured_image(data) -> str:
        """Kameradan dönen baytları doğrular, gerekirse küçültür ve geçerli bir yerel .jpg yoluna yazar."""
        import tempfile, io, time as _t
        if not data:
            raise ValueError("empty")
        data = bytes(data)
        if len(data) < 1024:
            raise ValueError("empty")
        out_path = os.path.join(tempfile.gettempdir(), f"finanskoc_kamera_{int(_t.time())}.jpg")
        try:
            from PIL import Image
            img = Image.open(io.BytesIO(data))
            img.load()
            if img.width < 50 or img.height < 50:
                raise ValueError("corrupt")
            try:
                from PIL import ImageOps
                img = ImageOps.exif_transpose(img)
            except Exception:
                pass
            img = img.convert("RGB")
            img.thumbnail((2000, 2000))
            img.save(out_path, "JPEG", quality=88)
        except ImportError:
            with open(out_path, "wb") as wf:
                wf.write(data)
        except ValueError:
            raise
        except Exception:
            raise ValueError("corrupt")
        if not os.path.exists(out_path) or os.path.getsize(out_path) < 1024:
            raise ValueError("empty")
        return out_path

    async def _cam_capture():
        cam = _cam_state["ctrl"]
        if cam is None or not _cam_state["ready"] or _cam_state["busy"]:
            _cam_message("⏳ Kamera henüz hazır değil. Birkaç saniye bekleyin veya 'Tekrar Dene'ye basın.", WARNING)
            return
        _cam_state["busy"] = True
        _cam_message("📸 Fotoğraf çekiliyor...")
        try:
            data = await _cam_invoke(cam, "take_picture", None, timeout=30)
            f_path = _save_captured_image(data)
        except ValueError as ex:
            _cam_state["busy"] = False
            msg = "boş" if str(ex) == "empty" else "bozuk"
            _cam_message(f"⚠️ Çekilen görüntü {msg} geldi. Tekrar çekin veya 'Galeriden Seç'i kullanın.", WARNING)
            return
        except Exception as ex:
            _cam_state["busy"] = False
            _cam_message(_friendly_camera_error(ex), DANGER)
            return
        _close_camera_dialog()
        process_receipt_file_path(f_path)

    def _cam_gallery(e=None):
        _close_camera_dialog()
        ocr_progress.visible = False
        ocr_status_text.color = TEXT_MUTED
        ocr_status_text.value = "🖼️ Galeriden fiş fotoğrafını veya PDF faturayı seçin."
        page.update()
        trigger_receipt_file_picker()

    def _cam_cancel(e=None):
        _close_camera_dialog(msg="ℹ️ Fotoğraf çekimi iptal edildi. İsterseniz 'Fotoğraf / PDF Seç' ile galeriden yükleyin.")

    camera_dialog = ft.AlertDialog(
        modal=True,
        title=ft.Row([ft.Icon(Icons.CAMERA_ALT, color=ACCENT, size=20),
                      ft.Text("Fiş Fotoğrafı Çek", size=15, weight=ft.FontWeight.BOLD, color=T["text"])], spacing=8),
        content=ft.Container(width=340, content=ft.Column([
            cam_holder,
            cam_status_text,
            ft.Row([
                Button("📸 Çek", bgcolor=ACCENT, color="white", expand=True, on_click=lambda e: page.run_task(_cam_capture)),
                Button("🔄 Tekrar Dene", bgcolor=T["line"], color=T["text"], expand=True, on_click=lambda e: page.run_task(_cam_start)),
            ], spacing=8),
            Button("🖼️ Galeriden Seç", bgcolor=T["line"], color=T["text"], on_click=_cam_gallery),
        ], spacing=8, tight=True)),
        actions=[TextButton("İptal", on_click=_cam_cancel)],
    )

    def open_in_app_camera() -> bool:
        if not _camera_supported():
            return False
        try:
            _cam_release()
            cam_status_text.value = ""
            show_popup(camera_dialog)
            page.run_task(_cam_start)
            return True
        except Exception as ex:
            notify(_friendly_camera_error(ex), DANGER)
            return False

    def open_real_camera_and_scan(e=None):
        """
        Kamera butonuna basıldığında:
        - Windows PC'de gerçek Windows Kamera uygulamasını ('microsoft.windows.camera:') açar ve
          çekilen fotoğrafı Film Rulosu (Camera Roll) klasöründen otomatik yakalayıp gerçek OCR ile okur.
        - Mobil / Android / Web'de doğrudan telefonun kamerasını açan yerel yakalama ekranını başlatır.
        Kesinlikle rastgele veri eklemez.
        """
        request_camera_permission()
        is_mobile_or_web = (
            _is_mobile_platform()
            or bool(getattr(page, "web", False))
        )

        if is_mobile_or_web:
            ocr_progress.visible = True
            ocr_status_text.color = ACCENT
            ocr_status_text.value = "📸 Telefonda açılan menüden 'Kamera'yı seçip fişi çekin veya galeriden seçin; otomatik okunacaktır."
            page.update()
            # Uygulama içi kamera (Android/iOS/Web): fotoğraf uygulamadan çıkmadan çekilir
            if open_in_app_camera():
                ocr_status_text.value = "📸 Kamera açıldı. Fişi çekin; tutar ve işyeri otomatik okunacak."
                page.update()
                return
            if _is_mobile_platform():
                ocr_status_text.value = "ℹ️ Uygulama içi kamera kullanılamıyor; galeriden fiş fotoğrafı seçin."
                page.update()
            if pick_file_native("receipt"):
                return
            if not open_external_url(f"{get_bridge_base_url()}/camera"):
                ocr_progress.visible = False
                ocr_status_text.value = "❌ Kamera / dosya seçici bu cihazda açılamadı."
                page.update()
            return

        # Masaüstü (Windows PC): Gerçek Windows Kamerasını aç ve çekilen fotoğrafı izle
        try:
            if os.name == "nt":
                os.startfile("microsoft.windows.camera:")
            else:
                import webbrowser
                webbrowser.open("http://127.0.0.1:8551/camera")
        except Exception:
            pass

        ocr_progress.visible = True
        ocr_status_text.color = ACCENT
        ocr_status_text.value = (
            "📸 Kamera açıldı! Fişin fotoğrafını çekin; çektiğiniz an otomatik algılanıp okunacaktır "
            "(veya 'Dosya / Fotoğraf Seç' butonuyla dosyayı seçebilirsiniz)..."
        )
        page.update()
        notify("📸 Kamera açıldı! Fişin fotoğrafını çektiğinizde otomatik okunacaktır.", ACCENT)

        if camera_watcher_state["watching"]:
            return

        def _watch_camera_roll():
            import time
            camera_watcher_state["watching"] = True
            start_ts = time.time()
            home = os.path.expanduser("~")
            candidate_dirs = [
                os.path.join(home, "Pictures", "Camera Roll"),
                os.path.join(home, "OneDrive", "Pictures", "Camera Roll"),
                os.path.join(home, "Resimler", "Film Rulosu"),
                os.path.join(home, "OneDrive", "Resimler", "Film Rulosu"),
                os.path.join(home, "Pictures"),
                os.path.join(home, "OneDrive", "Pictures"),
            ]
            existing_Dirs = [d for d in candidate_dirs if os.path.isdir(d)]
            while time.time() - start_ts < 90:
                for d in existing_Dirs:
                    try:
                        for fn in os.listdir(d):
                            if fn.lower().endswith((".jpg", ".jpeg", ".png")):
                                full_p = os.path.join(d, fn)
                                mtime = os.path.getmtime(full_p)
                                if mtime >= start_ts - 1.0 and os.path.getsize(full_p) > 1024:
                                    time.sleep(0.6)
                                    camera_watcher_state["watching"] = False
                                    process_receipt_file_path(full_p)
                                    return
                    except Exception:
                        pass
                time.sleep(1.0)
            camera_watcher_state["watching"] = False
            ocr_progress.visible = False
            page.update()

        _run_bg(_watch_camera_roll)

    def trigger_receipt_file_picker(e=None):
        """Galeriden / Bilgisayardan gerçek fiş fotoğrafı (.jpg/.png) veya e-fatura (.pdf) seçtirir."""
        request_camera_permission()
        is_mobile_or_web = (
            _is_mobile_platform()
            or bool(getattr(page, "web", False))
        )
        if is_mobile_or_web:
            if pick_file_native("receipt"):
                return
            if open_external_url(f"{get_bridge_base_url()}/camera"):
                return
            notify("Dosya seçici bu cihazda açılamadı.", DANGER)
            return

        def _open_tk_receipt_dialog():
            try:
                import tkinter as tk
                from tkinter import filedialog
                root = tk.Tk()
                root.withdraw()
                root.attributes("-topmost", True)
                f_path = filedialog.askopenfilename(
                    parent=root,
                    title="Fiş Fotoğrafı veya PDF Fatura Seçin",
                    filetypes=[
                        ("Fiş Görseli & PDF", "*.jpg *.jpeg *.png *.bmp *.webp *.pdf *.txt"),
                        ("Tüm Dosyalar", "*.*")
                    ]
                )
                root.destroy()
                if f_path and os.path.exists(f_path):
                    process_receipt_file_path(f_path)
                else:
                    ocr_progress.visible = False
                    ocr_status_text.value = "ℹ️ Dosya seçimi iptal edildi."
                    page.update()
            except Exception as ex:
                notify(f"Dosya seçici açılamadı: {ex}", DANGER)

        _run_bg(_open_tk_receipt_dialog)

    ocr_picker_btn = ft.Container(
        content=ft.Column([
            ft.Row([
                ft.Icon(Icons.CAMERA_ALT, color=ACCENT, size=18),
                ft.Text("Kamera ile Fiş / Fatura Tarama (Gerçek OCR)", size=12.5, weight=ft.FontWeight.BOLD, color=T["text"], expand=True),
                ft.Container(
                    content=ft.Text("Gerçek OCR", size=9.5, color="white", weight=ft.FontWeight.BOLD),
                    bgcolor="#065F46",
                    padding=pad.symmetric(horizontal=6, vertical=2),
                    border_radius=6
                )
            ], spacing=6),
            ft.Row([
                Button(
                    "📸 Kamerayı Aç & Çek",
                    bgcolor=PRIMARY,
                    color="white",
                    expand=True,
                    on_click=open_real_camera_and_scan
                ),
                Button(
                    "🖼️ Fotoğraf / PDF Seç",
                    bgcolor=T["line"],
                    color=T["text"],
                    expand=True,
                    on_click=trigger_receipt_file_picker
                ),
            ], spacing=8),
            ft.Row([
                TextButton(
                    "📝 Okunan Metni Göster / Düzenle",
                    on_click=lambda e: (setattr(ocr_raw_input, "visible", not ocr_raw_input.visible), page.update())
                ),
                TextButton(
                    "🔍 Metni Tekrar Analiz Et",
                    on_click=analyze_custom_ocr_text
                ),
            ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
            ocr_raw_input,
        ], spacing=6),
        padding=10,
        border_radius=12,
        bgcolor=T["bg"],
        border=border.all(1, T["line"])
    )

    def refresh_account_dropdown():
        selected_trans_date["date"] = get_active_date()
        trans_date_label.value = f"📅 İşlem Tarihi: {format_turkish_date(selected_trans_date['date'], False)}"
        conn = get_db()
        cur = conn.cursor()
        cur.execute("SELECT id, name, type, balance, total_limit, current_debt FROM accounts")
        accs = cur.fetchall()
        opts = []
        for a in accs:
            if a["type"] == "Kredi Kartı":
                avail_lim = max(0.0, (a["total_limit"] or 0.0) - (a["current_debt"] or 0.0))
                opts.append(Option(str(a["id"]), f"💳 {a['name']} (Kullanılabilir Limit: {format_tl(avail_lim)})"))
            else:
                opts.append(Option(str(a["id"]), f"🏦 {a['name']} (Bakiye: {format_tl(a['balance'])})"))
        input_account.options = opts
        if accs:
            input_account.value = str(accs[0]["id"])
        conn.close()

    def save_transaction_submit(e):
        try:
            total_amt = float(input_amount.value.replace(",", "."))
            if total_amt <= 0:
                notify("Geçerli bir tutar giriniz!", DANGER)
                return
        except Exception:
            notify("Lütfen sayısal bir tutar giriniz!", DANGER)
            return

        if not input_title.value.strip():
            notify("Lütfen bir açıklama giriniz!", DANGER)
            return

        if not input_account.value:
            notify("Lütfen önce bir Banka veya Kredi Kartı tanımlayın!", WARNING)
            return

        acc_id = int(input_account.value)
        trans_type = input_type.value
        cat = input_category.value
        title = input_title.value.strip()
        installments = int(input_installments.value)
        is_shared = 1 if is_shared_check.value else 0
        
        conn = get_db()
        cur = conn.cursor()
        cur.execute("SELECT * FROM accounts WHERE id = ?", (acc_id,))
        acc = cur.fetchone()
        if not acc:
            conn.close()
            notify("Seçilen hesap bulunamadı!", DANGER)
            return

        is_credit_card = (acc["type"] == "Kredi Kartı")

        # Kredi kartına doğrudan gelir eklenemez (Limit nakit para değildir)
        if is_credit_card and trans_type == "Gelir":
            conn.close()
            notify("Kredi kartına gelir eklenemez! Kart borcu ödemek için kart üzerindeki 'Borç Öde' butonunu kullanın.", WARNING)
            return

        # Kredi kartı kullanılabilir limit kontrolü
        if is_credit_card and trans_type == "Gider":
            avail_limit = max(0.0, (acc["total_limit"] or 0.0) - (acc["current_debt"] or 0.0))
            if (acc["total_limit"] or 0.0) > 0 and total_amt > avail_limit:
                conn.close()
                notify(f"Kart kullanılabilir limiti yetersiz! (Kullanılabilir Limit: {format_tl(avail_limit)})", DANGER)
                return

        today = selected_trans_date["date"]
        
        my_share = total_amt
        receivable = 0.0
        if is_shared:
            try:
                persons = max(2, int(input_split_persons.value))
            except Exception:
                persons = 2
            my_share = round(total_amt / persons, 2)
            receivable = round(total_amt - my_share, 2)
            other_name = input_other_person_name.value.strip() or "Arkadaşlar"
            
            cur.execute("""
            INSERT INTO receivables (title, person_name, amount, is_collected, date)
            VALUES (?, ?, ?, ?, ?)
            """, (f"{title} (Pay)", other_name, receivable, 0, today.strftime("%Y-%m-%d")))

        toast_msg = ""
        if installments > 1 and trans_type == "Gider":
            monthly_amt = round(total_amt / installments, 2)
            cur.execute("""
            INSERT INTO transactions (account_id, title, amount, category, date, type, total_installments, installment_index, is_shared, my_share, receivable_amount)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (acc_id, f"{title} (1/{installments})", monthly_amt, cat, today.strftime("%Y-%m-%d"), trans_type, installments, 1, is_shared, my_share, receivable))
            parent_id = cur.lastrowid
            
            curr_y, curr_m = today.year, today.month
            for i in range(2, installments + 1):
                curr_m += 1
                if curr_m > 12:
                    curr_m = 1
                    curr_y += 1
                future_date = datetime.date(curr_y, curr_m, min(today.day, 28)).strftime("%Y-%m-%d")
                cur.execute("""
                INSERT INTO transactions (account_id, title, amount, category, date, type, total_installments, installment_index, parent_id, is_shared, my_share, receivable_amount)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (acc_id, f"{title} ({i}/{installments})", monthly_amt, cat, future_date, trans_type, installments, i, parent_id, 0, 0.0, 0.0))
            
            if is_credit_card:
                # Kredi kartında taksitli alışveriş toplam tutar kadar kullanılabilir limiti bloke eder,
                # ancak BU AY ÖDENECEK DÖNEM BORCUNA sadece ilk taksit (monthly_amt) yansır!
                cur.execute(
                    "UPDATE accounts SET current_debt = current_debt + ?, period_debt = period_debt + ? WHERE id = ?",
                    (total_amt, monthly_amt, acc_id)
                )
                toast_msg = f"{installments} Taksit planlandı! Bu ay ödenecek: +{format_tl(monthly_amt)} (Toplam Bloke: {format_tl(total_amt)}) 💳"
            else:
                cur.execute("UPDATE accounts SET balance = balance - ? WHERE id = ?", (monthly_amt, acc_id))
                toast_msg = f"{installments} Taksit planlandı! İlk taksit ({format_tl(monthly_amt)}) yansıtıldı. 💳"
        else:
            cur.execute("""
            INSERT INTO transactions (account_id, title, amount, category, date, type, total_installments, installment_index, is_shared, my_share, receivable_amount)
            VALUES (?, ?, ?, ?, ?, ?, 1, 1, ?, ?, ?)
            """, (acc_id, title, total_amt, cat, today.strftime("%Y-%m-%d"), trans_type, is_shared, my_share, receivable))
            
            if is_credit_card:
                cur.execute(
                    "UPDATE accounts SET current_debt = current_debt + ?, period_debt = period_debt + ? WHERE id = ?",
                    (total_amt, total_amt, acc_id)
                )
                toast_msg = f"Tek çekim harcama kaydedildi! Bu ay ödenecek borç +{format_tl(total_amt)} arttı. 💳"
            else:
                if trans_type == "Gider":
                    cur.execute("UPDATE accounts SET balance = balance - ? WHERE id = ?", (total_amt, acc_id))
                else:
                    cur.execute("UPDATE accounts SET balance = balance + ? WHERE id = ?", (total_amt, acc_id))
                toast_msg = f"İşlem kaydedildi! ({format_tl(total_amt)}) ✅"

        conn.commit()
        conn.close()
        
        input_title.value = ""
        input_amount.value = ""
        is_shared_check.value = False
        input_split_persons.visible = False
        input_other_person_name.visible = False
        input_installments.value = "1"
        ocr_status_text.value = ""
        # ÖNCE DİYALOĞU KAPAT, SONRA BİLDİRİM GÖSTER (Tek tıkla kapanması için)
        close_popup(add_transaction_dialog)
        render_current_view()
        if toast_msg:
            notify(toast_msg, ACCENT)
        page.update()

    add_transaction_dialog = ft.AlertDialog(
        title=ft.Text("Yeni İşlem Ekle", weight=ft.FontWeight.BOLD),
        content=ft.Container(
            content=ft.Column([
                ocr_picker_btn,
                ocr_progress,
                ocr_status_text,
                ft.Divider(color=T["line"]),
                input_type,
                trans_date_row,
                input_title,
                input_amount,
                input_category,
                input_account,
                input_installments,
                shared_toggle_row,
                input_split_persons,
                input_other_person_name,
            ], scroll=ft.ScrollMode.AUTO, spacing=10),
            width=360,
            height=480,
        ),
        actions=[
            TextButton("İptal", on_click=lambda e: close_popup(add_transaction_dialog)),
            Button("Kaydet", bgcolor=PRIMARY, color="white", on_click=save_transaction_submit),
        ]
    )

    # 2. YENİ HESAP VEYA KREDİ KARTI EKLE DİYALOGU (TOPLAM LİMİT, KULLANILABİLİR LİMİT, HESAP KESİM GÜNÜ & SON ÖDEME GÜNÜ DESTEKLİ)
    new_acc_name = ft.TextField(label="Hesap / Kart Adı (örn: Ziraat, Bonus Kart)", border_radius=10)
    new_acc_type = ft.Dropdown(
        label="Hesap Türü",
        options=[
            Option("Banka", "Banka Hesabı (Vadesiz)"),
            Option("Nakit", "Nakit Cüzdan"),
            Option("Kredi Kartı", "Kredi Kartı (Limit, Kesim & Son Ödeme Günü)"),
        ],
        value="Banka",
        border_radius=10
    )
    new_acc_balance = ft.TextField(label="Mevcut Bakiye (₺)", value="0", keyboard_type=ft.KeyboardType.NUMBER, border_radius=10, visible=True)
    new_acc_limit = ft.TextField(label="Toplam Kart Limiti (₺)", value="50000", keyboard_type=ft.KeyboardType.NUMBER, border_radius=10, visible=False)
    new_acc_avail_limit = ft.TextField(label="Kullanılabilir (Kalan) Limit (₺)", value="50000", keyboard_type=ft.KeyboardType.NUMBER, border_radius=10, visible=False)
    new_acc_cutoff_day = ft.TextField(label="Hesap Kesim Günü (1-31)", value="15", keyboard_type=ft.KeyboardType.NUMBER, border_radius=10, expand=True, visible=False)
    new_acc_due_day = ft.TextField(label="Son Ödeme Günü (1-31)", value="25", keyboard_type=ft.KeyboardType.NUMBER, border_radius=10, expand=True, visible=False)
    new_acc_dates_row = ft.Row([new_acc_cutoff_day, new_acc_due_day], spacing=8, visible=False)
    new_acc_debt_installments = ft.Dropdown(
        label="Kullanılan Limit (Fark) Kaç Taksit?",
        options=[
            Option("0", "Manuel (Bu Ay Ödenecek Tutarı Kendim Gireceğim)"),
            Option("1", "Tek Çekim (Tamamı Bu Ay Ödenecek)"),
            Option("2", "2 Taksit (Aylık Eşit Böl)"),
            Option("3", "3 Taksit (Aylık Eşit Böl)"),
            Option("4", "4 Taksit (Aylık Eşit Böl)"),
            Option("6", "6 Taksit (Aylık Eşit Böl)"),
            Option("9", "9 Taksit (Aylık Eşit Böl)"),
            Option("12", "12 Taksit (Aylık Eşit Böl)"),
        ],
        value="3",
        border_radius=10,
        visible=False
    )
    new_acc_period_debt = ft.TextField(
        label="Bu Ay Ödenecek Dönem Borcu / Ekstre (₺)",
        value="0",
        keyboard_type=ft.KeyboardType.NUMBER,
        border_radius=10,
        visible=False
    )
    cc_debt_preview = ft.Text(
        "",
        size=11.5,
        color=WARNING,
        weight=ft.FontWeight.BOLD,
        visible=False
    )
    cc_info_note = ft.Text(
        "ℹ️ Kredi kartı limiti kesinlikle nakit bakiyeye dahil edilmez. Güncel borcunuz ve kalan limitiniz ayrı takip edilir.",
        size=11,
        color=ACCENT,
        visible=False
    )

    def recalculate_new_cc_period_debt(from_plan_change=True):
        try:
            t_lim = float((new_acc_limit.value or "0").replace(",", "."))
            a_lim = float((new_acc_avail_limit.value or "0").replace(",", "."))
            total_blocked = max(0.0, t_lim - a_lim)
            plan_inst = int(new_acc_debt_installments.value or "0")
            if from_plan_change and plan_inst > 0:
                monthly_pay = round(total_blocked / plan_inst, 2)
                new_acc_period_debt.value = str(monthly_pay)
            p_debt = min(total_blocked, max(0.0, float((new_acc_period_debt.value or "0").replace(",", "."))))
            future_block = max(0.0, total_blocked - p_debt)
            cc_debt_preview.value = (
                f"📌 Güncel Toplam Borç: {format_tl(total_blocked)} | Kalan Limit: {format_tl(a_lim)}\n"
                f"💳 Bu Ay Ödenecek: {format_tl(p_debt)} | ⏳ İleri Taksitler: {format_tl(future_block)}"
            )
        except Exception:
            cc_debt_preview.value = "📌 Güncel Toplam Borç: 0,00 ₺"
        page.update()

    new_acc_limit.on_change = lambda e: recalculate_new_cc_period_debt(True)
    new_acc_avail_limit.on_change = lambda e: recalculate_new_cc_period_debt(True)
    new_acc_debt_installments.on_change = lambda e: recalculate_new_cc_period_debt(True)
    new_acc_period_debt.on_change = lambda e: (setattr(new_acc_debt_installments, "value", "0"), recalculate_new_cc_period_debt(False))

    def on_acc_type_change(e=None):
        is_cc = (new_acc_type.value == "Kredi Kartı")
        new_acc_balance.visible = not is_cc
        new_acc_limit.visible = is_cc
        new_acc_avail_limit.visible = is_cc
        new_acc_cutoff_day.visible = is_cc
        new_acc_due_day.visible = is_cc
        new_acc_dates_row.visible = is_cc
        new_acc_debt_installments.visible = is_cc
        new_acc_period_debt.visible = is_cc
        cc_debt_preview.visible = is_cc
        cc_info_note.visible = is_cc
        recalculate_new_cc_period_debt(True)

    new_acc_type.on_change = on_acc_type_change

    def open_add_account_modal(default_type="Banka"):
        new_acc_type.value = default_type
        on_acc_type_change()
        show_popup(add_account_dialog)

    def save_new_account(e):
        name = new_acc_name.value.strip()
        if not name:
            notify("Lütfen hesap veya kart adı yazın!", DANGER)
            return
        
        acc_t = new_acc_type.value
        conn = get_db()
        cur = conn.cursor()

        if acc_t == "Kredi Kartı":
            try:
                lim = float(new_acc_limit.value.replace(",", "."))
                if lim <= 0:
                    conn.close()
                    notify("Kredi kartı toplam limiti 0'dan büyük olmalıdır!", DANGER)
                    return
            except Exception:
                conn.close()
                notify("Geçerli bir toplam kart limiti giriniz!", DANGER)
                return
            try:
                avail_lim = float(new_acc_avail_limit.value.replace(",", "."))
                if avail_lim < 0:
                    avail_lim = 0.0
                if avail_lim > lim:
                    conn.close()
                    notify("Kullanılabilir limit, toplam limitten büyük olamaz!", DANGER)
                    return
            except Exception:
                avail_lim = lim

            try:
                c_day = max(1, min(31, int(new_acc_cutoff_day.value or "15")))
                d_day = max(1, min(31, int(new_acc_due_day.value or "25")))
            except Exception:
                c_day, d_day = 15, 25

            total_blocked_debt = max(0.0, lim - avail_lim)
            try:
                p_debt = float((new_acc_period_debt.value or "0").replace(",", "."))
                p_debt = min(total_blocked_debt, max(0.0, p_debt))
            except Exception:
                p_debt = 0.0

            cur.execute(
                "INSERT INTO accounts (name, type, balance, total_limit, current_debt, period_debt, cutoff_day, due_day, color, icon) VALUES (?, ?, 0.0, ?, ?, ?, ?, ?, '#6366F1', 'credit_card')",
                (name, acc_t, lim, total_blocked_debt, p_debt, c_day, d_day)
            )
            toast_msg = f"'{name}' eklendi! (Kesim: Ayın {c_day}'i • Son Ödeme: Ayın {d_day}'i • Güncel Borç: {format_tl(total_blocked_debt)}) 💳"
        else:
            try:
                bal = float(new_acc_balance.value.replace(",", "."))
            except Exception:
                bal = 0.0
            color = "#10B981" if acc_t == "Nakit" else "#0284C7"
            icon = "payments" if acc_t == "Nakit" else "account_balance"
            cur.execute(
                "INSERT INTO accounts (name, type, balance, total_limit, current_debt, period_debt, cutoff_day, due_day, color, icon) VALUES (?, ?, ?, 0.0, 0.0, 0.0, 1, 10, ?, ?)",
                (name, acc_t, bal, color, icon)
            )
            toast_msg = f"'{name}' hesabı eklendi! 🏦"

        conn.commit()
        conn.close()
        
        new_acc_name.value = ""
        new_acc_balance.value = "0"
        new_acc_limit.value = "50000"
        new_acc_avail_limit.value = "50000"
        new_acc_cutoff_day.value = "15"
        new_acc_due_day.value = "25"
        new_acc_debt_installments.value = "3"
        new_acc_period_debt.value = "0"
        close_popup(add_account_dialog)
        render_current_view()
        notify(toast_msg, ACCENT)
        page.update()

    add_account_dialog = ft.AlertDialog(
        title=ft.Text("Yeni Hesap / Kredi Kartı Tanımla", weight=ft.FontWeight.BOLD),
        content=ft.Container(
            content=ft.Column([
                new_acc_type,
                new_acc_name,
                new_acc_balance,
                new_acc_limit,
                new_acc_avail_limit,
                new_acc_dates_row,
                new_acc_debt_installments,
                new_acc_period_debt,
                cc_debt_preview,
                cc_info_note
            ], tight=True, spacing=10, scroll=ft.ScrollMode.AUTO),
            width=360,
        ),
        actions=[
            TextButton("Vazgeç", on_click=lambda e: close_popup(add_account_dialog)),
            Button("Kaydet", bgcolor=PRIMARY, color="white", on_click=save_new_account)
        ]
    )

    # 2A. KREDİ KARTI LİMİT, BORÇ, HESAP KESİM GÜNÜ & SON ÖDEME GÜNÜ DÜZENLEME DİYALOGU
    active_cc_edit = {"id": None, "name": ""}
    edit_cc_total_limit = ft.TextField(label="Toplam Kart Limiti (₺)", keyboard_type=ft.KeyboardType.NUMBER, border_radius=10)
    edit_cc_avail_limit = ft.TextField(label="Kullanılabilir (Kalan) Limit (₺)", keyboard_type=ft.KeyboardType.NUMBER, border_radius=10)
    edit_cc_cutoff_day = ft.TextField(label="Hesap Kesim Günü (1-31)", value="15", keyboard_type=ft.KeyboardType.NUMBER, border_radius=10, expand=True)
    edit_cc_due_day = ft.TextField(label="Son Ödeme Günü (1-31)", value="25", keyboard_type=ft.KeyboardType.NUMBER, border_radius=10, expand=True)
    edit_cc_installment_plan = ft.Dropdown(
        label="Kullanılan Limit (Fark) Kaç Taksit?",
        options=[
            Option("0", "Manuel (Bu Ay Ödenecek Tutarı Kendim Gireceğim)"),
            Option("1", "Tek Çekim (Tamamı Bu Ay Ödenecek)"),
            Option("2", "2 Taksit (Aylık Eşit Böl)"),
            Option("3", "3 Taksit (Aylık Eşit Böl)"),
            Option("4", "4 Taksit (Aylık Eşit Böl)"),
            Option("6", "6 Taksit (Aylık Eşit Böl)"),
            Option("9", "9 Taksit (Aylık Eşit Böl)"),
            Option("12", "12 Taksit (Aylık Eşit Böl)"),
        ],
        value="0",
        border_radius=10,
    )
    edit_cc_period_debt = ft.TextField(label="Bu Ay Ödenecek Dönem Borcu / Ekstre (₺)", keyboard_type=ft.KeyboardType.NUMBER, border_radius=10)
    edit_cc_debt_info = ft.Text("", size=11.5, color=WARNING, weight=ft.FontWeight.BOLD)

    def update_edit_cc_debt_info(from_plan=False):
        try:
            t_l = float((edit_cc_total_limit.value or "0").replace(",", "."))
            a_l = float((edit_cc_avail_limit.value or "0").replace(",", "."))
            total_blocked = max(0.0, t_l - a_l)
            plan_inst = int(edit_cc_installment_plan.value or "0")
            if from_plan and plan_inst > 0:
                edit_cc_period_debt.value = str(round(total_blocked / plan_inst, 2))
            p_debt = min(total_blocked, max(0.0, float((edit_cc_period_debt.value or "0").replace(",", "."))))
            future_block = max(0.0, total_blocked - p_debt)
            edit_cc_debt_info.value = (
                f"📌 Güncel Toplam Borç: {format_tl(total_blocked)} | Kalan Limit: {format_tl(a_l)}\n"
                f"💳 Bu Ay Ödenecek: {format_tl(p_debt)} | ⏳ İleri Taksitler: {format_tl(future_block)}"
            )
        except Exception:
            edit_cc_debt_info.value = "📌 Güncel Toplam Borç: 0,00 ₺"
        page.update()

    edit_cc_total_limit.on_change = lambda e: update_edit_cc_debt_info(True)
    edit_cc_avail_limit.on_change = lambda e: update_edit_cc_debt_info(True)
    edit_cc_installment_plan.on_change = lambda e: update_edit_cc_debt_info(True)
    edit_cc_period_debt.on_change = lambda e: (setattr(edit_cc_installment_plan, "value", "0"), update_edit_cc_debt_info(False))

    def open_edit_cc_limits_dialog(card_id, card_name, total_limit, avail_limit, period_debt, cutoff_day=15, due_day=25):
        active_cc_edit["id"] = card_id
        active_cc_edit["name"] = card_name
        edit_cc_total_limit.value = str(round(total_limit, 2))
        edit_cc_avail_limit.value = str(round(avail_limit, 2))
        edit_cc_cutoff_day.value = str(int(cutoff_day or 15))
        edit_cc_due_day.value = str(int(due_day or 25))
        edit_cc_installment_plan.value = "0"
        edit_cc_period_debt.value = str(round(period_debt, 2))
        update_edit_cc_debt_info(False)
        show_popup(edit_cc_limit_dialog)

    def submit_edit_cc_limits(e):
        try:
            t_lim = float(edit_cc_total_limit.value.replace(",", "."))
            a_lim = float(edit_cc_avail_limit.value.replace(",", "."))
            if t_lim <= 0:
                notify("Toplam limit 0'dan büyük olmalıdır!", DANGER)
                return
            if a_lim < 0 or a_lim > t_lim:
                notify("Kullanılabilir limit 0 ile Toplam Limit arasında olmalıdır!", DANGER)
                return
        except Exception:
            notify("Lütfen geçerli sayısal limit değerleri giriniz!", DANGER)
            return

        try:
            c_day = max(1, min(31, int(edit_cc_cutoff_day.value or "15")))
            d_day = max(1, min(31, int(edit_cc_due_day.value or "25")))
        except Exception:
            c_day, d_day = 15, 25

        new_blocked_debt = max(0.0, t_lim - a_lim)
        try:
            p_debt = float((edit_cc_period_debt.value or "0").replace(",", "."))
            p_debt = min(new_blocked_debt, max(0.0, p_debt))
        except Exception:
            p_debt = 0.0

        conn = get_db()
        cur = conn.cursor()
        cur.execute(
            "UPDATE accounts SET total_limit = ?, current_debt = ?, period_debt = ?, cutoff_day = ?, due_day = ? WHERE id = ?",
            (t_lim, new_blocked_debt, p_debt, c_day, d_day, active_cc_edit["id"])
        )
        conn.commit()
        conn.close()
        close_popup(edit_cc_limit_dialog)
        notify(f"'{active_cc_edit['name']}' güncellendi! (Kesim: Ayın {c_day}'i • Son Ödeme: Ayın {d_day}'i • Güncel Borç: {format_tl(new_blocked_debt)}) 💳", ACCENT)
        render_current_view()
        page.update()

    edit_cc_limit_dialog = ft.AlertDialog(
        title=ft.Text("💳 Kart Limit, Borç & Kesim Günü Düzenle", weight=ft.FontWeight.BOLD),
        content=ft.Container(
            content=ft.Column([
                edit_cc_total_limit,
                edit_cc_avail_limit,
                ft.Row([edit_cc_cutoff_day, edit_cc_due_day], spacing=8),
                edit_cc_installment_plan,
                edit_cc_period_debt,
                edit_cc_debt_info,
            ], tight=True, spacing=10, scroll=ft.ScrollMode.AUTO),
            width=360,
        ),
        actions=[
            TextButton("İptal", on_click=lambda e: close_popup(edit_cc_limit_dialog)),
            Button("Güncelle", bgcolor=PRIMARY, color="white", on_click=submit_edit_cc_limits),
        ]
    )

    # 2B. KREDİ KARTI BORCU ÖDEME DİYALOGU
    active_cc_pay = {"id": None, "name": ""}
    cc_pay_info_text = ft.Text("", size=11.5, color=ACCENT)
    cc_pay_amount = ft.TextField(label="Bu Ay Ödenecek Tutar (₺)", keyboard_type=ft.KeyboardType.NUMBER, border_radius=10)
    cc_pay_source = ft.Dropdown(label="Ödemenin Çekileceği Nakit/Banka Hesabı", border_radius=10)

    def open_pay_cc_dialog(card_id, card_name, current_debt, period_debt):
        active_cc_pay["id"] = card_id
        active_cc_pay["name"] = card_name
        default_pay = period_debt if period_debt > 0 else current_debt
        cc_pay_amount.value = str(round(default_pay, 2))
        future_block = max(0.0, current_debt - period_debt)
        cc_pay_info_text.value = (
            f"💳 Bu Ayki Dönem Borcu: {format_tl(period_debt)}\n"
            f"⏳ Gelecek Aylar Taksit Blokesi: {format_tl(future_block)}"
        )
        
        conn = get_db()
        cur = conn.cursor()
        cur.execute("SELECT id, name, balance FROM accounts WHERE type IN ('Nakit', 'Banka')")
        bank_accs = cur.fetchall()
        conn.close()

        opts = [Option("0", "Hesaptan Düşme (Harici Ödeme)")]
        for b in bank_accs:
            opts.append(Option(str(b["id"]), f"{b['name']} ({format_tl(b['balance'])})"))
        cc_pay_source.options = opts
        cc_pay_source.value = str(bank_accs[0]["id"]) if bank_accs else "0"
        show_popup(pay_cc_dialog)

    def submit_cc_payment(e):
        try:
            pay_val = float(cc_pay_amount.value.replace(",", "."))
            if pay_val <= 0:
                notify("Geçerli bir ödeme tutarı giriniz!", DANGER)
                return
        except Exception:
            notify("Lütfen sayısal bir tutar giriniz!", DANGER)
            return

        conn = get_db()
        cur = conn.cursor()
        cur.execute(
            "UPDATE accounts SET current_debt = MAX(0.0, current_debt - ?), period_debt = MAX(0.0, period_debt - ?) WHERE id = ?",
            (pay_val, pay_val, active_cc_pay["id"])
        )
        
        src_id = int(cc_pay_source.value or "0")
        if src_id > 0:
            cur.execute("UPDATE accounts SET balance = balance - ? WHERE id = ?", (pay_val, src_id))
            today_str = datetime.date.today().strftime("%Y-%m-%d")
            cur.execute("""
            INSERT INTO transactions (account_id, title, amount, category, date, type, total_installments, installment_index)
            VALUES (?, ?, ?, 'Faturalar & Abonelik', ?, 'Gider', 1, 1)
            """, (src_id, f"{active_cc_pay['name']} Dönem Borcu Ödemesi", pay_val, today_str))

        conn.commit()
        conn.close()
        close_popup(pay_cc_dialog)
        notify(f"'{active_cc_pay['name']}' kartına {format_tl(pay_val)} ödeme yapıldı, kullanılabilir limit açıldı! 🎉", ACCENT)
        render_current_view()
        page.update()

    pay_cc_dialog = ft.AlertDialog(
        title=ft.Text("💳 Kredi Kartı Dönem Borcu Öde", weight=ft.FontWeight.BOLD),
        content=ft.Column([
            cc_pay_info_text,
            cc_pay_amount,
            cc_pay_source,
        ], tight=True, spacing=12),
        actions=[
            TextButton("İptal", on_click=lambda e: close_popup(pay_cc_dialog)),
            Button("Ödemeyi Yap", bgcolor=ACCENT, color="white", on_click=submit_cc_payment),
        ]
    )

    # 3. YENİ BİRİKİM HEDEFI EKLE DİYALOGU
    new_goal_title = ft.TextField(label="Hedef Başlığı (örn: Tatil, iPhone 16)", border_radius=10)
    new_goal_target = ft.TextField(label="Hedef Tutar (₺)", keyboard_type=ft.KeyboardType.NUMBER, border_radius=10)
    new_goal_init = ft.TextField(label="Şu Anda Biriken (₺)", value="0", keyboard_type=ft.KeyboardType.NUMBER, border_radius=10)

    def save_new_goal(e):
        title = new_goal_title.value.strip()
        if not title:
            notify("Hedef adı boş olamaz!", DANGER)
            return
        try:
            target = float(new_goal_target.value.replace(",", "."))
            curr = float(new_goal_init.value.replace(",", "."))
        except Exception:
            notify("Geçerli sayılar giriniz!", DANGER)
            return

        conn = get_db()
        cur = conn.cursor()
        cur.execute("INSERT INTO savings_goals (title, target_amount, current_amount) VALUES (?, ?, ?)", (title, target, curr))
        conn.commit()
        conn.close()
        
        new_goal_title.value = ""
        new_goal_target.value = ""
        new_goal_init.value = "0"
        close_popup(add_goal_dialog)
        notify(f"'{title}' hedefi oluşturuldu! 🚀", ACCENT)
        render_current_view()
        page.update()

    add_goal_dialog = ft.AlertDialog(
        title=ft.Text("Yeni Birikim Hedefi"),
        content=ft.Column([
            new_goal_title,
            new_goal_target,
            new_goal_init
        ], tight=True, spacing=12),
        actions=[
            TextButton("İptal", on_click=lambda e: close_popup(add_goal_dialog)),
            Button("Oluştur", bgcolor=PRIMARY, color="white", on_click=save_new_goal)
        ]
    )

    # 4. HEDEFE PARA EKLE DIALOGU
    active_goal_id = {"id": None}
    deposit_amount_field = ft.TextField(label="Eklenecek Tutar (₺)", keyboard_type=ft.KeyboardType.NUMBER, border_radius=10)

    def deposit_to_goal_submit(e):
        try:
            dep_val = float(deposit_amount_field.value.replace(",", "."))
        except Exception:
            notify("Geçerli tutar giriniz!", DANGER)
            return

        conn = get_db()
        cur = conn.cursor()
        cur.execute("SELECT id, title, target_amount, current_amount FROM savings_goals WHERE id = ?", (active_goal_id["id"],))
        g = cur.fetchone()
        if g:
            new_val = g["current_amount"] + dep_val
            cur.execute("UPDATE savings_goals SET current_amount = ? WHERE id = ?", (new_val, g["id"]))
            conn.commit()
            
            close_popup(deposit_goal_dialog)
            if new_val >= g["target_amount"] and g["current_amount"] < g["target_amount"]:
                show_celebration(g["title"])
            else:
                notify(f"{format_tl(dep_val)} birikime eklendi! 🎉", ACCENT)
        conn.close()
        
        deposit_amount_field.value = ""
        render_current_view()
        page.update()

    deposit_goal_dialog = ft.AlertDialog(
        title=ft.Text("Hedefe Para Ekle"),
        content=deposit_amount_field,
        actions=[
            TextButton("İptal", on_click=lambda e: close_popup(deposit_goal_dialog)),
            Button("Aktar", bgcolor=ACCENT, color="white", on_click=deposit_to_goal_submit)
        ]
    )

    def show_celebration(goal_name):
        cel_dialog = ft.AlertDialog(
            title=ft.Text("TEBRİKLER! 🥳🎉", weight=ft.FontWeight.BOLD, color=ACCENT, text_align=ft.TextAlign.CENTER),
            content=ft.Column([
                ft.Icon(Icons.EMOJI_EVENTS, size=70, color="#F59E0B"),
                ft.Text(f"'{goal_name}' hedefine başarıyla ulaştın!", size=16, weight=ft.FontWeight.BOLD, text_align=ft.TextAlign.CENTER),
                ft.Text("Finans koçun seninle gurur duyuyor! Disiplinli birikim alışkanlığın ödülünü verdi.", size=13, color=TEXT_MUTED, text_align=ft.TextAlign.CENTER)
            ], tight=True, horizontal_alignment=ft.CrossAxisAlignment.CENTER),
            actions=[
                Button("Harika!", bgcolor=PRIMARY, color="white", on_click=lambda e: close_popup(cel_dialog))
            ],
            actions_alignment=ft.MainAxisAlignment.CENTER
        )
        show_popup(cel_dialog)

    # 5. YENİ ABONELİK EKLE DIALOGU (OTOMATİK ÖDEME HESAP SEÇİMLİ)
    new_sub_name = ft.TextField(label="Hizmet / Abonelik Adı (örn: YouTube, Kira)", border_radius=10)
    new_sub_amount = ft.TextField(label="Aylık Tutar (₺)", keyboard_type=ft.KeyboardType.NUMBER, border_radius=10)
    new_sub_day = ft.TextField(label="Ödeme Günü (Ayın 1-31'i)", keyboard_type=ft.KeyboardType.NUMBER, border_radius=10)
    new_sub_account = ft.Dropdown(label="Otomatik Ödeme Hesabı / Kartı", border_radius=10)

    def refresh_sub_account_dropdown():
        conn = get_db()
        cur = conn.cursor()
        cur.execute("SELECT id, name, type FROM accounts ORDER BY id ASC")
        accs = cur.fetchall()
        conn.close()
        opts = [Option(str(a["id"]), f"{'💳' if a['type'] == 'Kredi Kartı' else '🏦'} {a['name']} ({a['type']})") for a in accs]
        new_sub_account.options = opts
        if accs:
            new_sub_account.value = str(accs[0]["id"])

    def open_add_sub_dialog(e=None):
        refresh_sub_account_dropdown()
        show_popup(add_sub_dialog)

    def save_new_subscription(e):
        name = new_sub_name.value.strip()
        if not name:
            notify("Abonelik adını giriniz!", DANGER)
            return
        try:
            amt = float(new_sub_amount.value.replace(",", "."))
            day = int(new_sub_day.value)
            if day < 1 or day > 31:
                notify("Gün 1 ile 31 arasında olmalıdır!", DANGER)
                return
        except Exception:
            notify("Lütfen sayısal alanları kontrol edin!", DANGER)
            return

        acc_id = int(new_sub_account.value) if new_sub_account.value else None
        conn = get_db()
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO subscriptions (name, amount, billing_day, category, account_id, last_paid_month) VALUES (?, ?, ?, ?, ?, '')",
            (name, amt, day, "Sabit Gider", acc_id)
        )
        conn.commit()
        conn.close()
        
        new_sub_name.value = ""
        new_sub_amount.value = ""
        new_sub_day.value = ""
        close_popup(add_sub_dialog)
        paid_now = process_due_subscriptions(silent=True)
        render_current_view()
        if paid_now:
            notify(f"'{name}' eklendi ve ödeme günü geldiği için bakiyeden 'Otomatik Ödeme' olarak düşüldü! ⚡", ACCENT)
        else:
            notify(f"'{name}' aboneliği eklendi! Ayın {day}. günü otomatik ödenecek. 📅", ACCENT)
        page.update()

    add_sub_dialog = ft.AlertDialog(
        title=ft.Text("Yeni Otomatik Abonelik / Sabit Gider", weight=ft.FontWeight.BOLD),
        content=ft.Column([
            ft.Text("Ödeme günü geldiğinde seçtiğiniz hesaptan otomatik düşülür ve geçmişe 'Otomatik Ödeme' olarak işlenir.", size=11.5, color=TEXT_MUTED),
            new_sub_name,
            new_sub_amount,
            new_sub_day,
            new_sub_account
        ], tight=True, spacing=10),
        actions=[
            TextButton("İptal", on_click=lambda e: close_popup(add_sub_dialog)),
            Button("Kaydet", bgcolor=PRIMARY, color="white", on_click=save_new_subscription)
        ]
    )

    # 5B. HESAP DÖKÜMÜ / EKSTRE ANALİZİ VE TOPLU İŞLEME MODÜLÜ (MODÜL 3 - GERÇEK PDF / CSV / TXT DESTEKLİ, SIFIR RASTGELE VERİ)
    stmt_account_dropdown = ft.Dropdown(label="İşleneceği Hesap / Kredi Kartı", border_radius=10)
    stmt_progress = ft.ProgressBar(visible=False, color=ACCENT)
    stmt_text_input = ft.TextField(
        label="Ekstre / Hesap Dökümü İçeriği (PDF Dosyası Yükleyin veya Metin Yapıştırın)",
        hint_text="Yukarıdaki '📄 PDF / Ekstre Dosyası Yükle' butonundan banka/kart ekstrenizi (.pdf, .csv, .txt) seçin veya döküm metnini buraya yapıştırın.",
        multiline=True,
        min_lines=5,
        max_lines=7,
        text_size=11.5,
        border_radius=10
    )
    stmt_summary_text = ft.Text("📄 Lütfen bir PDF / CSV / TXT ekstre dosyası seçin veya hesap dökümü metninizi yapıştırın.", size=12, color=TEXT_MUTED)
    stmt_preview_column = ft.Column(spacing=6, scroll=ft.ScrollMode.AUTO, height=160)
    parsed_statement_cache = {"items": [], "last_path": None}
    # Bankaların e-ekstreleri çoğunlukla şifreli gelir (ör. TCKN'nin ilk/son hanesi, doğum tarihi)
    stmt_password_input = ft.TextField(
        label="PDF Şifresi (ekstre şifreliyse)",
        password=True,
        can_reveal_password=True,
        dense=True,
        text_size=12,
        border_radius=10,
        prefix_icon=Icons.LOCK_OUTLINE,
    )
    _stmt_acc_types = {}
    stmt_sync_balance = ft.Checkbox(value=True, visible=False, label="Hesap bakiyesini ekstredeki son bakiyeye eşitle")

    def _stmt_selected_is_cc() -> bool:
        return _stmt_acc_types.get(str(stmt_account_dropdown.value or "")) == "Kredi Kartı"

    def parse_statement_lines(raw_text: str, is_credit_card: bool = False):
        """
        Gerçek PDF / CSV / TXT banka veya kredi kartı hesap dökümü satırlarını analiz eder.
        Çok satırlı PDF tablolarını birleştirir, özet/başlık satırlarını filtreler,
        Tarih, Açıklama, Tutar, Gelir/Gider türü ve Kategoriyi otomatik ayırt eder.
        Kesinlikle rastgele veri üretmez.
        """
        import re
        results = []
        active_d = get_active_date()

        raw_lines = [ln.strip() for ln in raw_text.splitlines() if ln.strip() and not ln.strip().startswith("#")]
        if not raw_lines:
            return results

        # PDF tablolarda Tarih, Açıklama ve Tutar alt alta satırlara bölünmüşse (multi-line PDF) birleştir
        date_pat = r"(?:\b\d{2}[./\-]\d{2}[./\-]20\d{2}\b|\b20\d{2}[./\-]\d{2}[./\-]\d{2}\b)"
        amt_pat = r"([+\-])?\s*(\d{1,3}(?:\.\d{3})+(?:,\d{1,2})|\d+(?:[.,]\d{2}))\s*(?:TL|₺|tl|TRY)?"
        merged_lines = []
        i = 0
        while i < len(raw_lines):
            curr = raw_lines[i]
            has_date = bool(re.search(date_pat, curr))
            has_amt = bool(re.search(amt_pat, re.sub(date_pat, " ", curr)))
            if has_date and not has_amt and i + 1 < len(raw_lines):
                # Sonraki 1 veya 2 satırda yeni bir tarih yoksa ve tutar varsa birleştir
                nxt1 = raw_lines[i + 1]
                if not re.search(date_pat, nxt1):
                    combined = curr + " " + nxt1
                    if not re.search(amt_pat, re.sub(date_pat, " ", combined)) and i + 2 < len(raw_lines):
                        nxt2 = raw_lines[i + 2]
                        if not re.search(date_pat, nxt2) and re.search(amt_pat, nxt2):
                            combined = combined + " " + nxt2
                            i += 3
                            merged_lines.append(combined)
                            continue
                    if re.search(amt_pat, re.sub(date_pat, " ", combined)):
                        i += 2
                        merged_lines.append(combined)
                        continue
            merged_lines.append(curr)
            i += 1

        # Karşılaştırmalar Türkçe karakterler ASCII'ye katlanarak yapılır ("ÖDEME" / "ODEME" / "ödeme" hepsi eşleşir)
        skip_keywords = [
            "tarih;aciklama", "tarih,aciklama", "date,description", "islem tarihi",
            "hesap ozeti borcu", "donem borcu", "asgari odeme", "son odeme tarihi", "hesap kesim tarihi",
            "toplam limit", "kullanilabilir limit", "nakit avans limiti", "donem ici toplam",
            "gecen donem", "onceki donem", "devreden bakiye", "bakiye devri", "musteri no", "kart numarasi",
            "kart no", "sayfa ", "toplam borc", "odenecek tutar", "akdi faiz", "gecikme faizi", "faiz orani",
            "kazanilan bonus", "kazanilan puan", "toplam puan"
        ]

        for ln in merged_lines:
            low_ln = _fold_tr(ln)
            if any(sk in low_ln for sk in skip_keywords):
                continue

            # 1. Tarih yakala
            row_date = None
            d_m1 = re.search(r"(\d{2})[./\-](\d{2})[./\-](20\d{2})", ln)
            d_m2 = re.search(r"(20\d{2})[./\-](\d{2})[./\-](\d{2})", ln)
            if d_m1:
                try:
                    row_date = datetime.date(int(d_m1.group(3)), int(d_m1.group(2)), int(d_m1.group(1))).strftime("%Y-%m-%d")
                except Exception:
                    row_date = None
                ln_wo_date = ln.replace(d_m1.group(0), " ")
            elif d_m2:
                try:
                    row_date = datetime.date(int(d_m2.group(1)), int(d_m2.group(2)), int(d_m2.group(3))).strftime("%Y-%m-%d")
                except Exception:
                    row_date = None
                ln_wo_date = ln.replace(d_m2.group(0), " ")
            else:
                ln_wo_date = ln

            # PDF'lerde tarih olmayan rastgele bilgi satırlarını işlem sanmamak için:
            # Eğer metin çok satırlı bir PDF ise ve satırda ne tarih ne de '|'/';' ayracı yoksa atla
            if row_date is None:
                if len(merged_lines) > 8 and not any(sep in ln for sep in ["|", ";", "\t"]):
                    continue
                row_date = active_d.strftime("%Y-%m-%d")

            # İkinci bir tarih varsa (örn: İşlem Tarihi + Valör Tarihi) onu da temizle
            ln_wo_date = re.sub(date_pat, " ", ln_wo_date)

            # 2. Tutar ve +/- işareti yakala (Ondalıklı para formatı: 1.250,00 veya 845,50 veya +/-1200)
            # (Eski desen boşluktan sonra gelen "-2.000,00" tutarını "-2" olarak okuyordu → ortak _MONEY_RE kullanılıyor)
            ln_wo_date = re.sub(r"\b\d{1,2}:\d{2}(?::\d{2})?\b", " ", ln_wo_date)  # saatleri temizle
            # CSV/TSV ayraçlarını boşluğa çevir ki "-412,35" işareti kaybolmasın
            if any(sep in ln_wo_date for sep in (";", "|", "\t")):
                ln_wo_date = re.sub(r"[;|\t]", "  ", ln_wo_date)
            elif ln_wo_date.count(",") >= 2 and re.search(r"\d\.\d{2}(?!\d)", ln_wo_date) and not re.search(r"\d,\d{2}(?!\d)", ln_wo_date):
                ln_wo_date = ln_wo_date.replace(",", "  ")  # "2026-11-02,MIGROS,-412.35" tipi İngilizce CSV
            amt_matches = list(_MONEY_RE.finditer(ln_wo_date))
            if not amt_matches:
                # Ondalıksız ama işaretli tutarlar (CSV: "+1200", "-350")
                amt_matches = list(re.finditer(r"(?<![\w.,%])(?P<sign>[+\-])\s?(?P<num>\d{1,7})(?P<trail>)(?![\d.,])", ln_wo_date))
            if not amt_matches:
                continue

            # Banka hesap dökümünde satır sonunda hem [İşlem Tutarı] hem [Kalan Bakiye] varsa ilkini (İşlem Tutarını) al
            ln_stripped_len = len(ln_wo_date.rstrip())
            if len(amt_matches) >= 2 and amt_matches[-1].end() >= ln_stripped_len - 6 and amt_matches[-2].end() >= ln_stripped_len - 40:
                chosen_m = amt_matches[-2]
            else:
                chosen_m = amt_matches[-1]

            sign_char = chosen_m.group("sign") or ("-" if chosen_m.group("trail") else "")
            num_str = chosen_m.group("num")
            try:
                amt_val = parse_turkish_amount(num_str)
            except Exception:
                continue
            if amt_val <= 0:
                continue

            # 3. Açıklama metnini temizle
            desc = ln_wo_date[:chosen_m.start()].strip()
            if len(desc) < 2:
                desc = (ln_wo_date[:chosen_m.start()] + " " + ln_wo_date[chosen_m.end():]).strip()
            desc = re.sub(r"[|;,\t]+", " ", desc)
            desc = re.sub(r"\b(TL|₺|TRY|GİDER|GIDER|GELİR|GELIR|HARCAMA|ÖDEME|BORÇ|ALACAK)\b", "", desc, flags=re.IGNORECASE)
            desc = re.sub(r"\s+", " ", desc).strip(" -•*:.,/")
            if len(desc) < 2 or re.match(r"^[\d\s.,+\-]+$", desc):
                continue

            # 4. Gelir / Gider ayrımı
            # Kredi kartı ekstresinde "-" tutar = kart borcuna yapılan ödeme / iade (borcu azaltır → Gelir olarak işlenir).
            # Banka hesap dökümünde "-" tutar = hesaptan çıkan para (Gider).
            lower_full = _fold_tr(ln)
            income_words = ["maas", "gelen fast", "gelen eft", "gelen havale", "iade", "faiz geliri", "temettu",
                            "yatirilan", "hesaba yatan", "para iadesi", "cashback", "burs"]
            # Bu ifadeler yalnızca kart ekstresinde "borç ödemesi" demektir; banka dökümünde ise kartına para çıkışıdır
            cc_payment_words = ["odeme - tesekkur", "odemeniz icin tesekkur", "tesekkur ederiz", "borc odeme", "kart odemesi"]
            if any(w in lower_full for w in income_words) or (is_credit_card and any(w in lower_full for w in cc_payment_words)):
                is_income = True
            elif sign_char == "-":
                is_income = bool(is_credit_card)
            elif sign_char == "+":
                is_income = not is_credit_card
            else:
                is_income = False

            t_type = "Gelir" if is_income else "Gider"
            cat = guess_category_from_text(desc, is_income=is_income)
            results.append({
                "date": row_date,
                "title": desc[:65],
                "amount": amt_val,
                "type": t_type,
                "category": cat
            })
        return results

    def run_statement_analysis(e=None):
        raw = (stmt_text_input.value or "").strip()
        stmt_progress.visible = False
        if not raw:
            parsed_statement_cache["items"] = []
            stmt_preview_column.controls.clear()
            stmt_summary_text.value = "⚠️ Lütfen önce bir PDF / CSV / TXT ekstre dosyası yükleyin veya döküm metni yapıştırın."
            stmt_summary_text.color = WARNING
            page.update()
            return

        items = parse_statement_lines(raw, is_credit_card=_stmt_selected_is_cc())
        parsed_statement_cache["items"] = items
        stmt_preview_column.controls.clear()

        if not items:
            stmt_summary_text.value = "⚠️ Yüklenen veride geçerli bir işlem satırı (Tarih - Açıklama - Tutar) bulunamadı."
            stmt_summary_text.color = WARNING
            page.update()
            return

        inc_total = sum(x["amount"] for x in items if x["type"] == "Gelir")
        exp_total = sum(x["amount"] for x in items if x["type"] == "Gider")
        inc_cnt = sum(1 for x in items if x["type"] == "Gelir")
        exp_cnt = sum(1 for x in items if x["type"] == "Gider")

        stmt_summary_text.value = (
            f"✅ {len(items)} gerçek işlem ayrıştırıldı: "
            f"{inc_cnt} Gelir (+{format_tl(inc_total)}) • "
            f"{exp_cnt} Gider (-{format_tl(exp_total)})"
        )
        if parsed_statement_cache.get("table_note"):
            stmt_summary_text.value += "\n" + parsed_statement_cache["table_note"]
        cb_val = parsed_statement_cache.get("closing_balance")
        stmt_sync_balance.visible = bool(cb_val is not None and not _stmt_selected_is_cc())
        if stmt_sync_balance.visible:
            stmt_sync_balance.label = f"Bakiyeyi ekstreye eşitle: {format_tl(cb_val, force_show=True)}"
        stmt_summary_text.color = ACCENT

        for idx, it in enumerate(items, 1):
            is_inc = it["type"] == "Gelir"
            stmt_preview_column.controls.append(
                ft.Container(
                    content=ft.Row([
                        ft.Text(f"{idx}. {it['date']} • {it['title']} ({it['category']})", size=11.5, color=T["text"], expand=True),
                        ft.Text(
                            f"{'+' if is_inc else '-'}{format_tl(it['amount'])}",
                            size=12,
                            weight=ft.FontWeight.BOLD,
                            color=ACCENT if is_inc else DANGER
                        )
                    ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                    padding=pad.symmetric(horizontal=10, vertical=6),
                    border_radius=8,
                    bgcolor=T["bg"],
                    border=border.all(1, T["line"])
                )
            )
        page.update()

    def process_statement_file_path(f_path: str):
        """Seçilen gerçek PDF, CSV veya TXT hesap dökümü dosyasını okur ve analiz eder. Asla rastgele veri eklemez."""
        if not f_path or not os.path.exists(f_path):
            stmt_progress.visible = False
            page.update()
            return

        f_name = os.path.basename(f_path)
        ext = os.path.splitext(f_name)[1].lower()
        stmt_progress.visible = True
        stmt_summary_text.color = ACCENT
        stmt_summary_text.value = f"⏳ '{f_name}' dosyası okunuyor ve analiz ediliyor..."
        page.update()

        parsed_statement_cache["last_path"] = f_path

        def _worker():
            content = ""
            if ext == ".pdf":
                pw = (stmt_password_input.value or "").strip()
                is_cc = _stmt_selected_is_cc()
                parsed_statement_cache["closing_balance"] = None
                parsed_statement_cache["table_note"] = ""
                # 1) Metin katmanı (OCR'sız): iki okuma modu dene, daha çok işlem çıkaranı kullan
                content = extract_text_from_pdf_file(f_path, password=pw, layout=True, allow_ocr=False)
                meta_first = dict(_ocr_meta)
                if content and meta_first.get("engine") == "PDF metni":
                    plain = extract_text_from_pdf_file(f_path, password=pw, layout=False, allow_ocr=False)
                    if plain and len(parse_statement_lines(plain, is_cc)) > len(parse_statement_lines(content, is_cc)):
                        content = plain
                _ocr_meta.update(meta_first)
                # 2) Taranmış (görsel) PDF: sütun konumlu tablo okuma + bakiye zinciri doğrulaması
                if not (content and meta_first.get("engine") == "PDF metni") and not meta_first.get("locked"):
                    stmt_summary_text.value = f"🔎 '{f_name}' taranmış bir PDF; tablo sütunlarıyla okunuyor (biraz sürebilir)..."
                    page.update()
                    tbl = None
                    try:
                        words = ocr_statement_words(f_path, pw)
                        tbl = parse_statement_table_words(words) if words else None
                    except Exception:
                        tbl = None
                    if tbl and len(tbl["lines"]) >= 2:
                        content = "\n".join(tbl["lines"])
                        parsed_statement_cache["closing_balance"] = tbl.get("closing_balance")
                        parsed_statement_cache["table_note"] = (
                            f"🔎 Taranmış tablo okundu: {tbl['total']} işlem, {tbl['checked']} tanesi banka bakiyesiyle birebir doğrulandı."
                        )
                    else:
                        # 3) Son çare: satır satır OCR
                        content = extract_text_from_pdf_file(f_path, password=pw, layout=False, allow_ocr=True)
                if not content and _ocr_meta.get("locked"):
                    stmt_progress.visible = False
                    stmt_summary_text.color = WARNING
                    if _ocr_meta.get("crypto_missing"):
                        stmt_summary_text.value = "🔒 Şifreli PDF için 'cryptography' paketi gerekli: pip install cryptography"
                    elif pw:
                        stmt_summary_text.value = f"🔒 '{f_name}' için girilen şifre yanlış. Şifreyi kontrol edip dosyayı tekrar seçin."
                    else:
                        stmt_summary_text.value = f"🔒 '{f_name}' şifreli. Yukarıya PDF şifresini yazıp dosyayı tekrar seçin (bankalar genelde TCKN hanelerini kullanır)."
                    page.update()
                    notify("🔒 Ekstre PDF'i şifreli — şifreyi girip tekrar deneyin.", WARNING)
                    return
            else:
                try:
                    with open(f_path, "r", encoding="utf-8") as sf:
                        content = sf.read()
                except UnicodeDecodeError:
                    try:
                        with open(f_path, "r", encoding="cp1254", errors="ignore") as sf:
                            content = sf.read()
                    except Exception:
                        content = ""
                except Exception:
                    content = ""

            stmt_progress.visible = False
            content = (content or "").strip()
            if not content:
                stmt_summary_text.color = DANGER
                stmt_summary_text.value = f"❌ '{f_name}' dosyasından metin okunamadı. Şifresiz bir PDF, CSV veya TXT seçtiğinizden emin olun."
                page.update()
                notify(f"'{f_name}' dosyası okunamadı!", DANGER)
                return

            stmt_text_input.value = content
            run_statement_analysis()
            cnt = len(parsed_statement_cache["items"])
            if cnt > 0:
                notify(f"📄 '{f_name}' yüklendi: {cnt} adet gerçek işlem ayrıştırıldı!", ACCENT)
            else:
                notify(f"📄 '{f_name}' okundu ancak standart işlem satırı tespit edilemedi. Metni kontrol edebilirsiniz.", WARNING)

        _run_bg(_worker)

    def trigger_statement_file_picker(e=None):
        """Kullanıcının cihazından gerçek .pdf, .csv veya .txt hesap dökümü seçmesini sağlar. Asla rastgele veri eklemez."""
        is_mobile_or_web = (
            _is_mobile_platform()
            or bool(getattr(page, "web", False))
        )
        if is_mobile_or_web:
            if pick_file_native("statement"):
                return
            if open_external_url(f"{get_bridge_base_url()}/statement"):
                return
            notify("Dosya seçici bu cihazda açılamadı.", DANGER)
            return

        def _open_tk_stmt_dialog():
            try:
                import tkinter as tk
                from tkinter import filedialog
                root = tk.Tk()
                root.withdraw()
                root.attributes("-topmost", True)
                f_path = filedialog.askopenfilename(
                    parent=root,
                    title="Hesap Dökümü / Ekstre Dosyası (.pdf, .csv, .txt) Seçin",
                    filetypes=[
                        ("PDF ve Ekstre Dosyaları", "*.pdf *.csv *.txt *.log"),
                        ("PDF Dosyası", "*.pdf"),
                        ("CSV / Metin", "*.csv *.txt"),
                        ("Tüm Dosyalar", "*.*")
                    ]
                )
                root.destroy()
                if f_path and os.path.exists(f_path):
                    process_statement_file_path(f_path)
                else:
                    stmt_progress.visible = False
                    page.update()
            except Exception as ex:
                notify(f"Dosya seçici açılamadı: {ex}", DANGER)

        _run_bg(_open_tk_stmt_dialog)

    def clear_statement_analyzer(e=None):
        stmt_text_input.value = ""
        parsed_statement_cache["items"] = []
        parsed_statement_cache["closing_balance"] = None
        parsed_statement_cache["table_note"] = ""
        stmt_sync_balance.visible = False
        stmt_preview_column.controls.clear()
        stmt_summary_text.value = "📄 Lütfen bir PDF / CSV / TXT ekstre dosyası seçin veya hesap dökümü metninizi yapıştırın."
        stmt_summary_text.color = TEXT_MUTED
        page.update()

    def import_parsed_statement_submit(e=None):
        if not parsed_statement_cache["items"]:
            run_statement_analysis()
        items = parsed_statement_cache["items"]
        if not items:
            notify("İşlenecek ekstre verisi bulunamadı! Lütfen önce PDF/CSV yükleyin.", DANGER)
            return
        if not stmt_account_dropdown.value:
            notify("Lütfen işlemlerin aktarılacağı hesabı/kartı seçin!", WARNING)
            return

        acc_id = int(stmt_account_dropdown.value)
        conn = get_db()
        cur = conn.cursor()
        cur.execute("SELECT * FROM accounts WHERE id = ?", (acc_id,))
        acc = cur.fetchone()
        if not acc:
            conn.close()
            notify("Seçili hesap bulunamadı!", DANGER)
            return

        is_cc = (acc["type"] == "Kredi Kartı")
        imported_count = 0
        skipped_dupes = 0
        # Aynı ekstre ikinci kez yüklenirse bakiye iki kez düşmesin. Ancak ekstrede aynı gün aynı yerden yapılmış
        # GERÇEK tekrar işlemler olabilir (örn. otomattan iki kez 25 ₺): bu yüzden yalnızca içe aktarmadan ÖNCE
        # veritabanında var olan kayıtlar (adet sayılarak) atlanır.
        from collections import Counter
        cur.execute("SELECT date, title, ROUND(amount, 2), type FROM transactions WHERE account_id = ?", (acc_id,))
        existing = Counter(tuple(r) for r in cur.fetchall())
        for it in items:
            amt = it["amount"]
            t_type = it["type"]
            key = (it["date"], it["title"], round(amt, 2), t_type)
            if existing.get(key, 0) > 0:
                existing[key] -= 1
                skipped_dupes += 1
                continue
            if is_cc:
                if t_type == "Gider":
                    cur.execute(
                        "UPDATE accounts SET current_debt = current_debt + ?, period_debt = period_debt + ? WHERE id = ?",
                        (amt, amt, acc_id)
                    )
                else:
                    cur.execute(
                        "UPDATE accounts SET current_debt = MAX(0.0, current_debt - ?), period_debt = MAX(0.0, period_debt - ?) WHERE id = ?",
                        (amt, amt, acc_id)
                    )
            else:
                if t_type == "Gider":
                    cur.execute("UPDATE accounts SET balance = balance - ? WHERE id = ?", (amt, acc_id))
                else:
                    cur.execute("UPDATE accounts SET balance = balance + ? WHERE id = ?", (amt, acc_id))

            cur.execute("""
                INSERT INTO transactions (
                    account_id, title, amount, category, date, type,
                    total_installments, installment_index, is_shared, my_share, receivable_amount
                ) VALUES (?, ?, ?, ?, ?, ?, 1, 1, 0, ?, 0.0)
            """, (acc_id, it["title"], amt, it["category"], it["date"], t_type, amt))
            imported_count += 1

        cb_val = parsed_statement_cache.get("closing_balance")
        synced = False
        if not is_cc and cb_val is not None and stmt_sync_balance.visible and stmt_sync_balance.value:
            cur.execute("UPDATE accounts SET balance = ? WHERE id = ?", (cb_val, acc_id))
            synced = True
        conn.commit()
        conn.close()

        stmt_text_input.value = ""
        parsed_statement_cache["items"] = []
        parsed_statement_cache["closing_balance"] = None
        parsed_statement_cache["table_note"] = ""
        stmt_sync_balance.visible = False
        stmt_preview_column.controls.clear()
        close_popup(statement_analyzer_dialog)
        render_current_view()
        dupe_note = f" ({skipped_dupes} kayıt zaten vardı, atlandı)" if skipped_dupes else ""
        if synced:
            dupe_note += f" • Hesap bakiyesi {format_tl(cb_val, force_show=True)} olarak eşitlendi"
        notify(f"🎉 Toplam {imported_count} adet ekstre kalemi ayrıştırılarak veritabanına işlendi!{dupe_note}", ACCENT)
        page.update()

    def open_statement_analyzer_dialog(e=None):
        conn = get_db()
        cur = conn.cursor()
        cur.execute("SELECT id, name, type FROM accounts ORDER BY id ASC")
        accs = cur.fetchall()
        conn.close()
        stmt_account_dropdown.options = [
            Option(str(a["id"]), f"{'💳' if a['type'] == 'Kredi Kartı' else '🏦'} {a['name']} ({a['type']})")
            for a in accs
        ]
        _stmt_acc_types.clear()
        _stmt_acc_types.update({str(a["id"]): a["type"] for a in accs})
        if accs and str(stmt_account_dropdown.value or "") not in _stmt_acc_types:
            stmt_account_dropdown.value = str(accs[0]["id"])
        show_popup(statement_analyzer_dialog)

    def _on_stmt_account_change(e=None):
        # Kredi kartı ↔ banka hesabı değişince "-" tutarların anlamı değişir → yeniden analiz et
        if (stmt_text_input.value or "").strip():
            run_statement_analysis()

    try:
        stmt_account_dropdown.on_change = _on_stmt_account_change
        if hasattr(stmt_account_dropdown, "on_select"):
            stmt_account_dropdown.on_select = _on_stmt_account_change
    except Exception:
        pass

    statement_analyzer_dialog = ft.AlertDialog(
        title=ft.Row([
            ft.Icon(Icons.PICTURE_AS_PDF, color=ACCENT, size=22),
            ft.Text("PDF Ekstre & Hesap Dökümü Analizi", size=15.5, weight=ft.FontWeight.BOLD, color=T["text"])
        ], spacing=8),
        content=ft.Container(
            content=ft.Column([
                ft.Text(
                    "Banka veya kredi kartı ekstrenizi PDF (.pdf), CSV veya TXT dosyası olarak yükleyin; gelir ve gider kalemleri otomatik ayrıştırılır:",
                    size=11.5,
                    color=TEXT_MUTED
                ),
                stmt_account_dropdown,
                ft.Text("💡 Kredi kartı seçiliyse eksi (-) tutarlar kart borcuna ödeme/iade, banka hesabı seçiliyse harcama sayılır.", size=10.5, color=TEXT_MUTED),
                stmt_password_input,
                ft.Row([
                    Button(
                        "📄 PDF / Ekstre Dosyası Yükle (.pdf, .csv, .txt)",
                        bgcolor=PRIMARY,
                        color="white",
                        expand=True,
                        on_click=trigger_statement_file_picker
                    ),
                    ft.IconButton(
                        icon=Icons.DELETE_OUTLINE,
                        icon_color=TEXT_MUTED,
                        tooltip="Metni ve Listeyi Temizle",
                        on_click=clear_statement_analyzer
                    ),
                ], spacing=6),
                stmt_progress,
                stmt_text_input,
                Button("🔍 Gelir / Gider Kalemlerini Analiz Et", bgcolor=T["line"], color=T["text"], on_click=run_statement_analysis),
                stmt_summary_text,
                stmt_sync_balance,
                stmt_preview_column,
            ], spacing=8, scroll=ft.ScrollMode.AUTO),
            width=370,
            height=480
        ),
        actions=[
            TextButton("İptal", on_click=lambda e: close_popup(statement_analyzer_dialog)),
            Button("✅ Tümünü Veritabanına İşle", bgcolor=ACCENT, color="white", on_click=import_parsed_statement_submit)
        ]
    )

    # ==========================================
    # 5C. AYLIK RAPOR: KATEGORİ PASTA GRAFİĞİ, GEÇEN AYLA KARŞILAŞTIRMA, PDF / EXCEL'E AKTARMA
    # ==========================================
    REPORT_COLORS = ["#6366F1", "#10B981", "#F59E0B", "#EF4444", "#06B6D4", "#EC4899", "#8B5CF6", "#84CC16", "#F97316", "#64748B"]
    report_state = {"ym": None}

    def _ym_shift(ym: str, delta: int) -> str:
        y, m = int(ym[:4]), int(ym[5:7])
        m += delta
        while m < 1:
            m += 12
            y -= 1
        while m > 12:
            m -= 12
            y += 1
        return f"{y:04d}-{m:02d}"

    def _ym_label(ym: str) -> str:
        return f"{TURKISH_MONTHS[int(ym[5:7])]} {ym[:4]}"

    def _pct_change(cur_val: float, prev_val: float):
        if prev_val <= 0:
            return None
        return (cur_val - prev_val) / prev_val * 100.0

    def build_monthly_report(ym: str) -> dict:
        """Seçilen ayın gelir/gider özeti, kategori dağılımı ve bir önceki ayla karşılaştırması (sadece gerçek kayıtlardan)."""
        prev_ym = _ym_shift(ym, -1)
        conn = get_db()
        cur = conn.cursor()

        def totals(month):
            cur.execute("""
                SELECT type, SUM(amount) AS t, COUNT(*) AS c FROM transactions
                WHERE strftime('%Y-%m', date) = ? GROUP BY type
            """, (month,))
            out = {"Gelir": 0.0, "Gider": 0.0, "count": 0}
            for r in cur.fetchall():
                out[r["type"]] = float(r["t"] or 0.0)
                out["count"] += int(r["c"] or 0)
            return out

        def cats(month):
            cur.execute("""
                SELECT category, SUM(amount) AS t, COUNT(*) AS c FROM transactions
                WHERE type = 'Gider' AND strftime('%Y-%m', date) = ?
                GROUP BY category ORDER BY t DESC
            """, (month,))
            return {r["category"]: (float(r["t"] or 0.0), int(r["c"] or 0)) for r in cur.fetchall()}

        cur_tot, prev_tot = totals(ym), totals(prev_ym)
        cur_cats, prev_cats = cats(ym), cats(prev_ym)

        cur.execute("""
            SELECT t.date, t.title, t.category, t.type, t.amount, COALESCE(a.name, '-') AS acc
            FROM transactions t LEFT JOIN accounts a ON a.id = t.account_id
            WHERE strftime('%Y-%m', t.date) = ?
            ORDER BY t.date ASC, t.id ASC
        """, (ym,))
        tx = [dict(r) for r in cur.fetchall()]
        conn.close()

        exp_total = cur_tot["Gider"]
        categories = []
        for cat, (amt, cnt) in cur_cats.items():
            p_amt = prev_cats.get(cat, (0.0, 0))[0]
            categories.append({
                "category": cat, "amount": amt, "count": cnt,
                "pct": (amt / exp_total * 100.0) if exp_total > 0 else 0.0,
                "prev": p_amt, "diff": amt - p_amt, "change": _pct_change(amt, p_amt),
            })
        # Geçen ay olup bu ay hiç harcanmayan kategoriler de karşılaştırmada görünsün
        for cat, (p_amt, _c) in prev_cats.items():
            if cat not in cur_cats:
                categories.append({"category": cat, "amount": 0.0, "count": 0, "pct": 0.0,
                                   "prev": p_amt, "diff": -p_amt, "change": -100.0})

        y, m = int(ym[:4]), int(ym[5:7])
        days_in_month = calendar.monthrange(y, m)[1]
        today = get_active_date()
        if (today.year, today.month) == (y, m):
            elapsed = max(1, today.day)
        elif datetime.date(y, m, 1) > today:
            elapsed = 0
        else:
            elapsed = days_in_month

        # Günlük ortalama: içinde bulunulan ayda sadece bugüne kadarki harcamalar (ileri tarihli taksitler hariç)
        if (today.year, today.month) == (y, m):
            spent_so_far = sum(t["amount"] for t in tx if t["type"] == "Gider" and t["date"] <= today.isoformat())
        else:
            spent_so_far = exp_total
        top_expenses = sorted([t for t in tx if t["type"] == "Gider"], key=lambda t: t["amount"], reverse=True)[:5]
        return {
            "ym": ym, "label": _ym_label(ym), "prev_ym": prev_ym, "prev_label": _ym_label(prev_ym),
            "income": cur_tot["Gelir"], "expense": exp_total, "net": cur_tot["Gelir"] - exp_total,
            "prev_income": prev_tot["Gelir"], "prev_expense": prev_tot["Gider"],
            "prev_net": prev_tot["Gelir"] - prev_tot["Gider"],
            "income_change": _pct_change(cur_tot["Gelir"], prev_tot["Gelir"]),
            "expense_change": _pct_change(exp_total, prev_tot["Gider"]),
            "count": cur_tot["count"], "daily_avg": (spent_so_far / elapsed) if elapsed else 0.0,
            "elapsed_days": elapsed, "days_in_month": days_in_month,
            "categories": categories, "transactions": tx, "top_expenses": top_expenses,
        }

    # --- Pillow ile pasta (halka) grafiği: Flet sürümünden bağımsız (masaüstü 1.0 ve APK 0.28'de aynı çalışır) ---
    def _find_font_path(bold=False):
        cands = [
            r"C:\Windows\Fonts\arialbd.ttf" if bold else r"C:\Windows\Fonts\arial.ttf",
            r"C:\Windows\Fonts\segoeuib.ttf" if bold else r"C:\Windows\Fonts\segoeui.ttf",
            "/system/fonts/Roboto-Bold.ttf" if bold else "/system/fonts/Roboto-Regular.ttf",
            "/system/fonts/NotoSans-Bold.ttf" if bold else "/system/fonts/NotoSans-Regular.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "/System/Library/Fonts/Supplemental/Arial Bold.ttf" if bold else "/System/Library/Fonts/Supplemental/Arial.ttf",
        ]
        for c in cands:
            if os.path.exists(c):
                return c
        return None

    def _pil_font(size, bold=False):
        from PIL import ImageFont
        fp = _find_font_path(bold)
        if fp:
            try:
                return ImageFont.truetype(fp, size)
            except Exception:
                pass
        try:
            return ImageFont.load_default(size=size)
        except Exception:
            return ImageFont.load_default()

    def _hex_rgb(h):
        h = h.lstrip("#")
        return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))

    def _render_pie_image(slices, center_title="", center_value="", size=520, bg=None, text_rgb=(248, 250, 252)):
        """slices: [(etiket, tutar, '#renk')]. bg=None → şeffaf arka plan. 3x büyük çizip küçültür (yumuşak kenar)."""
        from PIL import Image, ImageDraw
        S = 3
        if bg is None:
            bg = (0, 0, 0, 0)
            big = Image.new("RGBA", (size * S, size * S), bg)
        else:
            big = Image.new("RGB", (size * S, size * S), bg)
        d = ImageDraw.Draw(big)
        pad = 14 * S
        box = [pad, pad, size * S - pad, size * S - pad]
        total = sum(max(0.0, v) for _l, v, _c in slices)
        if total <= 0:
            d.ellipse(box, fill=(51, 65, 85))
        else:
            start = -90.0
            for _lbl, val, col in slices:
                if val <= 0:
                    continue
                ext = 360.0 * val / total
                d.pieslice(box, start, start + ext, fill=_hex_rgb(col), outline=bg, width=4 * S)
                start += ext
        hole = int(size * S * 0.30)
        c = size * S // 2
        d.ellipse([c - hole, c - hole, c + hole, c + hole], fill=bg)
        if center_title:
            f1 = _pil_font(int(size * 0.052) * S)
            w = d.textlength(center_title, font=f1)
            d.text((c - w / 2, c - int(size * 0.075) * S), center_title, font=f1, fill=(148, 163, 184))
        if center_value:
            f2 = _pil_font(int(size * 0.064) * S, bold=True)
            w = d.textlength(center_value, font=f2)
            d.text((c - w / 2, c - int(size * 0.005) * S), center_value, font=f2, fill=text_rgb)
        return big.resize((size, size), Image.LANCZOS)

    def _pie_slices(rep, max_slices=7):
        cats_ = [c for c in rep["categories"] if c["amount"] > 0]
        slices = []
        for i, c in enumerate(cats_[:max_slices]):
            slices.append((c["category"], c["amount"], REPORT_COLORS[i % len(REPORT_COLORS)]))
        rest = sum(c["amount"] for c in cats_[max_slices:])
        if rest > 0:
            slices.append(("Diğer kategoriler", rest, REPORT_COLORS[-1]))
        return slices

    def _image_control_from_pil(img, width=None, height=None):
        import io
        import base64
        import inspect
        buf = io.BytesIO()
        img.save(buf, "PNG")
        data = buf.getvalue()
        kw = {}
        if width:
            kw["width"] = width
        if height:
            kw["height"] = height
        params = inspect.signature(ft.Image.__init__).parameters
        if "src_base64" in params:  # Flet 0.x (APK)
            return ft.Image(src_base64=base64.b64encode(data).decode("ascii"), **kw)
        return ft.Image(src=data, **kw)  # Flet 1.0+

    def _change_text(change, inverse=False):
        """inverse=True: artış kötü (gider). Rengi buna göre seçer."""
        if change is None:
            return ft.Text("geçen ay veri yok", size=10.5, color=TEXT_MUTED)
        up = change > 0
        good = (not up) if inverse else up
        col = ACCENT if good else DANGER
        if abs(change) < 0.05:
            col = TEXT_MUTED
        arrow = "▲" if up else ("▼" if change < 0 else "•")
        return ft.Text(f"{arrow} %{abs(change):.1f} geçen aya göre", size=10.5, color=col, weight=ft.FontWeight.W_500)

    # --- Dışa aktarma: Excel (.xlsx, ek kütüphane gerekmez) ---
    def _xlsx_bytes(sheets):
        """sheets: [(ad, [satırlar], [sütun genişlikleri])]. Hücre: str / sayı / ('para', sayı) / ('baslik', str) / ('yuzde', sayı)."""
        import io
        import zipfile
        from xml.sax.saxutils import escape

        def col_name(i):
            s = ""
            i += 1
            while i:
                i, r = divmod(i - 1, 26)
                s = chr(65 + r) + s
            return s

        styles = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                  '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
                  '<numFmts count="2"><numFmt numFmtId="164" formatCode="#,##0.00 &quot;₺&quot;"/>'
                  '<numFmt numFmtId="165" formatCode="0.0&quot;%&quot;"/></numFmts>'
                  '<fonts count="3"><font><sz val="11"/><name val="Calibri"/></font>'
                  '<font><b/><sz val="11"/><color rgb="FFFFFFFF"/><name val="Calibri"/></font>'
                  '<font><b/><sz val="14"/><name val="Calibri"/></font></fonts>'
                  '<fills count="3"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill>'
                  '<fill><patternFill patternType="solid"><fgColor rgb="FF4F46E5"/><bgColor indexed="64"/></patternFill></fill></fills>'
                  '<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>'
                  '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
                  '<cellXfs count="5"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>'
                  '<xf numFmtId="164" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/>'
                  '<xf numFmtId="0" fontId="1" fillId="2" borderId="0" xfId="0" applyFont="1" applyFill="1"/>'
                  '<xf numFmtId="165" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/>'
                  '<xf numFmtId="0" fontId="2" fillId="0" borderId="0" xfId="0" applyFont="1"/></cellXfs>'
                  '<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>')

        def cell_xml(ref, v):
            style = 0
            if isinstance(v, tuple):
                kind, v = v
                style = {"para": 1, "baslik": 2, "yuzde": 3, "buyuk": 4}.get(kind, 0)
            if v is None or v == "":
                return f'<c r="{ref}" s="{style}"/>' if style else ""
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                return f'<c r="{ref}" s="{style}"><v>{round(float(v), 4)}</v></c>'
            return f'<c r="{ref}" s="{style}" t="inlineStr"><is><t xml:space="preserve">{escape(str(v))}</t></is></c>'

        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
            sheet_entries, rels, ctypes = [], [], []
            for idx, (name, rows, widths) in enumerate(sheets, 1):
                cols = "".join(f'<col min="{i}" max="{i}" width="{w}" customWidth="1"/>' for i, w in enumerate(widths or [], 1))
                body = []
                for r_i, row in enumerate(rows, 1):
                    cells = "".join(cell_xml(f"{col_name(c_i)}{r_i}", v) for c_i, v in enumerate(row))
                    body.append(f'<row r="{r_i}">{cells}</row>')
                z.writestr(f"xl/worksheets/sheet{idx}.xml",
                           '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                           '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
                           + (f"<cols>{cols}</cols>" if cols else "") + f'<sheetData>{"".join(body)}</sheetData></worksheet>')
                safe = escape(name[:31])
                sheet_entries.append(f'<sheet name="{safe}" sheetId="{idx}" r:id="rId{idx}"/>')
                rels.append(f'<Relationship Id="rId{idx}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet{idx}.xml"/>')
                ctypes.append(f'<Override PartName="/xl/worksheets/sheet{idx}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>')
            n = len(sheets)
            rels.append(f'<Relationship Id="rId{n + 1}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>')
            z.writestr("[Content_Types].xml",
                       '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                       '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                       '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                       '<Default Extension="xml" ContentType="application/xml"/>'
                       '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
                       '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
                       + "".join(ctypes) + '</Types>')
            z.writestr("_rels/.rels",
                       '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                       '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                       '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>')
            z.writestr("xl/workbook.xml",
                       '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                       '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
                       f'<sheets>{"".join(sheet_entries)}</sheets></workbook>')
            z.writestr("xl/_rels/workbook.xml.rels",
                       '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                       '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">' + "".join(rels) + '</Relationships>')
            z.writestr("xl/styles.xml", styles)
        return buf.getvalue()

    def build_report_xlsx(rep) -> bytes:
        P = lambda v: ("para", v)
        H = lambda v: ("baslik", v)
        Y = lambda v: ("yuzde", v)
        ozet = [
            [("buyuk", f"FinansKoç Aylık Rapor — {rep['label']}")],
            [f"Oluşturulma: {datetime.datetime.now().strftime('%d.%m.%Y %H:%M')}"],
            [],
            [H("Kalem"), H(rep["label"]), H(rep["prev_label"]), H("Fark"), H("Değişim %")],
            ["Toplam Gelir", P(rep["income"]), P(rep["prev_income"]), P(rep["income"] - rep["prev_income"]),
             Y(rep["income_change"]) if rep["income_change"] is not None else "-"],
            ["Toplam Gider", P(rep["expense"]), P(rep["prev_expense"]), P(rep["expense"] - rep["prev_expense"]),
             Y(rep["expense_change"]) if rep["expense_change"] is not None else "-"],
            ["Net (Gelir - Gider)", P(rep["net"]), P(rep["prev_net"]), P(rep["net"] - rep["prev_net"]), ""],
            [],
            ["İşlem sayısı", rep["count"]],
            ["Günlük ortalama harcama", P(rep["daily_avg"])],
        ]
        kat = [[H("Kategori"), H(rep["label"]), H("Pay %"), H(rep["prev_label"]), H("Fark"), H("Değişim %"), H("İşlem")]]
        for c in rep["categories"]:
            kat.append([c["category"], P(c["amount"]), Y(c["pct"]), P(c["prev"]), P(c["diff"]),
                        Y(c["change"]) if c["change"] is not None else "yeni", c["count"]])
        kat.append(["TOPLAM", P(rep["expense"]), Y(100.0 if rep["expense"] > 0 else 0.0), P(rep["prev_expense"]),
                    P(rep["expense"] - rep["prev_expense"]), "", ""])
        isl = [[H("Tarih"), H("Açıklama"), H("Kategori"), H("Tür"), H("Tutar"), H("Hesap")]]
        for t in rep["transactions"]:
            try:
                d = datetime.date.fromisoformat(t["date"]).strftime("%d.%m.%Y")
            except Exception:
                d = t["date"]
            isl.append([d, t["title"], t["category"], t["type"], P(t["amount"] if t["type"] == "Gelir" else -t["amount"]), t["acc"]])
        return _xlsx_bytes([
            ("Özet", ozet, [28, 18, 18, 16, 12]),
            ("Kategoriler", kat, [26, 16, 9, 16, 14, 11, 8]),
            ("İşlemler", isl, [12, 42, 22, 8, 15, 22]),
        ])

    # --- Dışa aktarma: PDF (Pillow ile A4 sayfa(lar) çizilir) ---
    def build_report_pdf(rep) -> bytes:
        import io
        from PIL import Image, ImageDraw
        W, Hh = 1240, 1754  # A4 @150 dpi
        M = 80
        white, ink, muted, line = (255, 255, 255), (15, 23, 42), (100, 116, 139), (226, 232, 240)
        green, red, indigo = (5, 150, 105), (220, 38, 38), (79, 70, 229)
        f_title, f_h, f_b, f_bb, f_s = _pil_font(46, True), _pil_font(30, True), _pil_font(24), _pil_font(24, True), _pil_font(20)
        tl = lambda v: format_tl(v, force_show=True)
        _keep = set("▲▼•—→←")

        def clean(txt):
            # PDF yazı tipinde olmayan emojileri (⚡, 📷 ...) çıkar
            return "".join(ch for ch in str(txt) if ord(ch) < 0x2190 or ch in _keep).strip()
        pages = []

        def new_page():
            im = Image.new("RGB", (W, Hh), white)
            dd = ImageDraw.Draw(im)
            dd.rectangle([0, 0, W, 14], fill=indigo)
            dd.text((M, Hh - 60), f"FinansKoç • {rep['label']} raporu • sayfa {len(pages) + 1}", font=f_s, fill=muted)
            pages.append(im)
            return im, dd

        def chg(v, inverse=False):
            if v is None:
                return "geçen ay veri yok", muted
            good = (v <= 0) if inverse else (v >= 0)
            return f"{'▲' if v > 0 else '▼'} %{abs(v):.1f}", (green if good else red)

        im, d = new_page()
        y = 60
        d.text((M, y), "FinansKoç Aylık Rapor", font=f_title, fill=ink); y += 62
        d.text((M, y), f"{rep['label']}  •  karşılaştırma: {rep['prev_label']}  •  oluşturulma {datetime.datetime.now().strftime('%d.%m.%Y %H:%M')}", font=f_s, fill=muted); y += 50

        # Özet kutuları
        bw = (W - 2 * M - 2 * 24) // 3
        for i, (lbl, val, ch, inv) in enumerate([
            ("Toplam Gelir", rep["income"], rep["income_change"], False),
            ("Toplam Gider", rep["expense"], rep["expense_change"], True),
            ("Net", rep["net"], None, False),
        ]):
            x0 = M + i * (bw + 24)
            d.rounded_rectangle([x0, y, x0 + bw, y + 150], radius=18, fill=(248, 250, 252), outline=line, width=2)
            d.text((x0 + 24, y + 20), lbl, font=f_b, fill=muted)
            col = (green if val >= 0 else red) if lbl == "Net" else ink
            d.text((x0 + 24, y + 56), tl(val), font=f_h, fill=col)
            if lbl != "Net":
                t, c = chg(ch, inv)
                d.text((x0 + 24, y + 104), t, font=f_s, fill=c)
            else:
                d.text((x0 + 24, y + 104), f"geçen ay: {tl(rep['prev_net'])}", font=f_s, fill=muted)
        y += 190

        # Pasta grafiği + açıklama
        d.text((M, y), "Kategorilere Göre Harcama Dağılımı", font=f_h, fill=ink); y += 54
        slices = _pie_slices(rep)
        pie = _render_pie_image(slices, "Toplam gider", tl(rep["expense"]), size=470, bg=white, text_rgb=ink)
        im.paste(pie, (M - 10, y))
        ly = y + 30
        if not slices:
            d.text((M + 500, ly), "Bu ay kayıtlı gider yok.", font=f_b, fill=muted)
        for lbl, val, col in slices:
            pct = (val / rep["expense"] * 100) if rep["expense"] else 0
            d.rounded_rectangle([M + 500, ly + 4, M + 526, ly + 30], radius=6, fill=_hex_rgb(col))
            d.text((M + 545, ly), clean(lbl)[:26], font=f_b, fill=ink)
            right = f"{tl(val)}  (%{pct:.1f})"
            d.text((W - M - d.textlength(right, font=f_b), ly), right, font=f_b, fill=ink)
            ly += 52
        y += 500

        # Karşılaştırma tablosu
        d.text((M, y), f"Geçen Ayla Karşılaştırma ({rep['prev_label']} → {rep['label']})", font=f_h, fill=ink); y += 52
        cols_x = [M, M + 400, M + 640, M + 880]
        hdr = ["Kategori", rep["label"], rep["prev_label"], "Değişim"]
        d.rectangle([M, y, W - M, y + 44], fill=indigo)
        for x, h in zip(cols_x, hdr):
            d.text((x + 12, y + 9), h, font=f_bb, fill=white)
        y += 52

        def table_row(cells, colors):
            nonlocal y, im, d
            if y > Hh - 140:
                im, d = new_page()
                y = 60
            for x, txt, col in zip(cols_x, cells, colors):
                d.text((x + 12, y), txt, font=f_b, fill=col)
            y += 40
            d.line([M, y - 6, W - M, y - 6], fill=line, width=1)

        for c in rep["categories"]:
            t, col = chg(c["change"], inverse=True) if c["prev"] > 0 else ("yeni", muted)
            table_row([clean(c["category"])[:24], tl(c["amount"]), tl(c["prev"]), t], [ink, ink, muted, col])
        t, col = chg(rep["expense_change"], inverse=True)
        table_row(["TOPLAM", tl(rep["expense"]), tl(rep["prev_expense"]), t], [ink, ink, muted, col])
        y += 24

        # En büyük harcamalar
        if rep["top_expenses"]:
            if y > Hh - 400:
                im, d = new_page()
                y = 60
            d.text((M, y), "En Büyük 5 Harcama", font=f_h, fill=ink); y += 52
            for t_ in rep["top_expenses"]:
                try:
                    ds = datetime.date.fromisoformat(t_["date"]).strftime("%d.%m")
                except Exception:
                    ds = t_["date"]
                d.text((M + 12, y), f"{ds}   {clean(t_['title'])[:40]}  ({clean(t_['category'])})", font=f_b, fill=ink)
                amt_s = tl(t_["amount"])
                d.text((W - M - d.textlength(amt_s, font=f_b), y), amt_s, font=f_b, fill=red)
                y += 40

        # Tüm işlemler (yeni sayfa)
        if rep["transactions"]:
            im, d = new_page()
            y = 60
            d.text((M, y), f"{rep['label']} — Tüm İşlemler ({len(rep['transactions'])})", font=f_h, fill=ink); y += 56
            for t_ in rep["transactions"]:
                if y > Hh - 110:
                    im, d = new_page()
                    y = 60
                try:
                    ds = datetime.date.fromisoformat(t_["date"]).strftime("%d.%m.%Y")
                except Exception:
                    ds = t_["date"]
                is_inc = t_["type"] == "Gelir"
                d.text((M, y), ds, font=f_s, fill=muted)
                d.text((M + 150, y), clean(t_["title"])[:44], font=f_s, fill=ink)
                d.text((M + 700, y), clean(t_["category"])[:20], font=f_s, fill=muted)
                amt_s = ("+" if is_inc else "-") + tl(t_["amount"])
                d.text((W - M - d.textlength(amt_s, font=f_s), y), amt_s, font=f_s, fill=green if is_inc else red)
                y += 34

        buf = io.BytesIO()
        pages[0].save(buf, "PDF", resolution=150.0, save_all=True, append_images=pages[1:])
        return buf.getvalue()

    def _report_output_dir():
        """Masaüstü: Masaüstü/FinansKoc Raporlari  •  Android: İndirilenler (yazılamazsa uygulama klasörü)."""
        cands = []
        if _is_mobile_platform():
            cands += ["/storage/emulated/0/Download/FinansKoc", "/sdcard/Download/FinansKoc"]
        else:
            home = os.path.expanduser("~")
            cands += [os.path.join(home, "Desktop", "FinansKoc Raporlari"),
                      os.path.join(home, "OneDrive", "Desktop", "FinansKoc Raporlari"),
                      os.path.join(home, "Documents", "FinansKoc Raporlari")]
        cands.append(os.path.join(_STORAGE_DIR, "Raporlar"))
        for c in cands:
            try:
                os.makedirs(c, exist_ok=True)
                test = os.path.join(c, ".yazma_testi")
                with open(test, "w") as tf:
                    tf.write("ok")
                os.remove(test)
                return c
            except Exception:
                continue
        return _STORAGE_DIR

    def export_monthly_report(kind: str):
        ym = report_state["ym"]
        if not ym:
            return
        report_status.value = "⏳ Rapor hazırlanıyor..."
        report_status.color = TEXT_MUTED
        page.update()

        def _work():
            try:
                rep = build_monthly_report(ym)
                if kind == "pdf":
                    try:
                        data = build_report_pdf(rep)
                    except ImportError:
                        report_status.value = "❌ PDF için 'pillow' paketi gerekli: pip install pillow"
                        report_status.color = DANGER
                        page.update()
                        return
                    fname = f"FinansKoc Rapor {ym}.pdf"
                else:
                    data = build_report_xlsx(rep)
                    fname = f"FinansKoc Rapor {ym}.xlsx"

                # Tarayıcı (web) modunda dosyayı kullanıcının cihazına indir
                # Web ve telefon (Flet 1.x): sistemin "Kaydet" penceresi açılır, kullanıcı yeri seçer
                if (bool(getattr(page, "web", False)) or _is_mobile_platform()) and _native_fp["fp"] is not None:
                    async def _save_web():
                        try:
                            res = await _native_fp["fp"].save_file(file_name=fname, src_bytes=data)
                            if bool(getattr(page, "web", False)):
                                report_status.value = f"✅ '{fname}' indirildi."
                                report_status.color = ACCENT
                            elif res:
                                report_status.value = f"✅ Kaydedildi: {res}"
                                report_status.color = ACCENT
                            else:
                                report_status.value = "ℹ️ Kaydetme iptal edildi."
                                report_status.color = TEXT_MUTED
                        except Exception:
                            try:
                                out_dir = _report_output_dir()
                                path = os.path.join(out_dir, fname)
                                with open(path, "wb") as wf:
                                    wf.write(data)
                                report_status.value = f"✅ Kaydedildi: {path}"
                                report_status.color = ACCENT
                            except Exception as ex2:
                                report_status.value = f"❌ Kaydedilemedi: {ex2}"
                                report_status.color = DANGER
                        page.update()
                    page.run_task(_save_web)
                    return

                out_dir = _report_output_dir()
                path = os.path.join(out_dir, fname)
                with open(path, "wb") as wf:
                    wf.write(data)
                report_status.value = f"✅ Kaydedildi: {path}"
                report_status.color = ACCENT
                page.update()
                notify(f"📄 Rapor kaydedildi: {fname}", ACCENT)
                if os.name == "nt":
                    try:
                        os.startfile(path)
                    except Exception:
                        pass
            except Exception as ex:
                report_status.value = f"❌ Rapor oluşturulamadı: {ex}"
                report_status.color = DANGER
                page.update()

        _run_bg(_work)

    report_body = ft.Column(spacing=10, scroll=ft.ScrollMode.AUTO, expand=True)
    report_month_label = ft.Text("", size=15, weight=ft.FontWeight.BOLD, color=T["text"], text_align=ft.TextAlign.CENTER)
    report_status = ft.Text("", size=11, color=TEXT_MUTED, selectable=True)

    def _summary_card(title, value_text, value_color, change_ctrl):
        return ft.Container(
            content=ft.Column([
                ft.Text(title, size=11, color=TEXT_MUTED),
                ft.Text(value_text, size=14.5, weight=ft.FontWeight.BOLD, color=value_color),
                change_ctrl,
            ], spacing=2),
            padding=10, border_radius=12, bgcolor=T["bg"], border=border.all(1, T["line"]), expand=True,
        )

    def render_monthly_report():
        ym = report_state["ym"]
        rep = build_monthly_report(ym)
        report_month_label.value = rep["label"]
        report_body.controls.clear()

        report_body.controls.append(ft.Row([
            _summary_card("Gelir", format_tl(rep["income"]), ACCENT, _change_text(rep["income_change"])),
            _summary_card("Gider", format_tl(rep["expense"]), DANGER, _change_text(rep["expense_change"], inverse=True)),
        ], spacing=8))
        net_col = ACCENT if rep["net"] >= 0 else DANGER
        report_body.controls.append(ft.Row([
            _summary_card("Net (Gelir − Gider)", format_tl(rep["net"]), net_col,
                          ft.Text(f"geçen ay: {format_tl(rep['prev_net'])}", size=10.5, color=TEXT_MUTED)),
            _summary_card("Günlük ort. harcama", format_tl(rep["daily_avg"]), T["text"],
                          ft.Text(f"{rep['count']} işlem • {rep['elapsed_days']}/{rep['days_in_month']} gün", size=10.5, color=TEXT_MUTED)),
        ], spacing=8))

        # Pasta grafiği
        report_body.controls.append(ft.Text("🥧 Kategorilere Göre Harcama", size=13.5, weight=ft.FontWeight.BOLD, color=T["text"]))
        slices = _pie_slices(rep)
        if not slices:
            report_body.controls.append(ft.Text("Bu ay kayıtlı gider yok.", size=12, color=TEXT_MUTED, italic=True))
        else:
            try:
                center_val = format_tl(rep["expense"])
                img = _render_pie_image(slices, "Toplam gider", center_val, size=440)
                report_body.controls.append(ft.Row([_image_control_from_pil(img, width=220, height=220)], alignment=ft.MainAxisAlignment.CENTER))
            except Exception:
                pass  # Pillow yoksa aşağıdaki oran çubukları yine gösterilir
            for lbl, val, col in slices:
                pct = val / rep["expense"] if rep["expense"] else 0
                report_body.controls.append(ft.Column([
                    ft.Row([
                        ft.Container(width=12, height=12, bgcolor=col, border_radius=3),
                        ft.Text(lbl, size=12, color=T["text"], expand=True),
                        ft.Text(f"{format_tl(val)}  %{pct * 100:.1f}", size=12, color=T["text"], weight=ft.FontWeight.W_500),
                    ], spacing=8),
                    ft.ProgressBar(value=pct, color=col, bgcolor=T["line"], height=5),
                ], spacing=3))

        # Geçen ayla karşılaştırma
        report_body.controls.append(ft.Text(f"📊 {rep['prev_label']} ile Karşılaştırma", size=13.5, weight=ft.FontWeight.BOLD, color=T["text"]))
        if not rep["categories"]:
            report_body.controls.append(ft.Text("Karşılaştırılacak gider yok.", size=12, color=TEXT_MUTED, italic=True))
        for c in rep["categories"]:
            if c["prev"] <= 0:
                ch_txt, ch_col = "yeni", WARNING
            else:
                ch = c["change"]
                ch_txt = f"{'▲' if ch > 0 else '▼'} %{abs(ch):.0f}"
                ch_col = DANGER if ch > 0.05 else (ACCENT if ch < -0.05 else TEXT_MUTED)
            report_body.controls.append(ft.Container(
                content=ft.Row([
                    ft.Column([
                        ft.Text(c["category"], size=12, color=T["text"], weight=ft.FontWeight.W_500),
                        ft.Text(f"{format_tl(c['amount'])}  ←  {format_tl(c['prev'])}", size=10.5, color=TEXT_MUTED),
                    ], spacing=1, expand=True),
                    ft.Text(ch_txt, size=12, color=ch_col, weight=ft.FontWeight.BOLD),
                ]),
                padding=pad.symmetric(horizontal=10, vertical=6), border_radius=8, bgcolor=T["bg"],
                border=border.all(1, T["line"]),
            ))

        # En büyük harcamalar
        if rep["top_expenses"]:
            report_body.controls.append(ft.Text("🔝 En Büyük 5 Harcama", size=13.5, weight=ft.FontWeight.BOLD, color=T["text"]))
            for t_ in rep["top_expenses"]:
                report_body.controls.append(ft.Row([
                    ft.Text(f"{t_['date'][8:10]}.{t_['date'][5:7]}  {t_['title']}", size=11.5, color=T["text"], expand=True,
                            max_lines=1, overflow=ft.TextOverflow.ELLIPSIS),
                    ft.Text(format_tl(t_["amount"]), size=11.5, color=DANGER),
                ]))
        page.update()

    def change_report_month(delta):
        report_state["ym"] = _ym_shift(report_state["ym"], delta)
        report_status.value = ""
        render_monthly_report()

    monthly_report_dialog = ft.AlertDialog(
        title=ft.Row([
            ft.Icon(Icons.PIE_CHART, color=ACCENT, size=22),
            ft.Text("Aylık Rapor", size=16, weight=ft.FontWeight.BOLD, color=T["text"]),
        ], spacing=8),
        content=ft.Container(
            content=ft.Column([
                ft.Row([
                    ft.IconButton(icon=Icons.CHEVRON_LEFT, icon_color=T["text"], tooltip="Önceki ay", on_click=lambda e: change_report_month(-1)),
                    ft.Container(content=report_month_label, expand=True, alignment=align.center),
                    ft.IconButton(icon=Icons.CHEVRON_RIGHT, icon_color=T["text"], tooltip="Sonraki ay", on_click=lambda e: change_report_month(1)),
                ]),
                report_body,
                ft.Row([
                    Button("📄 PDF'e Aktar", bgcolor="#B91C1C", color="white", expand=True, on_click=lambda e: export_monthly_report("pdf")),
                    Button("📊 Excel'e Aktar", bgcolor="#047857", color="white", expand=True, on_click=lambda e: export_monthly_report("xlsx")),
                ], spacing=8),
                report_status,
            ], spacing=8),
            width=390,
            height=560,
        ),
        actions=[TextButton("Kapat", on_click=lambda e: close_popup(monthly_report_dialog))],
    )

    def open_monthly_report_dialog(e=None):
        d = get_active_date()
        report_state["ym"] = f"{d.year:04d}-{d.month:02d}"
        report_status.value = ""
        render_monthly_report()
        show_popup(monthly_report_dialog)

    # 6. BÖLÜMSEL VE TEKİL VERİ SIFIRLAMA / SİLME SİSTEMİ
    def confirm_action(title, message, on_confirm):
        def do_confirm(e):
            close_popup(conf_dialog)
            on_confirm()
            render_current_view()
            page.update()

        conf_dialog = ft.AlertDialog(
            title=ft.Text(f"⚠️ {title}", weight=ft.FontWeight.BOLD, color=DANGER),
            content=ft.Text(message, size=13.5),
            actions=[
                TextButton("Vazgeç", on_click=lambda e: close_popup(conf_dialog)),
                Button("Evet, Onayla", bgcolor=DANGER, color="white", on_click=do_confirm),
            ]
        )
        show_popup(conf_dialog)

    def reset_all_data():
        conn = get_db()
        cur = conn.cursor()
        cur.execute("DELETE FROM transactions")
        cur.execute("DELETE FROM receivables")
        cur.execute("DELETE FROM subscriptions")
        cur.execute("DELETE FROM savings_goals")
        cur.execute("DELETE FROM accounts")
        cur.execute("DELETE FROM custom_investments")
        cur.execute("UPDATE precious_metals SET grams = 0.0, updated_at = ''")
        cur.execute("INSERT OR REPLACE INTO app_settings (key, value) VALUES ('investment_pool_balance', '0.0')")
        conn.commit()
        conn.close()
        notify("Tüm bankalar, hesaplar, yatırım varlıkları, yatırım havuzu ve veriler sıfırlandı! 🔄", DANGER)

    def reset_investments_data():
        conn = get_db()
        cur = conn.cursor()
        cur.execute("DELETE FROM custom_investments")
        cur.execute("UPDATE precious_metals SET grams = 0.0, updated_at = ''")
        conn.commit()
        conn.close()
        notify("Tüm yatırım varlıkları sıfırlandı! 📈", WARNING)

    def delete_single_investment(inv_id, inv_name):
        conn = get_db()
        cur = conn.cursor()
        cur.execute("DELETE FROM custom_investments WHERE id = ?", (inv_id,))
        conn.commit()
        conn.close()
        notify(f"'{inv_name}' varlığı portföyden silindi! 🗑️", ACCENT)

    def reset_goals_data():
        conn = get_db()
        cur = conn.cursor()
        cur.execute("DELETE FROM savings_goals")
        conn.commit()
        conn.close()
        notify("Tüm birikim hedefleri sıfırlandı! 🎯", WARNING)

    def delete_single_goal(gid, title):
        conn = get_db()
        cur = conn.cursor()
        cur.execute("DELETE FROM savings_goals WHERE id = ?", (gid,))
        conn.commit()
        conn.close()
        notify(f"'{title}' hedefi silindi! 🗑️", ACCENT)

    def reset_single_goal_progress(gid, title):
        conn = get_db()
        cur = conn.cursor()
        cur.execute("UPDATE savings_goals SET current_amount = 0.0 WHERE id = ?", (gid,))
        conn.commit()
        conn.close()
        notify(f"'{title}' hedefinin birikimi 0 ₺ olarak sıfırlandı! 🔄", ACCENT)

    def reset_transactions_data():
        conn = get_db()
        cur = conn.cursor()
        cur.execute("DELETE FROM transactions")
        conn.commit()
        conn.close()
        notify("Tüm işlem ve taksit geçmişi sıfırlandı! 💳", WARNING)

    def delete_single_transaction(tid, title, amount, t_type, acc_id):
        conn = get_db()
        cur = conn.cursor()
        cur.execute("DELETE FROM transactions WHERE id = ?", (tid,))
        if acc_id:
            cur.execute("SELECT type FROM accounts WHERE id = ?", (acc_id,))
            acc_row = cur.fetchone()
            if acc_row and acc_row["type"] == "Kredi Kartı":
                if t_type == "Gider":
                    cur.execute(
                        "UPDATE accounts SET current_debt = MAX(0.0, current_debt - ?), period_debt = MAX(0.0, period_debt - ?) WHERE id = ?",
                        (amount, amount, acc_id)
                    )
            else:
                if t_type == "Gider":
                    cur.execute("UPDATE accounts SET balance = balance + ? WHERE id = ?", (amount, acc_id))
                elif t_type == "Gelir":
                    cur.execute("UPDATE accounts SET balance = balance - ? WHERE id = ?", (amount, acc_id))
        conn.commit()
        conn.close()
        notify(f"'{title}' işlemi silindi ve bakiye/limit güncellendi! 🗑️", ACCENT)

    def reset_subscriptions_data():
        conn = get_db()
        cur = conn.cursor()
        cur.execute("DELETE FROM subscriptions")
        conn.commit()
        conn.close()
        notify("Tüm sabit gider ve abonelikler sıfırlandı! 📅", WARNING)

    def delete_single_subscription(sid, name):
        conn = get_db()
        cur = conn.cursor()
        cur.execute("DELETE FROM subscriptions WHERE id = ?", (sid,))
        conn.commit()
        conn.close()
        notify(f"'{name}' aboneliği silindi! 🗑️", ACCENT)

    def reset_receivables_data():
        conn = get_db()
        cur = conn.cursor()
        cur.execute("DELETE FROM receivables")
        conn.commit()
        conn.close()
        notify("Tüm ortak harcama ve alacak kayıtları sıfırlandı! 🤝", WARNING)

    def delete_single_receivable(rid, title):
        conn = get_db()
        cur = conn.cursor()
        cur.execute("DELETE FROM receivables WHERE id = ?", (rid,))
        conn.commit()
        conn.close()
        notify(f"'{title}' kaydı silindi! 🗑️", ACCENT)

    def reset_accounts_data():
        conn = get_db()
        cur = conn.cursor()
        cur.execute("DELETE FROM accounts")
        conn.commit()
        conn.close()
        notify("Tüm banka ve kart hesapları silindi! 🏦", WARNING)

    def delete_single_account(acc_id, name):
        conn = get_db()
        cur = conn.cursor()
        cur.execute("DELETE FROM accounts WHERE id = ?", (acc_id,))
        conn.commit()
        conn.close()
        notify(f"'{name}' hesabı/kartı silindi! 🗑️", ACCENT)

    def reset_balances_only():
        conn = get_db()
        cur = conn.cursor()
        cur.execute("UPDATE accounts SET balance = 0.0, current_debt = 0.0, period_debt = 0.0")
        conn.commit()
        conn.close()
        notify("Tüm hesap bakiyeleri ve kart borçları 0,00 ₺ olarak sıfırlandı! 💰", WARNING)

    def reset_single_cc_debt(card_id, card_name):
        conn = get_db()
        cur = conn.cursor()
        cur.execute("UPDATE accounts SET current_debt = 0.0, period_debt = 0.0 WHERE id = ?", (card_id,))
        conn.commit()
        conn.close()
        notify(f"'{card_name}' kartının tüm dönem ve taksit borçları 0,00 ₺ olarak sıfırlandı! 🔄", ACCENT)

    reset_hub_dialog = ft.AlertDialog(
        title=ft.Row([
            ft.Icon(Icons.DELETE_SWEEP, color=DANGER, size=24),
            ft.Text("Sıfırlama Merkezi", weight=ft.FontWeight.BOLD, color=T["text"]),
        ], spacing=8),
        content=ft.Container(
            content=ft.Column([
                ft.Text("Sadece istediğiniz sekmeyi veya tüm uygulamayı sıfırlayabilirsiniz:", size=12.5, color=TEXT_MUTED),
                ft.Divider(color=T["line"]),
                Button(
                    "🎯 Sadece Birikim Hedeflerini Sıfırla",
                    bgcolor=T["card"],
                    color=T["text"],
                    on_click=lambda e: (close_popup(reset_hub_dialog), confirm_action("Birikim Hedeflerini Sıfırla", "Tüm birikim hedefleriniz silinecektir. Emin misiniz?", reset_goals_data))
                ),
                Button(
                    "📈 Sadece Yatırım Varlıklarını Sıfırla",
                    bgcolor=T["card"],
                    color=T["text"],
                    on_click=lambda e: (close_popup(reset_hub_dialog), confirm_action("Yatırım Varlıklarını Sıfırla", "Eklediğiniz tüm yatırım varlıkları (Hisse, Fon, Kripto, Döviz, Altın vb.) silinecektir. Emin misiniz?", reset_investments_data))
                ),
                Button(
                    "💳 Sadece İşlem & Taksitleri Sıfırla",
                    bgcolor=T["card"],
                    color=T["text"],
                    on_click=lambda e: (close_popup(reset_hub_dialog), confirm_action("İşlemleri Sıfırla", "Tüm gelir, gider ve taksit geçmişiniz silinecektir. Emin misiniz?", reset_transactions_data))
                ),
                Button(
                    "📅 Sadece Abonelikleri Sıfırla",
                    bgcolor=T["card"],
                    color=T["text"],
                    on_click=lambda e: (close_popup(reset_hub_dialog), confirm_action("Abonelikleri Sıfırla", "Tüm sabit gider ve abonelikleriniz silinecektir. Emin misiniz?", reset_subscriptions_data))
                ),
                Button(
                    "🤝 Sadece Bölüşüm & Alacakları Sıfırla",
                    bgcolor=T["card"],
                    color=T["text"],
                    on_click=lambda e: (close_popup(reset_hub_dialog), confirm_action("Alacakları Sıfırla", "Tüm ortak harcama ve alacak kayıtlarınız silinecektir. Emin misiniz?", reset_receivables_data))
                ),
                Button(
                    "🏦 Sadece Banka & Kartları Sil",
                    bgcolor=T["card"],
                    color=T["text"],
                    on_click=lambda e: (close_popup(reset_hub_dialog), confirm_action("Bankaları ve Kartları Sil", "Tanımlı tüm banka ve kredi kartı hesaplarınız silinecektir. Emin misiniz?", reset_accounts_data))
                ),
                Button(
                    "💰 Bakiyeleri ve Kart Borçlarını 0 ₺ Yap",
                    bgcolor=T["card"],
                    color=T["text"],
                    on_click=lambda e: (close_popup(reset_hub_dialog), confirm_action("Bakiyeleri & Borçları Sıfırla", "Bankalarınız ve kartlarınız silinmeyecek; yalnızca hesap bakiyeleri ve kredi kartı borçları 0,00 ₺ yapılacaktır. Emin misiniz?", reset_balances_only))
                ),
                ft.Divider(color=T["line"]),
                Button(
                    "⚠️ TÜM VERİLERİ SIFIRLA (Genel)",
                    bgcolor=DANGER,
                    color="white",
                    on_click=lambda e: (close_popup(reset_hub_dialog), confirm_action("Genel Sıfırlama (Fabrika Ayarları)", "Tüm bankalar, kartlar, işlemler, taksitler, abonelikler ve hedefler tamamen silinecektir. Emin misiniz?", reset_all_data))
                ),
            ], spacing=10, scroll=ft.ScrollMode.AUTO),
            width=360,
            height=430,
        ),
        actions=[
            TextButton("Kapat", on_click=lambda e: close_popup(reset_hub_dialog)),
        ]
    )

    # 7. İNTERAKTİF AYLIK FİNANS TAKVİMİ & TARİH KALİBRASYONU
    cal_state = {"year": get_active_date().year, "month": get_active_date().month}
    cal_grid_container = ft.Column(spacing=6, tight=True)
    cal_header_title = ft.Text("", size=16, weight=ft.FontWeight.BOLD, color=T["text"])
    cal_summary_subtitle = ft.Text("", size=11.5, color=ACCENT)

    def on_system_date_picker_change(e):
        if app_date_picker.value:
            picked = app_date_picker.value
            if isinstance(picked, datetime.datetime):
                picked = picked.date()
            set_active_date(picked)
            cal_state["year"] = picked.year
            cal_state["month"] = picked.month
            close_popup(calendar_dialog)
            render_current_view()
            notify(f"Uygulama takvimi '{format_turkish_date(picked)}' olarak güncellendi! 📅", ACCENT)
            page.update()

    app_date_picker = ft.DatePicker(
        first_date=datetime.date(2024, 1, 1),
        last_date=datetime.date(2030, 12, 31),
        help_text="Bugünün Tarihini Seçin (Takvim Senkronizasyonu)",
        cancel_text="İptal",
        confirm_text="Tarihi Ayarla",
        on_change=on_system_date_picker_change
    )

    def select_calendar_day(day_num):
        target = datetime.date(cal_state["year"], cal_state["month"], day_num)
        set_active_date(target)
        close_popup(calendar_dialog)
        render_current_view()
        _, m_days = calendar.monthrange(target.year, target.month)
        rem = max(0, m_days - target.day)
        notify(f"Tarih: {format_turkish_date(target)} ({TURKISH_MONTHS[target.month]} ayının bitmesine {rem} gün kaldı) 📅", ACCENT)
        page.update()

    def build_calendar_grid():
        active_d = get_active_date()
        y, m = cal_state["year"], cal_state["month"]
        first_weekday, num_days = calendar.monthrange(y, m)
        month_name = TURKISH_MONTHS[m]
        cal_header_title.value = f"📅 {month_name} {y} ({num_days} Gün)"

        if y == active_d.year and m == active_d.month:
            rem_d = max(0, num_days - active_d.day)
            cal_summary_subtitle.value = f"Bugün: {active_d.day} {month_name} ({TURKISH_DAYS[active_d.weekday()]}) • Ay Sonuna Kalan: {rem_d} Gün"
        else:
            cal_summary_subtitle.value = f"Seçili Ay: {month_name} {y} • Toplam {num_days} Gün Çekiyor"

        conn = get_db()
        cur = conn.cursor()
        cur.execute("SELECT billing_day, name FROM subscriptions")
        sub_days = {}
        for s in cur.fetchall():
            sub_days.setdefault(s["billing_day"], []).append(f"Abonelik: {s['name']}")
        cur.execute("SELECT name, cutoff_day, due_day FROM accounts WHERE type = 'Kredi Kartı'")
        for cc_row in cur.fetchall():
            c_d = int(cc_row["cutoff_day"] if "cutoff_day" in cc_row.keys() and cc_row["cutoff_day"] else 15)
            d_d = int(cc_row["due_day"] if "due_day" in cc_row.keys() and cc_row["due_day"] else 25)
            sub_days.setdefault(c_d, []).append(f"✂️ {cc_row['name']} Hesap Kesim")
            sub_days.setdefault(d_d, []).append(f"⏳ {cc_row['name']} Son Ödeme")
        conn.close()

        day_headers = ft.Row([
            ft.Container(
                content=ft.Text(d_name, size=11, weight=ft.FontWeight.BOLD, color=TEXT_MUTED, text_align=ft.TextAlign.CENTER),
                width=40,
                alignment=align.center
            ) for d_name in TURKISH_DAYS_SHORT
        ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN)

        rows = [day_headers]
        month_cal = calendar.monthcalendar(y, m)
        for week in month_cal:
            week_cells = []
            for day_val in week:
                if day_val == 0:
                    week_cells.append(ft.Container(width=40, height=38))
                else:
                    is_today = (y == active_d.year and m == active_d.month and day_val == active_d.day)
                    has_sub = day_val in sub_days
                    is_past = (y == active_d.year and m == active_d.month and day_val < active_d.day)

                    bg = ACCENT if is_today else ("#312E81" if has_sub else (T["bg"] if is_past else T["card"]))
                    txt_color = "white" if (is_today or has_sub) else (T["text"] if not is_past else "#64748B")
                    bdr = border.all(1.5, "white" if is_today else ("#F59E0B" if has_sub else T["line"]))

                    week_cells.append(
                        ft.Container(
                            content=ft.Column([
                                ft.Text(str(day_val), size=12, weight=ft.FontWeight.BOLD if is_today else ft.FontWeight.NORMAL, color=txt_color),
                            ], alignment=ft.MainAxisAlignment.CENTER, horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=0),
                            width=40,
                            height=38,
                            border_radius=8,
                            bgcolor=bg,
                            border=bdr,
                            alignment=align.center,
                            tooltip=f"{day_val} {month_name} {y} (Bugün olarak ayarlamak için dokunun)" + (f" • Ödeme: {', '.join(sub_days[day_val])}" if has_sub else ""),
                            on_click=lambda e, dv=day_val: select_calendar_day(dv)
                        )
                    )
            rows.append(ft.Row(week_cells, alignment=ft.MainAxisAlignment.SPACE_BETWEEN))

        cal_grid_container.controls = rows

    def change_cal_month(delta):
        m = cal_state["month"] + delta
        y = cal_state["year"]
        if m < 1:
            m = 12
            y -= 1
        elif m > 12:
            m = 1
            y += 1
        cal_state["month"] = m
        cal_state["year"] = y
        build_calendar_grid()
        page.update()

    def open_calendar_dialog(e=None):
        active_d = get_active_date()
        cal_state["year"] = active_d.year
        cal_state["month"] = active_d.month
        build_calendar_grid()
        show_popup(calendar_dialog)

    calendar_dialog = ft.AlertDialog(
        title=ft.Row([
            cal_header_title,
            ft.Row([
                ft.IconButton(icon=Icons.CHEVRON_LEFT, icon_color=T["text"], icon_size=20, tooltip="Önceki Ay", on_click=lambda e: change_cal_month(-1)),
                ft.IconButton(icon=Icons.CHEVRON_RIGHT, icon_color=T["text"], icon_size=20, tooltip="Sonraki Ay", on_click=lambda e: change_cal_month(1)),
            ], spacing=0)
        ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
        content=ft.Container(
            content=ft.Column([
                cal_summary_subtitle,
                ft.Divider(color=T["line"]),
                cal_grid_container,
                ft.Divider(color=T["line"]),
                ft.Text("💡 İpucu: Cihazınızın tarihi farklıysa takvimden bugünün gününe dokunarak uygulamayı anında senkronize edebilirsiniz.", size=11, color=TEXT_MUTED),
            ], tight=True, spacing=8),
            width=340,
        ),
        actions=[
            TextButton("Tarih Seçici", on_click=lambda e: (setattr(app_date_picker, "value", get_active_date()), show_popup(app_date_picker))),
            Button("Kapat", bgcolor=PRIMARY, color="white", on_click=lambda e: close_popup(calendar_dialog)),
        ]
    )

    # 8. ÖZEL YATIRIM VARLIKLARI PORTFÖYÜ (FON, HİSSE SENEDİ, KRİPTO, DÖVİZ, ALTIN/GÜMÜŞ, GAYRİMENKUL VB. - FİYAT TAKİPSİZ, SADECE MİKTAR/ADET)
    INVESTMENT_CATEGORIES = [
        ("Hisse Senedi", "📈 Hisse Senedi", "#38BDF8", "Lot / Adet"),
        ("Yatırım Fonu", "📊 Yatırım Fonu (TEFAS / BES)", "#818CF8", "Pay / Adet"),
        ("Değerli Maden (Altın/Gümüş)", "🪙 Değerli Maden (Altın / Gümüş)", "#F59E0B", "Gram"),
        ("Kripto Varlık", "₿ Kripto Varlık", "#F97316", "Adet / Coin"),
        ("Döviz / Eurobond", "💵 Döviz / Eurobond", "#10B981", "Birim / Adet"),
        ("Gayrimenkul / Arsa", "🏠 Gayrimenkul / Arsa", "#EC4899", "Adet / m²"),
        ("Diğer Yatırım", "💎 Diğer Yatırım Varlığı", "#94A3B8", "Adet"),
    ]

    active_inv_edit = {"id": None}
    inv_name_input = ft.TextField(
        label="Varlık Adı (Örn: THYAO Hisse, Eurobond, Gram Altın, BTC)",
        hint_text="Örn: THYAO Hisse, TCD Fon, Gram Altın, 100$ Döviz",
        border_radius=10
    )
    inv_category_dropdown = ft.Dropdown(
        label="Yatırım Kategorisi",
        border_radius=10,
        value="Hisse Senedi",
        options=[Option(k, lbl) for k, lbl, _, _ in INVESTMENT_CATEGORIES]
    )
    inv_quantity_input = ft.TextField(
        label="Miktar / Adet",
        hint_text="Örn: 150, 15.5, 0.25",
        keyboard_type=ft.KeyboardType.NUMBER,
        border_radius=10,
        expand=True
    )
    inv_unit_input = ft.TextField(
        label="Birim (Adet, Lot, Gram, Pay vb.)",
        hint_text="Örn: Lot, Adet, Gram, Pay, USD",
        value="Lot / Adet",
        border_radius=10,
        width=145
    )

    def _on_inv_cat_change(e):
        chosen = inv_category_dropdown.value
        for k, _, _, default_unit in INVESTMENT_CATEGORIES:
            if k == chosen:
                if not active_inv_edit["id"]:
                    inv_unit_input.value = default_unit
                    try:
                        inv_unit_input.update()
                    except Exception:
                        pass
                break

    inv_category_dropdown.on_change = _on_inv_cat_change

    def open_investment_asset_dialog(edit_item=None, preset_cat=None):
        if edit_item and isinstance(edit_item, dict):
            active_inv_edit["id"] = edit_item.get("id")
            inv_name_input.value = str(edit_item.get("name") or "")
            inv_category_dropdown.value = str(edit_item.get("category") or "Hisse Senedi")
            q_v = float(edit_item.get("quantity") or 0.0)
            inv_quantity_input.value = str(int(q_v)) if q_v == int(q_v) else str(q_v).rstrip("0").rstrip(".")
            inv_unit_input.value = str(edit_item.get("unit") or "Adet")
            inv_asset_dialog.title = ft.Row([
                ft.Icon(Icons.EDIT, color=T["info"], size=22),
                ft.Text("Yatırım Varlığını Düzenle", size=15.5, weight=ft.FontWeight.BOLD, color=T["text"])
            ], spacing=8)
        else:
            active_inv_edit["id"] = None
            inv_name_input.value = ""
            cat_val = preset_cat if preset_cat else "Hisse Senedi"
            inv_category_dropdown.value = cat_val
            inv_quantity_input.value = ""
            default_u = "Lot / Adet"
            for k, _, _, du in INVESTMENT_CATEGORIES:
                if k == cat_val:
                    default_u = du
                    break
            inv_unit_input.value = default_u
            inv_asset_dialog.title = ft.Row([
                ft.Icon(Icons.ADD_CHART, color=ACCENT, size=22),
                ft.Text("Yeni Yatırım Varlığı Ekle", size=15.5, weight=ft.FontWeight.BOLD, color=T["text"])
            ], spacing=8)
        show_popup(inv_asset_dialog)

    def open_metals_dialog(e=None):
        open_investment_asset_dialog(preset_cat="Değerli Maden (Altın/Gümüş)")

    def apply_quick_asset_preset(p_name, p_cat, p_unit):
        inv_name_input.value = p_name
        inv_category_dropdown.value = p_cat
        inv_unit_input.value = p_unit
        page.update()

    def save_investment_asset_submit(e):
        name_val = (inv_name_input.value or "").strip()
        if not name_val:
            notify("Lütfen varlığın adını yazın (Örn: THYAO Hisse, Eurobond, Gram Altın)!", DANGER)
            return
        cat_val = (inv_category_dropdown.value or "Diğer Yatırım").strip()
        unit_val = (inv_unit_input.value or "Adet").strip() or "Adet"
        try:
            qty_val = float((inv_quantity_input.value or "0").replace(",", ".").strip())
        except Exception:
            notify("Lütfen geçerli bir miktar / adet girin!", DANGER)
            return
        if qty_val <= 0:
            notify("Miktar / adet 0'dan büyük olmalıdır!", DANGER)
            return

        now_str = get_active_date().strftime("%Y-%m-%d")
        conn = get_db()
        cur = conn.cursor()
        if active_inv_edit["id"]:
            cur.execute(
                "UPDATE custom_investments SET name = ?, category = ?, quantity = ?, unit = ?, updated_at = ? WHERE id = ?",
                (name_val, cat_val, qty_val, unit_val, now_str, active_inv_edit["id"])
            )
            msg = f"'{name_val}' güncellendi: {format_asset_quantity(qty_val, unit_val, True)} 📈"
        else:
            # Aynı isim ve kategoride varlık varsa üzerine ekleyebilir veya yeni satır açabiliriz; kullanıcı güncellemeyi kolay yapsın diye kontrol edelim
            cur.execute("SELECT id, quantity FROM custom_investments WHERE LOWER(name) = LOWER(?) AND category = ?", (name_val, cat_val))
            existing = cur.fetchone()
            if existing:
                new_total_q = float(existing["quantity"] or 0.0) + qty_val
                cur.execute(
                    "UPDATE custom_investments SET quantity = ?, unit = ?, updated_at = ? WHERE id = ?",
                    (new_total_q, unit_val, now_str, existing["id"])
                )
                msg = f"'{name_val}' miktarına eklendi! Yeni toplam: {format_asset_quantity(new_total_q, unit_val, True)} 📈"
            else:
                cur.execute(
                    "INSERT INTO custom_investments (name, category, quantity, unit, updated_at) VALUES (?, ?, ?, ?, ?)",
                    (name_val, cat_val, qty_val, unit_val, now_str)
                )
                msg = f"'{name_val}' ({cat_val}) portföye eklendi: {format_asset_quantity(qty_val, unit_val, True)} 📈"
        conn.commit()
        conn.close()
        close_popup(inv_asset_dialog)
        notify(msg, ACCENT)
        render_current_view()
        page.update()

    inv_asset_dialog = ft.AlertDialog(
        title=ft.Row([
            ft.Icon(Icons.ADD_CHART, color=ACCENT, size=24),
            ft.Text("Yatırım Varlığı Ekle / Düzenle", size=15.5, weight=ft.FontWeight.BOLD, color=T["text"])
        ], spacing=8),
        content=ft.Container(
            content=ft.Column([
                ft.Text(
                    "İstediğiniz yatırım türünü (Fon, Hisse Senedi, Kripto, Döviz, Eurobond, Altın/Gümüş, Gayrimenkul vb.) kendi adı, kategorisi ve miktar/adetiyle ekleyin. Fiyat takibi yapılmaz, doğrudan girdiğiniz miktar listelenir:",
                    size=11.5,
                    color=TEXT_MUTED
                ),
                ft.Row([
                    TextButton("📈 THYAO", on_click=lambda e: apply_quick_asset_preset("THYAO Hisse", "Hisse Senedi", "Lot")),
                    TextButton("📊 Fon", on_click=lambda e: apply_quick_asset_preset("Yatırım Fonu", "Yatırım Fonu", "Pay")),
                    TextButton("🪙 Altın", on_click=lambda e: apply_quick_asset_preset("Gram Altın", "Değerli Maden (Altın/Gümüş)", "Gram")),
                    TextButton("💵 Eurobond", on_click=lambda e: apply_quick_asset_preset("Eurobond", "Döviz / Eurobond", "Adet")),
                ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                inv_name_input,
                inv_category_dropdown,
                ft.Row([
                    inv_quantity_input,
                    inv_unit_input,
                ], spacing=8),
            ], tight=True, spacing=10, scroll=ft.ScrollMode.AUTO),
            width=365,
        ),
        actions=[
            TextButton("İptal", on_click=lambda e: close_popup(inv_asset_dialog)),
            Button("Kaydet", bgcolor=ACCENT, color="white", on_click=save_investment_asset_submit),
        ]
    )

    # 9. AYRI YATIRIM HAVUZU (ANA BÜTÇEDEN YATIRIM BÜTÇESİNE AKTARIM / GERİ ÇEKİM)
    inv_pool_mode = {"direction": "to_pool"}  # 'to_pool' (Ana Bakiyeden Havuza) veya 'to_cash' (Havuzdan Ana Bakiyeye)
    inv_pool_source_dropdown = ft.Dropdown(label="Ana Nakit / Banka Hesabı Seçin", border_radius=10)
    inv_pool_amount_input = ft.TextField(label="Aktarılacak Tutar (₺)", hint_text="Örn: 2500", keyboard_type=ft.KeyboardType.NUMBER, border_radius=10)
    inv_pool_info_label = ft.Text("", size=11.5, color=ACCENT)

    def open_investment_pool_dialog(direction="to_pool"):
        inv_pool_mode["direction"] = direction
        conn = get_db()
        cur = conn.cursor()
        cur.execute("SELECT id, name, type, balance FROM accounts WHERE type IN ('Nakit', 'Banka') ORDER BY id ASC")
        liq_accs = cur.fetchall()
        conn.close()

        if not liq_accs:
            notify("Önce en az bir Nakit veya Banka hesabı eklemelisiniz!", DANGER)
            return

        inv_pool_source_dropdown.options = [
            Option(str(a["id"]), f"{a['name']} ({a['type']} • {format_tl(a['balance'])})")
            for a in liq_accs
        ]
        inv_pool_source_dropdown.value = str(liq_accs[0]["id"])
        inv_pool_amount_input.value = ""
        current_pool = get_investment_pool_balance()

        if direction == "to_pool":
            inv_pool_dialog.title = ft.Row([
                ft.Icon(Icons.TRENDING_UP, color=ACCENT, size=22),
                ft.Text("Yatırım Havuzuna Bütçe Ayır", size=15.5, weight=ft.FontWeight.BOLD, color=T["text"])
            ], spacing=8)
            inv_pool_source_dropdown.label = "Tutarın Düşüleceği Ana Nakit/Banka Hesabı"
            inv_pool_info_label.value = f"💼 Mevcut Yatırım Havuzu: {format_tl(current_pool)}\nSeçtiğiniz hesaptan düşülen tutar ana harcama bütçenizden ayrılarak Yatırım Havuzuna aktarılır."
        else:
            inv_pool_dialog.title = ft.Row([
                ft.Icon(Icons.SWAP_HORIZ, color=WARNING, size=22),
                ft.Text("Yatırım Havuzundan Nakde Aktar", size=15.5, weight=ft.FontWeight.BOLD, color=T["text"])
            ], spacing=8)
            inv_pool_source_dropdown.label = "Tutarın Ekleneceği Ana Nakit/Banka Hesabı"
            inv_pool_info_label.value = f"💼 Mevcut Yatırım Havuzu: {format_tl(current_pool)}\nYatırım havuzundaki tutarı tekrar ana harcama hesabınıza geri aktarabilirsiniz."

        show_popup(inv_pool_dialog)

    def submit_investment_pool_transfer(e):
        if not inv_pool_source_dropdown.value:
            notify("Lütfen bir Nakit/Banka hesabı seçin!", DANGER)
            return
        try:
            amt = float((inv_pool_amount_input.value or "0").replace(",", ".").strip())
        except Exception:
            notify("Lütfen geçerli bir tutar girin!", DANGER)
            return
        if amt <= 0:
            notify("Aktarılacak tutar 0'dan büyük olmalıdır!", DANGER)
            return

        acc_id = int(inv_pool_source_dropdown.value)
        conn = get_db()
        cur = conn.cursor()
        cur.execute("SELECT id, name, balance FROM accounts WHERE id = ?", (acc_id,))
        acc = cur.fetchone()
        if not acc:
            conn.close()
            notify("Hesap bulunamadı!", DANGER)
            return

        current_pool = get_investment_pool_balance()
        today_str = get_active_date().strftime("%Y-%m-%d")

        if inv_pool_mode["direction"] == "to_pool":
            if amt > float(acc["balance"] or 0.0):
                conn.close()
                notify(f"Yetersiz bakiye! '{acc['name']}' hesabında {format_tl(acc['balance'])} bulunuyor.", DANGER)
                return
            cur.execute("UPDATE accounts SET balance = balance - ? WHERE id = ?", (amt, acc_id))
            new_pool = current_pool + amt
            cur.execute("INSERT OR REPLACE INTO app_settings (key, value) VALUES ('investment_pool_balance', ?)", (str(new_pool),))
            cur.execute("""
                INSERT INTO transactions (
                    account_id, title, amount, category, date, type,
                    total_installments, installment_index, is_shared, my_share, receivable_amount
                ) VALUES (?, ?, ?, 'Yatırım Havuzu Aktarımı', ?, 'Gider', 1, 1, 0, ?, 0.0)
            """, (acc_id, f"💼 Yatırım Havuzuna Aktarım ({acc['name']})", amt, today_str, amt))
            conn.commit()
            conn.close()
            close_popup(inv_pool_dialog)
            notify(f"{format_tl(amt)} ana bütçeden düşülerek 'Yatırım İçin Ayrılan Bütçe' havuzuna aktarıldı! 💼", ACCENT)
        else:
            if amt > current_pool:
                conn.close()
                notify(f"Yatırım havuzunda yalnızca {format_tl(current_pool)} bulunuyor!", DANGER)
                return
            cur.execute("UPDATE accounts SET balance = balance + ? WHERE id = ?", (amt, acc_id))
            new_pool = max(0.0, current_pool - amt)
            cur.execute("INSERT OR REPLACE INTO app_settings (key, value) VALUES ('investment_pool_balance', ?)", (str(new_pool),))
            cur.execute("""
                INSERT INTO transactions (
                    account_id, title, amount, category, date, type,
                    total_installments, installment_index, is_shared, my_share, receivable_amount
                ) VALUES (?, ?, ?, 'Yatırım Havuzu Aktarımı', ?, 'Gelir', 1, 1, 0, ?, 0.0)
            """, (acc_id, f"💼 Yatırım Havuzundan İade ({acc['name']})", amt, today_str, amt))
            conn.commit()
            conn.close()
            close_popup(inv_pool_dialog)
            notify(f"{format_tl(amt)} Yatırım Havuzundan '{acc['name']}' hesabına geri aktarıldı! 💰", ACCENT)

        render_current_view()
        page.update()

    inv_pool_dialog = ft.AlertDialog(
        title=ft.Text("💼 Yatırım Havuzu Transferi", weight=ft.FontWeight.BOLD),
        content=ft.Container(
            content=ft.Column([
                inv_pool_info_label,
                inv_pool_source_dropdown,
                inv_pool_amount_input,
            ], tight=True, spacing=10),
            width=350,
        ),
        actions=[
            TextButton("İptal", on_click=lambda e: close_popup(inv_pool_dialog)),
            Button("Transferi Onayla", bgcolor=PRIMARY, color="white", on_click=submit_investment_pool_transfer),
        ]
    )

    # 10. GİZLİLİK MODU (MASKELEME ANAHTARI)
    def toggle_privacy_mode(e=None):
        new_masked = not PRIVACY_STATE.get("masked", False)
        set_privacy_state(new_masked)
        render_current_view()
        notify(
            "🔒 Gizlilik Modu Aktif: Tüm bakiye, varlık ve işlem tutarları gizlendi (****)." if new_masked
            else "👁️ Gizlilik Modu Kapatıldı: Tüm tutarlar görünür.",
            ACCENT if not new_masked else "#6366F1"
        )
        page.update()

    # ==========================================
    # 10B. KOYU / AÇIK TEMA DEĞİŞTİRME (tek tık; seçim SQLite'ta saklanır, uygulama aynı temayla açılır)
    # ==========================================
    # ==========================================
    # 10A. 🎄 YILBAŞI TEMASI SÜSLERİ: kar yağışı, açılış ekranı, Panel bandı
    # ==========================================
    _snow_state = SNOW_STATE
    snow_layer = ft.Stack([], expand=True)
    snow_host = ft.TransparentPointer(content=snow_layer, expand=True)

    def _stop_snow():
        _snow_state["gen"] += 1
        snow_layer.controls.clear()
        try:
            snow_layer.update()
        except Exception:
            pass

    async def _snow_loop(my_gen):
        import asyncio, random, time as _t
        W = float(getattr(page, "width", None) or 420)
        H = float(getattr(page, "height", None) or 860)
        n = 14 if _is_mobile_platform() else 18
        flakes = []
        for _ in range(n):
            sz = random.uniform(9, 17)
            flakes.append(ft.Container(
                content=ft.Icon(Icons.AC_UNIT, size=sz, color="#7FA7D9" if IS_LIGHT else "#FFFFFF"),
                left=random.uniform(0, W - 20), top=random.uniform(-H, -20),
                opacity=random.uniform(0.35, 0.8),
                # Konum animasyonu baştan tanımlı olmalı; sonradan eklenirse Flutter animasyon yapmaz
                animate_position=ft.Animation(1),
            ))
        snow_layer.controls = flakes
        snow_layer.width = W
        snow_layer.height = H
        try:
            snow_layer.update()
        except Exception:
            return
        next_at = [_t.time() + random.uniform(0, 5) for _ in flakes]
        while _snow_state["gen"] == my_gen:
            now = _t.time()
            due = [i for i, t in enumerate(next_at) if now >= t]
            if due:
                for i in due:
                    f = flakes[i]
                    f.animate_position = ft.Animation(1)
                    f.top = -24
                    f.left = random.uniform(0, W - 20)
                try:
                    snow_layer.update()
                except Exception:
                    return
                await asyncio.sleep(0.06)
                for i in due:
                    f = flakes[i]
                    dur = random.randint(7000, 13000)
                    f.animate_position = ft.Animation(dur, ft.AnimationCurve.LINEAR)
                    f.top = H + 30
                    f.left = max(0, min(W - 20, f.left + random.uniform(-60, 60)))
                    next_at[i] = now + dur / 1000.0 + random.uniform(0.2, 2.5)
                try:
                    snow_layer.update()
                except Exception:
                    return
            await asyncio.sleep(0.5)

    def _start_snow():
        if not IS_NEWYEAR or not hasattr(page, "run_task"):
            return
        if snow_host not in page.overlay:
            page.overlay.append(snow_host)
        _snow_state["gen"] += 1
        page.run_task(_snow_loop, _snow_state["gen"])

    def _newyear_texts():
        today = datetime.date.today()
        if today.month == 12:
            days = (datetime.date(today.year + 1, 1, 1) - today).days
            title = "🎆 Bu gece yılbaşı!" if days <= 1 else f"🎄 {today.year + 1}'ye {days} gün kaldı"
            return title, today.year + 1
        if today.month == 1 and today.day <= 15:
            return f"🎉 Mutlu Yıllar {today.year}!", today.year
        return "🎄 Yılbaşı Teması", today.year + 1

    def build_newyear_banner():
        if not IS_NEWYEAR:
            return []
        title, yr = _newyear_texts()
        return [ft.Container(
            content=ft.Row([
                ft.Text("🎄", size=30),
                ft.Column([
                    ft.Text(title, size=14.5, weight=ft.FontWeight.BOLD, color="#9A3412" if IS_LIGHT else "#F3C969"),
                    ft.Text(f"Yeni yıla planla gir: {yr} için bir birikim hedefi oluştur, yılbaşı harcamalarını takip et.",
                            size=10.5, color="#1F2937" if IS_LIGHT else "#E6DCC4"),
                ], spacing=1, expand=True, tight=True),
                Button(f"🎯 {yr} Hedefi", bgcolor=PRIMARY, color="white",
                       on_click=lambda e: show_popup(add_goal_dialog)),
            ], spacing=10),
            padding=pad.symmetric(horizontal=12, vertical=10),
            border_radius=14,
            gradient=ft.LinearGradient(begin=ft.Alignment(-1, -1), end=ft.Alignment(1, 1),
                                       colors=(["#DCFCE7", "#FFFBEB", "#FEE2E2"] if IS_LIGHT
                                               else ["#1F4D3A", "#1C2541", "#6D1E2C"])),
            border=border.all(1, "#D4A017" if IS_LIGHT else "#F3C969"),
        )]

    def _show_newyear_splash():
        if not IS_NEWYEAR or _APP_RESTORE.get("splash_shown") or not hasattr(page, "run_task"):
            return
        _APP_RESTORE["splash_shown"] = True
        import base64 as _b64
        title, yr = _newyear_texts()
        try:
            logo = ft.Image(src=_b64.b64decode(ICON_YILBASI_B64), width=150, height=150, border_radius=34)
        except Exception:
            logo = ft.Text("🎄", size=80)
        splash = ft.Container(
            expand=True,
            gradient=ft.RadialGradient(center=ft.Alignment(0, -0.2), radius=1.1, colors=(["#FFFFFF", "#F4F6F9", "#E2E8F0"] if IS_LIGHT else ["#24335C", "#1C2541", "#0B132B"])),
            alignment=ft.Alignment(0, 0),
            opacity=1,
            animate_opacity=ft.Animation(650, ft.AnimationCurve.EASE_OUT),
            content=ft.Column([
                logo,
                ft.Text("FinansKoç", size=30, weight=ft.FontWeight.BOLD, color=GOLD),
                ft.Text(title, size=16, color=T["text"], weight=ft.FontWeight.W_600),
                ft.Text(f"{yr} bütçen hazır ✨", size=12, color=TEXT_MUTED),
            ], horizontal_alignment=ft.CrossAxisAlignment.CENTER, alignment=ft.MainAxisAlignment.CENTER,
               spacing=10, tight=True),
        )
        page.overlay.append(splash)
        try:
            page.update()
        except Exception:
            pass

        async def _hide():
            import asyncio
            await asyncio.sleep(1.9)
            splash.opacity = 0
            try:
                splash.update()
            except Exception:
                pass
            await asyncio.sleep(0.75)
            try:
                page.overlay.remove(splash)
                page.update()
            except Exception:
                pass
        page.run_task(_hide)

    _bot_pending = {"action": None}

    def next_theme_mode():
        cur_mode = THEME_STATE["mode"] if THEME_STATE["mode"] in THEME_ORDER else "dark"
        return THEME_ORDER[(THEME_ORDER.index(cur_mode) + 1) % len(THEME_ORDER)]

    def toggle_theme(e=None, target=None):
        _snow_state["gen"] += 1  # eski kar animasyonunu durdur
        _snow_state["gen_tw"] += 1
        set_theme_mode(target if target in THEME_ORDER else next_theme_mode())
        _APP_RESTORE["tab"] = current_tab_index
        try:
            stack = getattr(getattr(page, "_dialogs", None), "controls", None)
            if stack is not None:
                for d in list(stack):
                    try:
                        d.open = False
                    except Exception:
                        pass
                stack.clear()
        except Exception:
            pass
        try:
            page.overlay.clear()
        except Exception:
            pass
        page.controls.clear()
        page.navigation_bar = None
        page.floating_action_button = None
        try:
            page.update()
        except Exception:
            pass
        main(page)
        try:
            page.update()
        except Exception:
            pass

    def theme_toggle_button():
        _nxt = next_theme_mode()
        return ft.IconButton(
            icon={"dark": Icons.DARK_MODE, "light": Icons.LIGHT_MODE}[_nxt],
            icon_color=GOLD,
            tooltip=f"Koyu / Açık Tema Değiştir • Sıradaki: {THEME_NAMES[_nxt]}",
            on_click=toggle_theme,
        )

    # ==========================================
    # 10C. ÖZELLİKLER MENÜSÜ: Aranan her özelliğe tek dokunuşla ulaşım
    # ==========================================
    def go_to_tab(idx: int):
        nonlocal current_tab_index
        current_tab_index = idx
        try:
            page.navigation_bar.selected_index = idx
        except Exception:
            pass
        render_current_view()
        page.update()

    def _menu_action(fn):
        def _h(e=None):
            close_popup(feature_menu_dialog, reset=False)
            fn()
        return _h

    def _menu_item(icon, color, title, subtitle, fn):
        return ft.Container(
            content=ft.Row([
                ft.Container(content=ft.Icon(icon, color=color, size=20), width=36, height=36,
                             border_radius=10, bgcolor=T["bg"], alignment=ft.Alignment(0, 0)),
                ft.Column([
                    ft.Text(title, size=13, weight=ft.FontWeight.BOLD, color=T["text"]),
                    ft.Text(subtitle, size=10.5, color=TEXT_MUTED),
                ], spacing=1, expand=True, tight=True),
                ft.Icon(Icons.CHEVRON_RIGHT, color=TEXT_MUTED, size=18),
            ], spacing=10),
            padding=pad.symmetric(horizontal=10, vertical=8),
            border_radius=12,
            bgcolor=T["card"],
            border=border.all(1, T["line"]),
            on_click=_menu_action(fn),
        )

    def _menu_section(title):
        return ft.Text(title, size=11, weight=ft.FontWeight.BOLD, color=ACCENT)

    def open_receipt_scan_from_menu():
        refresh_account_dropdown()
        show_popup(add_transaction_dialog)
        open_real_camera_and_scan()

    def open_feature_menu(e=None):
        show_popup(feature_menu_dialog)

    feature_menu_dialog = ft.AlertDialog(
        title=ft.Row([ft.Icon(Icons.APPS, color=ACCENT, size=22),
                      ft.Text(("🎄 " if IS_NEWYEAR else "") + "Tüm Özellikler", size=16, weight=ft.FontWeight.BOLD, color=T["text"])], spacing=8),
        content=ft.Container(width=360, height=470, content=ft.Column([
            _menu_section("PARA & HESAPLAR"),
            _menu_item(Icons.ACCOUNT_BALANCE_WALLET, ACCENT, "Bakiye & Hesaplar", "Nakit / banka bakiyeleri • Panel", lambda: go_to_tab(0)),
            _menu_item(Icons.SPEED, WARNING, "Günlük Harcama Limiti", "Bugün güvenle harcayabileceğin tutar • Panel", lambda: go_to_tab(0)),
            _menu_item(Icons.CREDIT_CARD, DANGER, "Kredi Kartları", "Limit, dönem borcu, hesap kesim & son ödeme • Panel", lambda: go_to_tab(0)),
            _menu_item(Icons.RECEIPT_LONG, PRIMARY, "İşlemler & Taksitler", "Gelir / gider geçmişi • İşlemler", lambda: go_to_tab(1)),
            _menu_section("OTOMATİK & BİRİKİM"),
            _menu_item(Icons.CALENDAR_MONTH, T["info"], "Otomatik Abonelikler", "Aylık otomatik ödemeler • Abonelik", lambda: go_to_tab(2)),
            _menu_item(Icons.HANDSHAKE, T["indigo"], "Ortak Harcama / Bölüşüm", "Arkadaşlarla hesap bölüşme • Bölüşüm", lambda: go_to_tab(3)),
            _menu_item(Icons.SAVINGS, GOLD, "Yatırım Havuzu & Varlıklar", "Nakit ↔ havuz, altın, döviz, hisse, özel varlık • Birikim", lambda: go_to_tab(4)),
            _menu_item(Icons.CURRENCY_BITCOIN, "#F7931A", "Kripto Cüzdan Bağla / İzle", "Adresini gir, bakiye ve TL karşılığı gelsin • Birikim", lambda: (go_to_tab(4), open_add_crypto_dialog())),
            _menu_section("TARAMA & RAPOR"),
            _menu_item(Icons.CAMERA_ALT, ACCENT, "Fiş Okuma (Kamera / Galeri)", "Fişi çek veya seç, tutar otomatik dolsun", open_receipt_scan_from_menu),
            _menu_item(Icons.PICTURE_AS_PDF, DANGER, "PDF Ekstre / Hesap Dökümü", "Banka ekstresini toplu işle", open_statement_analyzer_dialog),
            _menu_item(Icons.PIE_CHART, PRIMARY, "Aylık Rapor", "Pasta grafik, geçen ayla kıyas, PDF / Excel", open_monthly_report_dialog),
            _menu_section("AYARLAR & ASİSTAN"),
            _menu_item(Icons.VISIBILITY_OFF if PRIVACY_STATE.get("masked") else Icons.VISIBILITY, WARNING,
                       "Gizlilik Modu (****)", "Tüm tutarları gizle / göster", toggle_privacy_mode),
            _menu_item(Icons.PALETTE, GOLD, f"Tema: {THEME_NAMES[THEME_STATE['mode']]} → {THEME_NAMES[next_theme_mode()]}",
                       ("🎄 15 Ocak'a kadar yılbaşı süsleriyle • " if IS_NEWYEAR else "") + "seçimin kaydedilir", toggle_theme),
            _menu_item(Icons.SMART_TOY, GOLD, "FinansKoç Asistan Botu", "Yazarak işlem ekle, sor, her menüye ulaş • Asistan", lambda: go_to_tab(5)),
        ], spacing=6, scroll=ft.ScrollMode.AUTO)),
        actions=[TextButton("Kapat", on_click=lambda e: close_popup(feature_menu_dialog, reset=False))],
    )

    def feature_menu_button():
        return ft.IconButton(icon=Icons.APPS, icon_color=ACCENT, tooltip="Tüm Özellikler Menüsü", on_click=open_feature_menu)

    # ==========================================
    # 11. FİNANSKOÇ ASİSTAN BOTU (ÇEVRİMDIŞI DOĞAL DİL KOMUT AYRIŞTIRICI / OFFLINE NLP ENGINE)
    # ==========================================
    ASSISTANT_WELCOME_TEXT = (
        "Merhaba! Ben **FinansKoç Asistan Botu** 🤖✨\n"
        "Menüler arasında gezmeden Türkçe doğal cümlelerle **tüm sekmelerdeki** işlemlerini benimle sohbet ederek yapabilirsin.\n\n"
        "💡 **Örnek Komutlar:**\n"
        "• *\"Bugün markete 450 TL harcadım\"* / *\"Maaştan 25.000 TL gelir ekle\"*\n"
        "• *\"Garanti kartıma 1.200 TL harcama yaz\"* / *\"Kart borcum ne kadar?\"*\n"
        "• *\"Her ayın 15'inde 200 TL Spotify aboneliği ekle\"*\n"
        "• *\"Ahmet ile 1.200 TL ortak yemek harcadık\"* / *\"Burak'tan 500 TL alacak ekle\"*\n"
        "• *\"50.000 TL Tatil birikim hedefi ekle\"* / *\"Tatil hedefine 2.500 TL birikim ekle\"*\n"
        "• *\"Ana hesaptan yatırıma 3.000 TL aktar\"* / *\"Portföyüme 5 gram altın ekle\"* / *\"2 adet THYAO hissesi ekle\"*\n"
        "• *\"Bugün ne kadar harcayabilirim?\"* / *\"Bakiyeleri gizle\"*"
    )

    def ensure_assistant_welcome():
        try:
            conn = get_db()
            cur = conn.cursor()
            cur.execute("SELECT COUNT(*) FROM assistant_messages")
            cnt = cur.fetchone()[0] or 0
            if cnt == 0:
                now_str = datetime.datetime.now().strftime("%H:%M")
                cur.execute(
                    "INSERT INTO assistant_messages (sender, message, created_at) VALUES ('bot', ?, ?)",
                    (ASSISTANT_WELCOME_TEXT, now_str)
                )
                conn.commit()
            conn.close()
        except Exception:
            pass

    ensure_assistant_welcome()

    def save_assistant_message(sender: str, msg_text: str):
        try:
            now_str = datetime.datetime.now().strftime("%H:%M")
            conn = get_db()
            cur = conn.cursor()
            cur.execute(
                "INSERT INTO assistant_messages (sender, message, created_at) VALUES (?, ?, ?)",
                (sender, msg_text, now_str)
            )
            conn.commit()
            conn.close()
        except Exception:
            pass

    def clear_assistant_history(e=None):
        try:
            conn = get_db()
            cur = conn.cursor()
            cur.execute("DELETE FROM assistant_messages")
            now_str = datetime.datetime.now().strftime("%H:%M")
            cur.execute(
                "INSERT INTO assistant_messages (sender, message, created_at) VALUES ('bot', ?, ?)",
                (ASSISTANT_WELCOME_TEXT, now_str)
            )
            conn.commit()
            conn.close()
            render_current_view()
            try:
                refresh_assistant_modal_messages()
            except Exception:
                pass
            notify("Sohbet geçmişi temizlendi! 🤖", GOLD)
            page.update()
        except Exception:
            pass

    def _tr_lower(s: str) -> str:
        return (s or "").replace("İ", "i").replace("I", "ı").replace("Ğ", "ğ").replace("Ü", "ü").replace("Ş", "ş").replace("Ö", "ö").replace("Ç", "ç").lower().strip()

    def _extract_amount_from_command(text_raw: str, remove_day_number: int = None):
        """Doğal dil cümlesindeki para veya miktar değerini (Örn: 25.000 TL, 1.200,50, 450, 5.5) güvenli şekilde çıkarır."""
        import re
        t = text_raw
        if remove_day_number is not None:
            t = re.sub(rf"(?:ayın|ayin|günü|gunu|her\s+ayın)\s*{remove_day_number}\s*['’]?[a-zğıöşü]*", " ", t, flags=re.IGNORECASE)

        # Önce yanında TL / ₺ / lira veya birim (gram, adet, lot, pay) olan sayıyı yakala
        m_curr = re.search(
            r"(\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:[.,]\d+)?)\s*(?:tl|₺|lira|türk\s*lirası|gram|gr|adet|lot|pay|coin|dolar|usd|euro|eur)\b",
            t,
            flags=re.IGNORECASE
        )
        raw_num = m_curr.group(1) if m_curr else None
        if not raw_num:
            all_nums = re.findall(r"\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:[.,]\d+)?", t)
            if all_nums:
                raw_num = all_nums[-1]
        if not raw_num:
            return None
        try:
            # Eğer "25.000" gibi binlik nokta içeriyorsa parse_turkish_amount ile, "5.5" gibi ondalık ise float ile çöz
            if "." in raw_num and "," not in raw_num:
                parts = raw_num.split(".")
                if len(parts) == 2 and len(parts[1]) != 3:
                    return abs(float(raw_num))
            return parse_turkish_amount(raw_num)
        except Exception:
            return None

    def process_assistant_nlp_command(user_text: str) -> str:
        """
        Çevrimdışı Doğal Dil Komut Ayrıştırıcı (Offline NLP / Intent Engine).
        İnternet veya harici API gerektirmeden Türkçe doğal cümleleri analiz eder,
        SQLite işlemlerini gerçekleştirir ve gizlilik moduna duyarlı özet mesajı döndürür.
        """
        import re
        raw = (user_text or "").strip()
        if not raw:
            return "Lütfen bir komut yazın. Örneğin: *'Bugün markete 450 TL harcadım'* veya *'Bugün ne kadar harcayabilirim?'*"

        low = _tr_lower(raw)
        today_dt = get_active_date()
        today_str = today_dt.strftime("%Y-%m-%d")

        try:
            # ----------------------------------------------------
            # INTENT 0: TEMA, ÖZELLİK MENÜSÜ VE EKRANLARA GİTME
            # ----------------------------------------------------
            if "kar yağışı" in low or "kar animasyon" in low or ("yılbaşı" in low and any(k in low for k in ["tema", "mod", "süs"])):
                if IS_NEWYEAR:
                    return "🎄 Yılbaşı süsleri (ışıklar, kar yağışı, açılış ekranı) **15 Ocak'a kadar** hem Koyu hem Açık temada otomatik açık; ayrıca seçmene gerek yok."
                return "🎄 Yılbaşı süsleri her yıl **1 Aralık – 15 Ocak** arasında Koyu ve Açık temada kendiliğinden açılır."
            if "tema" in low or "karanlık mod" in low or "aydınlık mod" in low:
                if any(k in low for k in ["açık", "aydınlık", "beyaz", "light"]):
                    target = "light"
                elif any(k in low for k in ["koyu", "karanlık", "siyah", "dark"]):
                    target = "dark"
                else:
                    target = next_theme_mode()
                if target == THEME_STATE["mode"]:
                    return f"🎨 Zaten **{THEME_NAMES[target]} Tema** kullanıyorsun."
                _bot_pending["action"] = ("theme", target)
                return f"🎨 **{THEME_NAMES[target]} Tema**ya geçiliyor... Seçimin kaydedildi, uygulama bir sonraki açılışta da bu temayla başlayacak."
            if any(k in low for k in ["menü", "menu", "özellikler", "neler yapabilirsin", "ne yapabilirsin"]):
                _bot_pending["action"] = ("menu", None)
                return "📋 **Tüm Özellikler** menüsü açılıyor: bakiye, günlük limit, kredi kartları, abonelikler, yatırım havuzu, fiş/PDF okuma, gizlilik ve tema tek listede."
            _nav = [
                (["panel", "ana sayfa", "ana ekran", "özet"], 0, "Panel"),
                (["işlemler", "geçmiş", "taksit"], 1, "İşlemler"),
                (["abonelikler", "abonelik ekran", "abonelik sekme"], 2, "Abonelik"),
                (["bölüşüm", "alacak ekran", "ortak harcama ekran"], 3, "Bölüşüm"),
                (["birikim", "yatırım havuzu ekran", "varlıklar", "portföy ekran"], 4, "Birikim"),
            ]
            if any(k in low for k in ["git", "aç", "göster", "geç"]) and not re.search(r"\d", low) and not any(k in low for k in ["ekle", "hedef", "harca", "aktar", "yaz", "kaydet", "gizli"]):
                for keys, idx, name in _nav:
                    if any(k in low for k in keys):
                        _bot_pending["action"] = ("tab", idx)
                        return f"➡️ **{name}** ekranına gidiliyor..."
                if any(k in low for k in ["fiş", "kamera"]):
                    _bot_pending["action"] = ("receipt", None)
                    return "📸 Fiş okuma açılıyor: fişi kamerayla çekebilir veya galeriden seçebilirsin."
                if any(k in low for k in ["ekstre", "pdf", "hesap dökümü"]):
                    _bot_pending["action"] = ("statement", None)
                    return "📄 PDF ekstre / hesap dökümü analizi açılıyor."
                if "rapor" in low:
                    _bot_pending["action"] = ("report", None)
                    return "📊 Aylık rapor açılıyor."

            # ----------------------------------------------------
            # INTENT 0B: KRİPTO CÜZDAN (izleme) — rakam içeren "0,5 BTC ekle" gibi komutlar portföy varlığına gider
            # ----------------------------------------------------
            if any(k in low for k in ["kripto", "bitcoin", "btc", "ethereum", "usdt", "coin", "cüzdan adres"]) and not re.search(r"\d", low):
                if any(k in low for k in ["bağla", "ekle", "adres"]):
                    _bot_pending["action"] = ("crypto_add", None)
                    return "🔗 **Kripto Cüzdan Bağla** penceresi açılıyor. Sadece herkese açık adresini gir; gizli anahtar veya kurtarma kelimeleri asla gerekmez."
                wallets = get_crypto_wallets()
                if not wallets:
                    _bot_pending["action"] = ("tab", 4)
                    return "🪙 Henüz bağlı bir kripto cüzdanın yok. **Birikim** ekranında '🔗 Cüzdan Bağla' ile herkese açık adresini ekleyebilirsin."
                if any(k in low for k in ["güncelle", "yenile", "tazele"]):
                    _bot_pending["action"] = ("crypto_refresh", None)
                    return f"🔄 {len(wallets)} kripto cüzdanın güncelleniyor..."
                total = sum(float(w.get("total_try") or 0) for w in wallets)
                lines = [f"🪙 **Kripto Cüzdanların** (toplam **{format_tl(total)}**):"]
                for w in wallets:
                    hs = [h for h in (w.get("holdings") or []) if (h.get("amount") or 0) > 0]
                    parts = ", ".join(format_crypto_amount(h["amount"], h["symbol"]) for h in hs[:4]) or "bakiye yok"
                    lines.append(f"• {w['label']}: {format_tl(w.get('total_try') or 0)} ({parts})")
                last = [w.get("updated_at") for w in wallets if w.get("updated_at")]
                if last:
                    lines.append(f"_Son güncelleme: {last[-1]} • 'kripto güncelle' yazarak yenileyebilirsin._")
                return "\n".join(lines)

            # ----------------------------------------------------
            # INTENT 1: GİZLİLİK MODU (AÇ / KAPAT / MASKELE)
            # ----------------------------------------------------
            if any(k in low for k in ["gizlilik", "bakiyeleri gizle", "tutarları gizle", "bakiyeyi gizle", "maskele", "bakiyeleri göster", "tutarları göster", "gizliliği"]):
                if any(k in low for k in ["kapat", "açık", "göster", "devre dışı", "iptal", "kaldır"]) and "gizlilik modunu aç" not in low:
                    set_privacy_state(False)
                    metrics = calculate_coach_metrics()
                    return (
                        f"👁️ **Gizlilik Modu Kapatıldı!**\n"
                        f"Tüm bakiye, varlık ve işlem tutarları artık görünür durumda.\n"
                        f"• Güncel Nakit & Banka Bakiyesi: **{format_tl(metrics['liquid_assets'])}**\n"
                        f"• Günlük Güvenli Harcama Limiti: **{format_tl(metrics['daily_safe_limit'])}**"
                    )
                elif any(k in low for k in ["aç", "gizle", "aktif", "maskele"]):
                    set_privacy_state(True)
                    return (
                        "🔒 **Gizlilik Modu Aktif Edildi!**\n"
                        "Tüm bakiye, varlık, yatırım ve sohbet içi işlem tutarları yıldız (**`**** ₺`**) ile maskelendi.\n"
                        "Tekrar görünür yapmak için *'Gizlilik modunu kapat'* veya *'Bakiyeleri göster'* yazabilirsin."
                    )
                else:
                    new_m = not PRIVACY_STATE.get("masked", False)
                    set_privacy_state(new_m)
                    return (
                        "🔒 **Gizlilik Modu Aktif Edildi!** Tüm tutarlar **`****`** olarak gizlendi."
                        if new_m else
                        "👁️ **Gizlilik Modu Kapatıldı!** Tüm tutarlar tekrar görünür."
                    )

            # ----------------------------------------------------
            # INTENT 2: ABONELİK YÖNETİMİ (Örn: "Her ayın 15'inde 200 TL Spotify aboneliği ekle")
            # ----------------------------------------------------
            if any(k in low for k in ["abonelik", "aboneliği", "aboneligi", "her ayın", "her ayin"]):
                if any(q in low for q in ["ne kadar", "kaç", "listele", "neler", "toplam"]) and not any(a in low for a in ["ekle", "yaz", "kaydet", "oluştur"]):
                    conn = get_db()
                    cur = conn.cursor()
                    cur.execute("SELECT name, amount, billing_day FROM subscriptions ORDER BY billing_day ASC")
                    subs = cur.fetchall()
                    conn.close()
                    if not subs:
                        return "📅 Henüz kayıtlı bir aboneliğin bulunmuyor. Eklemek için: *\"Her ayın 15'inde 200 TL Spotify aboneliği ekle\"* yazabilirsin."
                    tot_s = sum(float(s["amount"] or 0.0) for s in subs)
                    lines = [f"• **{s['name']}**: {format_tl(s['amount'])} *(Her ayın {s['billing_day']}'i)*" for s in subs]
                    return f"📅 **Kayıtlı Otomatik Aboneliklerin ({len(subs)} Adet):**\n" + "\n".join(lines) + f"\n\n💳 Aylık Toplam Abonelik Yükü: **{format_tl(tot_s)}**"

                # Gün numarasını yakala (Örn: "ayın 15'inde", "15'inde", "günü 15")
                day_match = re.search(r"(?:ayın|ayin|günü|gunu)\s*(\d{1,2})\b|(\d{1,2})\s*['’]?(?:inde|ında|unde|ünde|de|da|te|ta)\b", low)
                billing_day = today_dt.day
                if day_match:
                    d_str = day_match.group(1) or day_match.group(2)
                    billing_day = max(1, min(31, int(d_str)))

                amt = _extract_amount_from_command(raw, remove_day_number=billing_day)
                if not amt or amt <= 0:
                    return "⚠️ Abonelik tutarını anlayamadım. Örnek: *\"Her ayın 15'inde 200 TL Spotify aboneliği ekle\"*"

                # Abonelik adını temizleyerek çıkar
                cleaned = raw
                cleaned = re.sub(r"(?:her\s*)?(?:ayın|ayin|günü|gunu)?\s*\d{1,2}\s*['’]?(?:inde|ında|unde|ünde|de|da|te|ta)?", " ", cleaned, flags=re.IGNORECASE)
                cleaned = re.sub(r"(\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:[.,]\d+)?)\s*(?:tl|₺|lira|türk\s*lirası)?", " ", cleaned, flags=re.IGNORECASE)
                cleaned = re.sub(r"\b(?:her|ay|ayın|ayin|aylık|aylik|abonelik|aboneliği|aboneligi|fatura|faturası|ekle|yaz|kaydet|tanımla|olustur|oluştur|tl|lira)\b", " ", cleaned, flags=re.IGNORECASE)
                sub_name = " ".join(cleaned.split()).strip().title()
                if not sub_name:
                    sub_name = "Düzenli Abonelik"

                sub_cat = guess_category_from_text(sub_name)
                if sub_cat == "Diğer":
                    sub_cat = "Faturalar & Abonelik"

                conn = get_db()
                cur = conn.cursor()
                cur.execute("SELECT id, name FROM accounts ORDER BY CASE WHEN type IN ('Banka', 'Nakit') THEN 0 ELSE 1 END, id ASC LIMIT 1")
                acc_row = cur.fetchone()
                acc_id = acc_row["id"] if acc_row else None
                acc_name = acc_row["name"] if acc_row else "Varsayılan Hesap"
                cur.execute(
                    "INSERT INTO subscriptions (name, amount, billing_day, category, account_id, last_paid_month) VALUES (?, ?, ?, ?, ?, '')",
                    (sub_name, amt, billing_day, sub_cat, acc_id)
                )
                conn.commit()
                conn.close()

                # Eğer ödeme günü bugün veya geçmişse otomatik ödemeyi hemen tetikle
                auto_paid = process_due_subscriptions(silent=True)
                metrics = calculate_coach_metrics()
                paid_note = f"\n⚡ Ödeme günü geldiği için bu ayki tutar **{acc_name}** hesabından otomatik düşüldü!" if auto_paid else f"\n📅 Her ayın **{billing_day}. günü** **{acc_name}** hesabından otomatik düşülecek."
                return (
                    f"✅ **Yeni Abonelik Eklendi!**\n"
                    f"• Abonelik: **{sub_name}** ({sub_cat})\n"
                    f"• Aylık Tutar: **{format_tl(amt)}** (Her ayın {billing_day}'i)"
                    f"{paid_note}\n"
                    f"• Güncel Nakit Bakiye: **{format_tl(metrics['liquid_assets'])}**\n"
                    f"• Güncel Günlük Harcama Limiti: **{format_tl(metrics['daily_safe_limit'])}**"
                )

            # ----------------------------------------------------
            # INTENT 3: YATIRIM HAVUZU AKTARIMI (Örn: "Ana hesaptan yatırıma 3.000 TL aktar")
            # ----------------------------------------------------
            if any(k in low for k in ["yatırıma", "yatirima", "yatırım havuzu", "yatirim havuzu", "havuza"]) and any(v in low for v in ["aktar", "ayır", "ayir", "gönder", "çek", "cek", "iade", "ekle"]):
                amt = _extract_amount_from_command(raw)
                if not amt or amt <= 0:
                    return "⚠️ Yatırım havuzuna aktarılacak tutarı anlayamadım. Örnek: *\"Ana hesaptan yatırıma 3.000 TL aktar\"*"

                is_withdraw = any(w in low for w in ["havuzdan", "yatırımdan nakde", "geri çek", "nakde çek", "iade"])
                conn = get_db()
                cur = conn.cursor()
                cur.execute("SELECT id, name, balance FROM accounts WHERE type IN ('Banka', 'Nakit') ORDER BY balance DESC, id ASC")
                liq_accs = cur.fetchall()
                if not liq_accs:
                    conn.close()
                    return "⚠️ İşlem yapılacak Nakit veya Banka hesabı bulunamadı! Önce bir nakit/banka hesabı eklemelisin."

                # Cümlede banka/hesap adı geçiyorsa onu seç, yoksa en yüksek bakiyeli nakit/banka hesabını seç
                target_acc = liq_accs[0]
                for a in liq_accs:
                    if _tr_lower(a["name"]) in low:
                        target_acc = a
                        break

                current_pool = get_investment_pool_balance()
                if not is_withdraw:
                    if amt > float(target_acc["balance"] or 0.0):
                        conn.close()
                        return f"⚠️ **Yetersiz Bakiye!** '{target_acc['name']}' hesabında **{format_tl(target_acc['balance'])}** bulunuyor (Aktarılmak istenen: {format_tl(amt)})."
                    cur.execute("UPDATE accounts SET balance = balance - ? WHERE id = ?", (amt, target_acc["id"]))
                    new_pool = current_pool + amt
                    cur.execute("INSERT OR REPLACE INTO app_settings (key, value) VALUES ('investment_pool_balance', ?)", (str(new_pool),))
                    cur.execute("""
                        INSERT INTO transactions (
                            account_id, title, amount, category, date, type,
                            total_installments, installment_index, is_shared, my_share, receivable_amount
                        ) VALUES (?, ?, ?, 'Yatırım Havuzu Aktarımı', ?, 'Gider', 1, 1, 0, ?, 0.0)
                    """, (target_acc["id"], f"💼 Yatırım Havuzuna Aktarım ({target_acc['name']})", amt, today_str, amt))
                    conn.commit()
                    conn.close()
                    metrics = calculate_coach_metrics()
                    return (
                        f"💼 **Yatırım Havuzuna Aktarım Tamamlandı!**\n"
                        f"• **{target_acc['name']}** hesabından **{format_tl(amt)}** düşülerek yatırım havuzuna ayrıldı.\n"
                        f"• Yeni Yatırım Havuzu Bakiyesi: **{format_tl(new_pool)}**\n"
                        f"• Kalan Toplam Nakit & Banka Bakiyesi: **{format_tl(metrics['liquid_assets'])}**\n"
                        f"• Yeni Günlük Harcama Limiti: **{format_tl(metrics['daily_safe_limit'])}**"
                    )
                else:
                    if amt > current_pool:
                        conn.close()
                        return f"⚠️ Yatırım havuzunda yalnızca **{format_tl(current_pool)}** bulunuyor!"
                    cur.execute("UPDATE accounts SET balance = balance + ? WHERE id = ?", (amt, target_acc["id"]))
                    new_pool = max(0.0, current_pool - amt)
                    cur.execute("INSERT OR REPLACE INTO app_settings (key, value) VALUES ('investment_pool_balance', ?)", (str(new_pool),))
                    cur.execute("""
                        INSERT INTO transactions (
                            account_id, title, amount, category, date, type,
                            total_installments, installment_index, is_shared, my_share, receivable_amount
                        ) VALUES (?, ?, ?, 'Yatırım Havuzu Aktarımı', ?, 'Gelir', 1, 1, 0, ?, 0.0)
                    """, (target_acc["id"], f"💼 Yatırım Havuzundan İade ({target_acc['name']})", amt, today_str, amt))
                    conn.commit()
                    conn.close()
                    metrics = calculate_coach_metrics()
                    return (
                        f"💰 **Yatırım Havuzundan Nakde Aktarıldı!**\n"
                        f"• Yatırım havuzundan **{format_tl(amt)}** çekilerek **{target_acc['name']}** hesabına eklendi.\n"
                        f"• Kalan Yatırım Havuzu: **{format_tl(new_pool)}**\n"
                        f"• Güncel Nakit & Banka Bakiyesi: **{format_tl(metrics['liquid_assets'])}**"
                    )

            # ----------------------------------------------------
            # INTENT 4: PORTFÖY / VARLIK EKLEME (Örn: "Portföyüme 5 gram altın ekle", "2 adet THYAO hissesi ekle")
            # ----------------------------------------------------
            is_asset_cmd = (
                any(k in low for k in ["portföy", "portfoy", "gram altın", "gram altin", "gram gümüş", "gram gumus", "hisse", "hissesi", "fonu", "eurobond", "kripto", "bitcoin", "btc", "eth", "lot"])
                and any(v in low for v in ["ekle", "yaz", "aldım", "aldim", "kaydet"])
                and not any(c in low for c in ["tl", "₺", "lira"])
            ) or ("portföy" in low and any(v in low for v in ["ekle", "yaz", "kaydet"]))

            if is_asset_cmd:
                qty = _extract_amount_from_command(raw)
                if not qty or qty <= 0:
                    return "⚠️ Eklenecek varlık miktarını/adetini anlayamadım. Örnek: *\"Portföyüme 5 gram altın ekle\"* veya *\"2 adet THYAO hissesi ekle\"*"

                # Kategori ve birim belirle
                cat_val = "Diğer Yatırım"
                unit_val = "Adet"
                if any(k in low for k in ["altın", "altin", "gümüş", "gumus", "maden", "çeyrek", "ons"]):
                    cat_val = "Değerli Maden (Altın/Gümüş)"
                    unit_val = "Gram" if "gram" in low or "gr" in low else "Adet"
                elif any(k in low for k in ["hisse", "hissesi", "lot", "bist"]):
                    cat_val = "Hisse Senedi"
                    unit_val = "Lot" if "lot" in low else "Adet"
                elif any(k in low for k in ["fon", "fonu", "tefas", "bes"]):
                    cat_val = "Yatırım Fonu"
                    unit_val = "Pay" if "pay" in low else "Adet"
                elif any(k in low for k in ["kripto", "bitcoin", "btc", "eth", "coin", "usdt", "solana"]):
                    cat_val = "Kripto Varlık"
                    unit_val = "Adet"
                elif any(k in low for k in ["döviz", "doviz", "dolar", "euro", "usd", "eur", "eurobond"]):
                    cat_val = "Döviz / Eurobond"
                    unit_val = "Adet"
                elif any(k in low for k in ["ev", "daire", "arsa", "gayrimenkul", "dükkan"]):
                    cat_val = "Gayrimenkul / Arsa"
                    unit_val = "Adet"

                # Varlık adını temizle
                cleaned_asset = raw
                cleaned_asset = re.sub(r"(\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:[.,]\d+)?)", " ", cleaned_asset)
                cleaned_asset = re.sub(
                    r"\b(?:portföyüme|portfoyume|portföye|portfoye|portföy|portfoy|yatırım|yatirim|varlık|varlik|adet|lot|gram|gr|pay|birim|ekle|yaz|kaydet|aldım|aldim|hissesi|hisse)\b",
                    " ",
                    cleaned_asset,
                    flags=re.IGNORECASE
                )
                asset_base = " ".join(cleaned_asset.split()).strip()
                if "altın" in low or "altin" in low:
                    asset_name = "Gram Altın" if unit_val == "Gram" else (asset_base.title() or "Altın")
                elif "gümüş" in low or "gumus" in low:
                    asset_name = "Gram Gümüş" if unit_val == "Gram" else (asset_base.title() or "Gümüş")
                elif cat_val == "Hisse Senedi":
                    # Büyük harfli hisse kodu varsa koru (Örn: THYAO)
                    ticker_m = re.search(r"\b([A-ZİĞÜŞÖÇ]{3,6})\b", raw)
                    if ticker_m and ticker_m.group(1).upper() not in ("ADET", "GRAM", "EKLE", "HİSSE", "HISSE", "PORTFÖY"):
                        asset_name = f"{ticker_m.group(1).upper()} Hisse"
                    else:
                        asset_name = f"{asset_base.upper()} Hisse" if asset_base else "Hisse Senedi"
                else:
                    asset_name = asset_base.title() if asset_base else cat_val

                conn = get_db()
                cur = conn.cursor()
                cur.execute("SELECT id, quantity, unit FROM custom_investments WHERE LOWER(name) = LOWER(?)", (asset_name,))
                existing = cur.fetchone()
                if existing:
                    new_total_q = float(existing["quantity"] or 0.0) + qty
                    u_final = existing["unit"] or unit_val
                    cur.execute(
                        "UPDATE custom_investments SET quantity = ?, updated_at = ? WHERE id = ?",
                        (new_total_q, today_str, existing["id"])
                    )
                    total_note = f"Güncel Toplam **{asset_name}**: **{format_asset_quantity(new_total_q, u_final)}**"
                else:
                    u_final = unit_val
                    cur.execute(
                        "INSERT INTO custom_investments (name, category, quantity, unit, updated_at) VALUES (?, ?, ?, ?, ?)",
                        (asset_name, cat_val, qty, u_final, today_str)
                    )
                    total_note = f"Portföydeki **{asset_name}**: **{format_asset_quantity(qty, u_final)}**"

                # Eğer Gram Altın veya Gram Gümüş ise eski precious_metals tablosunu da senkron tut
                if asset_name == "Gram Altın":
                    cur.execute("UPDATE precious_metals SET grams = grams + ?, updated_at = ? WHERE metal_type = 'Altın'", (qty, today_str))
                elif asset_name == "Gram Gümüş":
                    cur.execute("UPDATE precious_metals SET grams = grams + ?, updated_at = ? WHERE metal_type = 'Gümüş'", (qty, today_str))

                conn.commit()
                conn.close()
                return (
                    f"📈 **Yatırım Portföyüne Varlık Eklendi!**\n"
                    f"• Varlık: **{asset_name}** (*{cat_val}*)\n"
                    f"• Eklenen Miktar: **+{format_asset_quantity(qty, u_final)}**\n"
                    f"• {total_note}"
                )

            # ----------------------------------------------------
            # INTENT 4B: BİRİKİM HEDEFLERİ (SEKME 4 - HEDEFE PARA EKLEME, YENİ HEDEF OLUŞTURMA & HEDEF SORGULAMA)
            # (Örn: "50.000 TL Tatil birikim hedefi ekle", "Tatil hedefine 2.500 TL ekle", "Laptop birikimine 3.000 TL yatır", "Birikim hedeflerim ne durumda?")
            # ----------------------------------------------------
            conn_g = get_db()
            cur_g = conn_g.cursor()
            cur_g.execute("SELECT id, title, target_amount, current_amount FROM savings_goals ORDER BY id DESC")
            all_goals = cur_g.fetchall()
            conn_g.close()

            matched_existing_goal = None
            for g_row in all_goals:
                g_title_low = _tr_lower(g_row["title"])
                g_tokens = [w for w in g_title_low.split() if len(w) >= 3 and w not in ("fonu", "hedefi", "için", "icin", "yeni")]
                if (g_title_low and g_title_low in low) or (g_tokens and any(tok in low for tok in g_tokens)):
                    matched_existing_goal = g_row
                    break

            has_goal_kw = any(k in low for k in [
                "birikim", "birikime", "birikimine", "birikimim", "birikimlerim",
                "hedef", "hedefi", "hedefine", "hedefime", "hedeflerim", "kumbara", "kumbaraya"
            ])

            if has_goal_kw or (matched_existing_goal is not None and any(v in low for v in ["ekle", "yatır", "yatir", "aktar", "ayır", "ayir", "koy", "biriktir"])):
                # 1) Birikim Hedeflerini Sorgulama / Listeleme
                if any(q in low for q in ["ne kadar", "ne durumda", "listele", "neler", "göster", "durumu", "kaç", "kac", "özet", "ozet"]) and not any(a in low for a in ["ekle", "oluştur", "olustur", "yatır", "yatir", "aktar", "aç", "ac", "kur", "tanımla"]):
                    if not all_goals:
                        return "🎯 Henüz kayıtlı bir birikim hedefin yok. Oluşturmak için: *\"50.000 TL Tatil birikim hedefi ekle\"* yazabilirsin."
                    g_lines = []
                    for g in all_goals:
                        pct = int(min(100, (float(g["current_amount"] or 0.0) / float(g["target_amount"] or 1.0)) * 100)) if (g["target_amount"] or 0) > 0 else 0
                        rem_g = max(0.0, float(g["target_amount"] or 0.0) - float(g["current_amount"] or 0.0))
                        g_lines.append(
                            f"• **{g['title']}**: Biriken **{format_tl(g['current_amount'])}** / Hedef **{format_tl(g['target_amount'])}** *(%{pct} • Kalan: {format_tl(rem_g)})*"
                        )
                    return f"🎯 **Birikim Hedeflerin ({len(all_goals)} Adet):**\n" + "\n".join(g_lines)

                amt = _extract_amount_from_command(raw)
                if not amt or amt <= 0:
                    return (
                        "⚠️ Birikim işlemi için tutarı anlayamadım. Şöyle yazabilirsin:\n"
                        "• Yeni hedef açmak için: *\"50.000 TL Tatil birikim hedefi ekle\"*\n"
                        "• Mevcut hedefe para eklemek için: *\"Tatil hedefine 2.500 TL ekle\"*"
                    )

                # 2) Yeni Birikim Hedefi Oluşturma mı yoksa Mevcut Hedefe Para Ekleme mi?
                is_create_new_goal = (
                    any(k in low for k in ["hedefi ekle", "hedef ekle", "hedefi oluştur", "hedef oluştur", "hedefi aç", "hedef aç", "hedef kur", "yeni hedef", "birikim hedefi"])
                    and not any(k in low for k in ["hedefine", "hedefime", "birikimine"])
                )

                if matched_existing_goal is not None and not is_create_new_goal:
                    target_goal = matched_existing_goal
                    is_deposit_to_goal = True
                elif not is_create_new_goal and any(k in low for k in ["hedefine", "hedefime", "birikimine", "birikime", "kumbaraya"]) and all_goals:
                    target_goal = matched_existing_goal or all_goals[0]
                    is_deposit_to_goal = True
                else:
                    is_deposit_to_goal = False
                    target_goal = None

                if is_deposit_to_goal and target_goal is not None:
                    conn = get_db()
                    cur = conn.cursor()
                    new_curr = float(target_goal["current_amount"] or 0.0) + amt
                    t_amt = float(target_goal["target_amount"] or 0.0)
                    cur.execute("UPDATE savings_goals SET current_amount = ? WHERE id = ?", (new_curr, target_goal["id"]))

                    # Eğer kullanıcı "ana hesaptan / bakiyeden / bankadan düşerek" dediyse nakit hesaptan da düş
                    deducted_note = ""
                    if any(d in low for d in ["hesaptan", "bakiyeden", "bankadan", "nakitten", "cüzdandan"]):
                        cur.execute("SELECT id, name, balance FROM accounts WHERE type IN ('Banka', 'Nakit') ORDER BY balance DESC LIMIT 1")
                        src_a = cur.fetchone()
                        if src_a and float(src_a["balance"] or 0.0) >= amt:
                            cur.execute("UPDATE accounts SET balance = balance - ? WHERE id = ?", (amt, src_a["id"]))
                            cur.execute("""
                                INSERT INTO transactions (
                                    account_id, title, amount, category, date, type,
                                    total_installments, installment_index, is_shared, my_share, receivable_amount
                                ) VALUES (?, ?, ?, 'Birikim Hedefi Aktarımı', ?, 'Gider', 1, 1, 0, ?, 0.0)
                            """, (src_a["id"], f"🎯 Birikim Hedefi: {target_goal['title']}", amt, today_str, amt))
                            deducted_note = f"\n• **{src_a['name']}** hesabından **{format_tl(amt)}** düşüldü."

                    conn.commit()
                    conn.close()
                    pct = int(min(100, (new_curr / t_amt) * 100)) if t_amt > 0 else 100
                    rem_goal = max(0.0, t_amt - new_curr)
                    done_msg = "\n🎉 **TEBRİKLER! Bu birikim hedefine %100 ulaştın!**" if new_curr >= t_amt else f"\n• Hedefe Kalan: **{format_tl(rem_goal)}**"
                    return (
                        f"🎯 **Birikim Hedefine Para Eklendi!** (*Birikim Sekmesi Güncellendi*)\n"
                        f"• Hedef: **{target_goal['title']}**\n"
                        f"• Eklenen Tutar: **+{format_tl(amt)}**\n"
                        f"• Güncel Birikim Durumu: **{format_tl(new_curr)} / {format_tl(t_amt)}** (**%{pct}**)"
                        f"{deducted_note}{done_msg}"
                    )
                else:
                    # Yeni birikim hedefi oluştur
                    cleaned_g = raw
                    cleaned_g = re.sub(r"(\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:[.,]\d+)?)\s*(?:tl|₺|lira|türk\s*lirası)?", " ", cleaned_g, flags=re.IGNORECASE)
                    cleaned_g = re.sub(
                        r"\b(?:yeni|birikim|birikimi|birikime|hedef|hedefi|hedefine|için|icin|tutarında|tutarinda|değerinde|tl|lira|ekle|oluştur|olustur|aç|ac|kur|tanımla|tanimla|kaydet|yaz)\b",
                        " ",
                        cleaned_g,
                        flags=re.IGNORECASE
                    )
                    g_title = " ".join(cleaned_g.split()).strip(" '-’\".,").title()
                    if not g_title:
                        g_title = "Yeni Birikim Hedefi"
                    conn = get_db()
                    cur = conn.cursor()
                    cur.execute(
                        "INSERT INTO savings_goals (title, target_amount, current_amount) VALUES (?, ?, 0.0)",
                        (g_title, amt)
                    )
                    conn.commit()
                    conn.close()
                    return (
                        f"🚀 **Yeni Birikim Hedefi Oluşturuldu!** (*Birikim Sekmesine Eklendi*)\n"
                        f"• Hedef Başlığı: **{g_title}**\n"
                        f"• Hedeflenen Tutar: **{format_tl(amt)}**\n"
                        f"• Başlangıç Birikimi: **{format_tl(0.0)}** (%0)\n"
                        f"💡 *Bu hedefe para eklemek için: \"{g_title} hedefine 1.000 TL ekle\" yazabilirsin.*"
                    )

            # ----------------------------------------------------
            # INTENT 4C: ORTAK HARCAMA BÖLÜŞÜMÜ & ALACAK / VERECEK (SEKME 3 - RECEIVABLES)
            # (Örn: "Ahmet ile 1.200 TL ortak yemek harcadık", "3 kişi 1.500 TL yemek bölüştük",
            #  "Burak'tan 500 TL alacak ekle", "Ahmet borcunu ödedi / alacağı tahsil ettim", "Alacaklarım ne kadar?")
            # ----------------------------------------------------
            has_split_kw = any(k in low for k in [
                "ortak", "bölüş", "bolus", "bölüştük", "bolustuk", "bölüşüm", "bolusum",
                "alacak", "alacağım", "alacagim", "alacaklarım", "alacaklarim",
                "paylaştık", "paylastik", "alman usulü", "alman usulu",
                "tahsil ettim", "borcunu ödedi", "borcunu odedi", "payını ödedi", "payini odedi"
            ]) or bool(re.search(r"\b\d+\s*kişi\b", low))

            if has_split_kw:
                # 1) Alacakları Sorgulama / Listeleme
                if any(q in low for q in ["ne kadar", "listele", "neler", "kimde", "toplam", "göster", "durum"]) and not any(a in low for a in ["ekle", "yaz", "harcadık", "harcadik", "harcadım", "bölüştük", "ödedi", "tahsil"]):
                    conn = get_db()
                    cur = conn.cursor()
                    cur.execute("SELECT id, title, person_name, amount, is_collected, date FROM receivables ORDER BY is_collected ASC, id DESC")
                    recs = cur.fetchall()
                    conn.close()
                    pending = [r for r in recs if not r["is_collected"]]
                    if not pending:
                        return "🤝 Şu anda bekleyen (tahsil edilmemiş) bir ortak harcama alacağın bulunmuyor."
                    tot_rec = sum(float(r["amount"] or 0.0) for r in pending)
                    r_lines = [f"• **{r['person_name']}** (*{r['title']}*): **{format_tl(r['amount'])}** ({r['date']})" for r in pending]
                    return (
                        f"🤝 **Bekleyen Ortak Harcama & Alacakların ({len(pending)} Kayıt):**\n"
                        + "\n".join(r_lines)
                        + f"\n\n💰 **Bekleyen Toplam Alacağın:** **{format_tl(tot_rec)}**"
                    )

                # 2) Alacak Tahsil Etme (Örn: "Ahmet borcunu ödedi", "Burak alacağını tahsil ettim")
                if any(c in low for c in ["tahsil et", "borcunu ödedi", "borcunu odedi", "payını ödedi", "payini odedi", "alacağı tahsil", "ödedi"]):
                    conn = get_db()
                    cur = conn.cursor()
                    cur.execute("SELECT id, title, person_name, amount FROM receivables WHERE is_collected = 0 ORDER BY id DESC")
                    pending = cur.fetchall()
                    if not pending:
                        conn.close()
                        return "🤝 Tahsil edilecek bekleyen bir alacak kaydı bulunmuyor."
                    chosen_rec = pending[0]
                    for r in pending:
                        p_tokens = [w for w in _tr_lower(r["person_name"]).split() if len(w) >= 3]
                        t_tokens = [w for w in _tr_lower(r["title"]).split() if len(w) >= 3]
                        if any(tok in low for tok in p_tokens + t_tokens):
                            chosen_rec = r
                            break
                    cur.execute("UPDATE receivables SET is_collected = 1 WHERE id = ?", (chosen_rec["id"],))
                    conn.commit()
                    conn.close()
                    return (
                        f"✅ **Alacak Tahsil Edildi Olarak İşaretlendi!** (*Bölüşüm Sekmesi Güncellendi*)\n"
                        f"• Kişi: **{chosen_rec['person_name']}**\n"
                        f"• Açıklama: **{chosen_rec['title']}**\n"
                        f"• Tahsil Edilen Tutar: **{format_tl(chosen_rec['amount'])}**"
                    )

                # 3) Doğrudan Alacak Kaydı Ekleme veya Ortak Harcama Bölüşümü Ekleme
                # Kişi sayısını kontrol et (Örn: "3 kişi", "4 kişiyle") -> amount çıkarırken kişi sayısıyla karışmasın
                person_cnt_m = re.search(r"\b(\d{1,2})\s*kişi", low)
                persons_count = max(2, int(person_cnt_m.group(1))) if person_cnt_m else 2
                raw_wo_persons = re.sub(r"\b\d{1,2}\s*kişi\w*\b", " ", raw, flags=re.IGNORECASE)
                amt = _extract_amount_from_command(raw_wo_persons)
                if not amt or amt <= 0:
                    return (
                        "⚠️ Ortak harcama veya alacak tutarını anlayamadım. Örnekler:\n"
                        "• *\"Ahmet ile 1.200 TL ortak yemek harcadık\"*\n"
                        "• *\"3 kişi 1.500 TL restoran hesabı bölüştük\"*\n"
                        "• *\"Burak'tan 500 TL alacak ekle\"*"
                    )

                # Kişi adını cümleden yakala (Örn: "Ahmet ile", "Burak'tan", "Mehmet ve Ali ile")
                person_name = "Arkadaşlar"
                p_m1 = re.search(r"([A-ZÇĞİÖŞÜa-zçğıöşü]+(?:\s+(?:ve|&)\s+[A-ZÇĞİÖŞÜa-zçğıöşü]+)?)\s+ile\b", raw)
                p_m2 = re.search(r"([A-ZÇĞİÖŞÜa-zçğıöşü]+)\s*['’]?(?:tan|ten|dan|den)\b", raw)
                stop_names = {"bugün", "bugun", "dün", "dun", "ortak", "kart", "nakit", "hesap", "banka", "yemek", "market", "restoran", "fatura", "kira"}
                if p_m1 and _tr_lower(p_m1.group(1).split()[0]) not in stop_names:
                    person_name = p_m1.group(1).strip().title()
                    if " ve " in _tr_lower(person_name) or "&" in person_name:
                        persons_count = max(persons_count, 3)
                elif p_m2 and _tr_lower(p_m2.group(1)) not in stop_names:
                    person_name = p_m2.group(1).strip().title()
                elif person_cnt_m:
                    person_name = f"Arkadaşlar ({persons_count - 1} Kişi)"

                # Açıklama / Başlık çıkar
                cleaned_sh = raw_wo_persons
                cleaned_sh = re.sub(r"(\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:[.,]\d+)?)\s*(?:tl|₺|lira|türk\s*lirası)?", " ", cleaned_sh, flags=re.IGNORECASE)
                cleaned_sh = re.sub(
                    r"\b(?:bugün|bugun|dün|dun|ile|ortak|bölüşüm|bolusum|bölüştük|bolustuk|bölüş|bolus|paylaştık|paylastik|harcadık|harcadik|harcadım|harcadim|harcama|gider|ödedik|odedik|ödedim|alacak|alacağı|alacagi|ekle|yaz|kaydet|tl|lira)\b",
                    " ",
                    cleaned_sh,
                    flags=re.IGNORECASE
                )
                for p_tok in person_name.replace("&", " ").split():
                    if len(p_tok) >= 2:
                        # "Burak'tan" → kişi adıyla birlikte kesme işaretli eki de sil (eskiden başlık "Tan" oluyordu)
                        cleaned_sh = re.sub(rf"\b{re.escape(p_tok)}(?:['’]\w+)?\w*\b", " ", cleaned_sh, flags=re.IGNORECASE)
                cleaned_sh = re.sub(r"(?:^|\s)['’]\w+", " ", cleaned_sh)  # sahipsiz kalmış ekler ('tan, 'dan, 'e)
                sh_title = " ".join(cleaned_sh.split()).strip(" '-’\".,").title()

                is_direct_receivable_only = (
                    any(k in low for k in ["alacak ekle", "alacak yaz", "alacağım var", "alacagim var", "borç verdim", "borc verdim"])
                    and not any(k in low for k in ["ortak", "bölüş", "bolus", "paylaştık"])
                )

                conn = get_db()
                cur = conn.cursor()
                if is_direct_receivable_only:
                    if not sh_title:
                        sh_title = f"{person_name} Alacak Kaydı"
                    cur.execute(
                        "INSERT INTO receivables (title, person_name, amount, is_collected, date) VALUES (?, ?, ?, 0, ?)",
                        (sh_title, person_name, amt, today_str)
                    )
                    conn.commit()
                    cur.execute("SELECT SUM(amount) FROM receivables WHERE is_collected = 0")
                    tot_rec = cur.fetchone()[0] or 0.0
                    conn.close()
                    return (
                        f"🤝 **Bölüşüm / Alacak Sekmesine Yeni Kayıt Eklendi!**\n"
                        f"• Kişi: **{person_name}**\n"
                        f"• Açıklama: **{sh_title}**\n"
                        f"• Alacak Tutarı: **{format_tl(amt)}**\n"
                        f"• Bekleyen Toplam Alacağın: **{format_tl(tot_rec)}**"
                    )
                else:
                    # Ortak Harcama: Hem hesaptan/karttan harcamayı düş hem de karşı tarafın payını Bölüşüm (receivables) sekmesine alacak olarak yaz!
                    sh_cat = guess_category_from_text(sh_title or raw)
                    if not sh_title:
                        sh_title = f"Ortak {sh_cat} Harcaması"
                    my_share = round(amt / persons_count, 2)
                    receivable_amt = round(amt - my_share, 2)

                    cur.execute("SELECT id, name, type, balance FROM accounts WHERE type IN ('Banka', 'Nakit') ORDER BY CASE WHEN type='Banka' THEN 0 ELSE 1 END, id ASC")
                    liq_accs = cur.fetchall()
                    if not liq_accs:
                        cur.execute(
                            "INSERT INTO accounts (name, type, balance, total_limit, current_debt, period_debt, cutoff_day, due_day, color, icon) VALUES ('Cüzdan (Nakit)', 'Nakit', 0.0, 0.0, 0.0, 0.0, 1, 10, '#10B981', 'payments')"
                        )
                        conn.commit()
                        cur.execute("SELECT id, name, type, balance FROM accounts WHERE type IN ('Nakit', 'Banka') ORDER BY id ASC")
                        liq_accs = cur.fetchall()
                    chosen_acc = liq_accs[0]
                    for a in liq_accs:
                        if _tr_lower(a["name"]) in low:
                            chosen_acc = a
                            break

                    cur.execute("UPDATE accounts SET balance = balance - ? WHERE id = ?", (amt, chosen_acc["id"]))
                    cur.execute("""
                        INSERT INTO transactions (
                            account_id, title, amount, category, date, type,
                            total_installments, installment_index, is_shared, shared_person_count, my_share, receivable_amount
                        ) VALUES (?, ?, ?, ?, ?, 'Gider', 1, 1, 1, ?, ?, ?)
                    """, (chosen_acc["id"], sh_title, amt, sh_cat, today_str, persons_count, my_share, receivable_amt))
                    cur.execute("""
                        INSERT INTO receivables (title, person_name, amount, is_collected, date)
                        VALUES (?, ?, ?, 0, ?)
                    """, (f"{sh_title} (Pay)", person_name, receivable_amt, today_str))
                    conn.commit()
                    cur.execute("SELECT SUM(amount) FROM receivables WHERE is_collected = 0")
                    tot_rec = cur.fetchone()[0] or 0.0
                    conn.close()
                    metrics = calculate_coach_metrics()
                    return (
                        f"🤝 **Ortak Harcama Bölüşüldü & Alacak Kaydedildi!** (*Bölüşüm ve İşlemler Sekmesine İşlendi*)\n"
                        f"• Harcama: **{sh_title}** (*{sh_cat}*)\n"
                        f"• Toplam Ödenen ({chosen_acc['name']}): **-{format_tl(amt)}** (*{persons_count} Kişi Bölüşüldü*)\n"
                        f"• Senin Payın: **{format_tl(my_share)}**\n"
                        f"• **{person_name}** Adına Yazılan Alacak: **+{format_tl(receivable_amt)}**\n"
                        f"• Bekleyen Toplam Alacağın: **{format_tl(tot_rec)}**\n"
                        f"• Güncel Nakit Bakiyen: **{format_tl(metrics['liquid_assets'])}**"
                    )
            is_query = (
                any(q in low for q in ["ne kadar", "kaç tl", "kac tl", "kaç para", "nasıl", "durumum", "özet", "ozet", "harcayabilirim", "limitim", "bakiyem", "borcum", "portföyüm", "varlıklarım"])
                and not any(act in low for act in ["harcadım", "harcadim", "harcama yaz", "gelir ekle", "gider ekle", "aktar", "aboneliği ekle", "hissesi ekle", "altın ekle"])
            )
            if is_query:
                metrics = calculate_coach_metrics()
                conn = get_db()
                cur = conn.cursor()

                # A) Kredi Kartı Borcu Sorgusu
                if any(k in low for k in ["kart borcu", "kart borcum", "kredi kart", "ekstre borcu", "dönem borcu", "kart limit"]):
                    cur.execute("SELECT name, total_limit, current_debt, period_debt, cutoff_day, due_day FROM accounts WHERE type = 'Kredi Kartı'")
                    ccs = cur.fetchall()
                    conn.close()
                    if not ccs:
                        return "💳 Henüz kayıtlı bir kredi kartın bulunmuyor."
                    lines = []
                    for c in ccs:
                        avail = max(0.0, float(c["total_limit"] or 0.0) - float(c["current_debt"] or 0.0))
                        d_left, _ = calculate_days_until_day(int(c["due_day"] or 25), today_dt)
                        lines.append(
                            f"• **{c['name']}**: Güncel Borç **{format_tl(c['current_debt'])}** | "
                            f"Bu Ay Dönem Borcu **{format_tl(c['period_debt'])}** | "
                            f"Kalan Limit **{format_tl(avail)}** *(Son Ödeme: Ayın {c['due_day']}'i - {d_left} gün kaldı)*"
                        )
                    return (
                        f"💳 **Kredi Kartı Borç & Limit Özeti:**\n"
                        + "\n".join(lines)
                        + f"\n\n📌 Toplam Güncel Kart Borcu: **{format_tl(metrics['total_cc_debt'])}**\n"
                        f"📌 Bu Ay Ödenecek Dönem Borcu: **{format_tl(metrics['total_cc_period_debt'])}**"
                    )

                # B) Günlük Harcama Limiti / Finans Koçu Sorgusu
                if any(k in low for k in ["harcayabilirim", "günlük limit", "gunluk limit", "güvenli limit", "koç", "koc", "tavsiye"]):
                    conn.close()
                    zone = "🟢 Güvenli Bölge" if metrics["daily_safe_limit"] > 500 else ("🟡 Kontrollü Harca" if metrics["daily_safe_limit"] > 150 else "🔴 Kritik Limit")
                    top_advice = metrics["advice"][0] if metrics["advice"] else "Bütçen dengeli görünüyor."
                    return (
                        f"🛡️ **Akıllı Finans Koçu • Günlük Harcama Limitin:**\n"
                        f"• Bugün Güvenle Harcayabileceğin Limit: **{format_tl(metrics['daily_safe_limit'])} / gün** (*{zone}*)\n"
                        f"• Ay Sonuna Kalan Süre: **{metrics['remaining_days']} Gün** ({metrics['month_name']})\n"
                        f"• Net Güvenli Bütçe (Kart borcu ve abonelikler düşülmüş): **{format_tl(metrics['safe_budget'])}**\n"
                        f"• Toplam Nakit & Banka Bakiyen: **{format_tl(metrics['liquid_assets'])}**\n\n"
                        f"💡 **Koçun Notu:** {top_advice}"
                    )

                # C) Yatırım Portföyü Sorgusu
                if any(k in low for k in ["portföy", "portfoy", "varlıklarım", "yatırımlarım"]):
                    conn.close()
                    invs = get_custom_investments()
                    inv_lines = [f"• **{i['name']}** (*{i['category']}*): **{format_asset_quantity(i['quantity'], i['unit'])}**" for i in invs]
                    inv_text = "\n".join(inv_lines) if inv_lines else "• Henüz adet/miktar bazlı yatırım varlığı eklenmemiş."
                    return (
                        f"📈 **Yatırım Havuzu & Varlık Portföyün:**\n"
                        f"• Yatırım İçin Ayrılan Bütçe Havuzu: **{format_tl(metrics['investment_pool'])}**\n\n"
                        f"**Kayıtlı Varlıkların:**\n{inv_text}"
                    )

                # D) Genel Nakit Bakiye & Hesap Özeti Sorgusu
                cur.execute("SELECT name, type, balance FROM accounts WHERE type IN ('Nakit', 'Banka') ORDER BY id ASC")
                accs = cur.fetchall()
                conn.close()
                acc_lines = [f"• **{a['name']}** ({a['type']}): **{format_tl(a['balance'])}**" for a in accs]
                return (
                    f"💵 **Nakit & Banka Bakiyesi Özeti:**\n"
                    + ("\n".join(acc_lines) if acc_lines else "• Kayıtlı nakit/banka hesabı yok.")
                    + f"\n\n💰 **Toplam Net Nakit & Banka:** **{format_tl(metrics['liquid_assets'])}**\n"
                    f"💼 **Yatırım Havuzu:** **{format_tl(metrics['investment_pool'])}**\n"
                    f"💳 **Bu Ay Ödenecek Kart Borcu:** **{format_tl(metrics['total_cc_period_debt'])}**\n"
                    f"🛡️ **Günlük Güvenli Harcama Limitin:** **{format_tl(metrics['daily_safe_limit'])} / gün**"
                )

            # ----------------------------------------------------
            # INTENT 6: KREDİ KARTI HARCAMASI VEYA KART BORCU ÖDEMESİ
            # (Örn: "Garanti kartıma 1.200 TL harcama yaz")
            # ----------------------------------------------------
            if any(k in low for k in ["kartıma", "kartima", "karttan", "kredi kartı", "kredi karti", "karta", "maximum", "bonus", "axess", "world", "paraf", "cardfinans"]):
                amt = _extract_amount_from_command(raw)
                if not amt or amt <= 0:
                    return "⚠️ Kredi kartı işlem tutarını anlayamadım. Örnek: *\"Garanti kartıma 1.200 TL harcama yaz\"*"

                conn = get_db()
                cur = conn.cursor()
                cur.execute("SELECT * FROM accounts WHERE type = 'Kredi Kartı' ORDER BY id ASC")
                ccs = cur.fetchall()
                if not ccs:
                    conn.close()
                    return "⚠️ Sistemde kayıtlı kredi kartı bulunamadı. Önce Panel sekmesinden bir kredi kartı ekleyebilirsin."

                target_cc = ccs[0]
                for c in ccs:
                    c_words = [w for w in _tr_lower(c["name"]).split() if len(w) >= 3]
                    if any(w in low for w in c_words):
                        target_cc = c
                        break

                # Başlık ve kategori çıkar
                cleaned_cc = raw
                cleaned_cc = re.sub(r"(\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:[.,]\d+)?)\s*(?:tl|₺|lira|türk\s*lirası)?", " ", cleaned_cc, flags=re.IGNORECASE)
                cleaned_cc = re.sub(r"\b(?:kartıma|kartima|karttan|karta|kredi|kartı|karti|harcama|gider|yaz|ekle|harcadım|harcadim|bugün|bugun|tl|lira)\b", " ", cleaned_cc, flags=re.IGNORECASE)
                for w in _tr_lower(target_cc["name"]).split():
                    if len(w) >= 3:
                        cleaned_cc = re.sub(rf"\b{re.escape(w)}\b", " ", cleaned_cc, flags=re.IGNORECASE)
                cc_title = " ".join(cleaned_cc.split()).strip().title()
                if not cc_title:
                    cc_title = f"{target_cc['name']} Kart Harcaması"
                cc_cat = guess_category_from_text(cc_title)

                cur.execute(
                    "UPDATE accounts SET current_debt = current_debt + ?, period_debt = period_debt + ? WHERE id = ?",
                    (amt, amt, target_cc["id"])
                )
                cur.execute("""
                    INSERT INTO transactions (
                        account_id, title, amount, category, date, type,
                        total_installments, installment_index, is_shared, my_share, receivable_amount
                    ) VALUES (?, ?, ?, ?, ?, 'Gider', 1, 1, 0, ?, 0.0)
                """, (target_cc["id"], cc_title, amt, cc_cat, today_str, amt))
                conn.commit()

                cur.execute("SELECT total_limit, current_debt, period_debt FROM accounts WHERE id = ?", (target_cc["id"],))
                upd_cc = cur.fetchone()
                conn.close()

                new_c_debt = float(upd_cc["current_debt"] or 0.0)
                new_p_debt = float(upd_cc["period_debt"] or 0.0)
                avail_lim = max(0.0, float(upd_cc["total_limit"] or 0.0) - new_c_debt)
                metrics = calculate_coach_metrics()

                return (
                    f"💳 **Kredi Kartı Harcaması İşlendi!**\n"
                    f"• Kart: **{target_cc['name']}**\n"
                    f"• Açıklama & Kategori: **{cc_title}** (*{cc_cat}*)\n"
                    f"• Harcama Tutarı: **-{format_tl(amt)}**\n"
                    f"• Güncel Kart Borcu: **{format_tl(new_c_debt)}** *(Dönem Borcu: {format_tl(new_p_debt)})*\n"
                    f"• Kalan Kullanılabilir Limit: **{format_tl(avail_lim)}**\n"
                    f"• Güncel Günlük Harcama Limiti: **{format_tl(metrics['daily_safe_limit'])}**"
                )

            # ----------------------------------------------------
            # INTENT 7: GELİR / GİDER EKLEME
            # (Örn: "Bugün markete 450 TL harcadım", "Maaştan 25.000 TL gelir ekle")
            # ----------------------------------------------------
            amt = _extract_amount_from_command(raw)
            is_income = any(k in low for k in ["gelir", "maaş", "maas", "yatırıldı", "kazandım", "kazandim", "prim", "avans", "tahsilat", "geldi", "burs", "kira geliri"])
            is_expense = any(k in low for k in ["harcadım", "harcadim", "harcama", "gider", "ödedim", "odedim", "aldım", "aldim", "verdim", "fatura", "market", "markete", "yemek", "kafe", "kahve", "benzin", "yakıt", "taksi", "kira"])

            if amt and amt > 0 and (is_income or is_expense or any(w in low for w in ["ekle", "yaz", "kaydet", "tl", "₺", "lira"])):
                t_type = "Gelir" if is_income and not any(x in low for x in ["harcadım", "harcadim", "gider"]) else "Gider"

                conn = get_db()
                cur = conn.cursor()
                cur.execute("SELECT id, name, type, balance FROM accounts WHERE type IN ('Nakit', 'Banka') ORDER BY CASE WHEN type='Banka' THEN 0 ELSE 1 END, id ASC")
                liq_accs = cur.fetchall()
                if not liq_accs:
                    # Hiç nakit/banka hesabı yoksa otomatik bir Cüzdan (Nakit) hesabı aç
                    cur.execute(
                        "INSERT INTO accounts (name, type, balance, total_limit, current_debt, period_debt, cutoff_day, due_day, color, icon) VALUES ('Cüzdan (Nakit)', 'Nakit', 0.0, 0.0, 0.0, 0.0, 1, 10, '#10B981', 'payments')"
                    )
                    conn.commit()
                    cur.execute("SELECT id, name, type, balance FROM accounts WHERE type IN ('Nakit', 'Banka') ORDER BY id ASC")
                    liq_accs = cur.fetchall()

                # Eğer "nakit" veya "cüzdan" geçiyorsa Nakit hesabı, banka adı geçiyorsa o bankayı seç
                chosen_acc = liq_accs[0]
                for a in liq_accs:
                    if _tr_lower(a["name"]) in low or (a["type"] == "Nakit" and any(n in low for n in ["nakit", "cüzdan", "cuzdan"])):
                        chosen_acc = a
                        break

                # Başlığı temizle
                cleaned_tx = raw
                cleaned_tx = re.sub(r"(\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:[.,]\d+)?)\s*(?:tl|₺|lira|türk\s*lirası)?", " ", cleaned_tx, flags=re.IGNORECASE)
                cleaned_tx = re.sub(
                    r"\b(?:bugün|bugun|dün|dun|sabah|akşam|aksam|harcadım|harcadim|harcama|gider|gelir|ekle|yaz|kaydet|ödedim|odedim|aldım|aldim|geldi|yattı|yatti|için|icin|tl|lira)\b",
                    " ",
                    cleaned_tx,
                    flags=re.IGNORECASE
                )
                tx_title = " ".join(cleaned_tx.split()).strip()
                # Türkçe yönelme/ayrılma eklerini ("markete" -> "Market", "maaştan" -> "Maaş") estetize et
                tx_cat = guess_category_from_text(raw, is_income=(t_type == "Gelir"))
                if not tx_title:
                    tx_title = "Maaş / Gelir" if t_type == "Gelir" else f"{tx_cat} Harcaması"
                else:
                    tx_title = tx_title.title()

                if t_type == "Gelir":
                    cur.execute("UPDATE accounts SET balance = balance + ? WHERE id = ?", (amt, chosen_acc["id"]))
                else:
                    cur.execute("UPDATE accounts SET balance = balance - ? WHERE id = ?", (amt, chosen_acc["id"]))

                cur.execute("""
                    INSERT INTO transactions (
                        account_id, title, amount, category, date, type,
                        total_installments, installment_index, is_shared, my_share, receivable_amount
                    ) VALUES (?, ?, ?, ?, ?, ?, 1, 1, 0, ?, 0.0)
                """, (chosen_acc["id"], tx_title, amt, tx_cat, today_str, t_type, amt))
                conn.commit()
                conn.close()

                metrics = calculate_coach_metrics()
                icon_em = "💰" if t_type == "Gelir" else "🧾"
                sign_ch = "+" if t_type == "Gelir" else "-"
                return (
                    f"{icon_em} **{tx_cat} Kategorisine {format_tl(amt)} {t_type} Eklendi!**\n"
                    f"• Açıklama: **{tx_title}** ({sign_ch}{format_tl(amt)})\n"
                    f"• İşlenen Hesap: **{chosen_acc['name']}**\n"
                    f"• Güncel Toplam Nakit & Banka Bakiyesi: **{format_tl(metrics['liquid_assets'])}**\n"
                    f"• Güncel Günlük Harcama Limiti: **{format_tl(metrics['daily_safe_limit'])}**"
                )

            # ----------------------------------------------------
            # INTENT 8: ANLAŞILAMAYAN KOMUT & YARDIM REHBERİ
            # ----------------------------------------------------
            return (
                "🤔 Bu komutu tam anlayamadım ama senin için aşağıdaki tüm işlemleri anında yapabilirim:\n\n"
                "🧾 **Gelir / Gider Ekleme:**\n"
                "• *\"Bugün markete 450 TL harcadım\"*\n"
                "• *\"Maaştan 25.000 TL gelir ekle\"*\n\n"
                "🤝 **Ortak Harcama Bölüşümü & Alacaklar (Bölüşüm Sekmesi):**\n"
                "• *\"Ahmet ile 1.200 TL ortak yemek harcadık\"*\n"
                "• *\"3 kişi 1.500 TL restoran hesabı bölüştük\"*\n"
                "• *\"Burak'tan 500 TL alacak ekle\"* / *\"Ahmet borcunu ödedi\"*\n\n"
                "🎯 **Birikim Hedefleri (Birikim Sekmesi):**\n"
                "• *\"50.000 TL Tatil birikim hedefi ekle\"*\n"
                "• *\"Tatil hedefine 2.500 TL birikim ekle\"*\n\n"
                "💳 **Kredi Kartı & Abonelik İşlemleri:**\n"
                "• *\"Garanti kartıma 1.200 TL harcama yaz\"* / *\"Kart borcum ne kadar?\"*\n"
                "• *\"Her ayın 15'inde 200 TL Spotify aboneliği ekle\"*\n\n"
                "📈 **Yatırım Havuzu & Varlık Portföyü:**\n"
                "• *\"Ana hesaptan yatırıma 3.000 TL aktar\"*\n"
                "• *\"Portföyüme 5 gram altın ekle\"* / *\"2 adet THYAO hissesi ekle\"*\n\n"
                "🛡️ **Bakiye, Koç & Gizlilik:**\n"
                "• *\"Bugün ne kadar harcayabilirim?\"* / *\"Bakiyeleri gizle\"*"
            )
        except Exception as ex:
            return (
                f"⚠️ İşlem sırasında beklenmeyen bir durum oluştu ({str(ex)}), ancak verilerin güvende.\n"
                "Lütfen komutu şu örneklerdeki gibi tekrar dene:\n"
                "• *\"Bugün markete 450 TL harcadım\"*\n"
                "• *\"Maaştan 25.000 TL gelir ekle\"*\n"
                "• *\"Bugün ne kadar harcayabilirim?\"*"
            )

    # ASİSTAN SOHBET BALONCUKLARI OLUŞTURUCU (#D4AF37 Şampanya Altını & Koyu Tema Uyumlu)
    def build_assistant_bubble_list():
        conn = get_db()
        cur = conn.cursor()
        cur.execute("SELECT sender, message, created_at FROM assistant_messages ORDER BY id ASC")
        rows = cur.fetchall()
        conn.close()

        bubbles = []
        for r in rows:
            is_user = (r["sender"] == "user")
            display_msg = mask_chat_text_for_privacy(r["message"] or "")
            time_lbl = r["created_at"] or ""

            if is_user:
                bubbles.append(
                    ft.Row([
                        ft.Container(
                            content=ft.Column([
                                ft.Row([
                                    ft.Text("Sen", size=10, color=GOLD, weight=ft.FontWeight.BOLD),
                                    ft.Text(time_lbl, size=9.5, color=T["text2"]),
                                ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN, spacing=10),
                                ft.Text(display_msg, size=13, color=T["text"], selectable=True),
                            ], spacing=3, tight=True),
                            padding=pad.symmetric(horizontal=13, vertical=10),
                            border_radius=14,
                            bgcolor=T["card"],
                            border=border.all(1.2, GOLD),
                            width=295,
                        )
                    ], alignment=ft.MainAxisAlignment.END)
                )
            else:
                bubbles.append(
                    ft.Row([
                        ft.Container(
                            content=ft.Column([
                                ft.Row([
                                    ft.Row([
                                        ft.Icon(Icons.SMART_TOY, color=GOLD, size=15),
                                        ft.Text("FinansKoç Asistan", size=10.5, color=GOLD, weight=ft.FontWeight.BOLD),
                                    ], spacing=5),
                                    ft.Text(time_lbl, size=9.5, color=TEXT_MUTED),
                                ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                                ft.Markdown(
                                    display_msg,
                                    selectable=True,
                                    extension_set=ft.MarkdownExtensionSet.GITHUB_WEB
                                ) if hasattr(ft, "Markdown") else ft.Text(display_msg, size=12.5, color=T["text"]),
                            ], spacing=4, tight=True),
                            padding=pad.symmetric(horizontal=13, vertical=10),
                            border_radius=14,
                            bgcolor=T["bg"],
                            border=border.all(1, T["line"]),
                            width=315,
                        )
                    ], alignment=ft.MainAxisAlignment.START)
                )
        return bubbles

    # HIZLI ASİSTAN MODAL PENCERESİ (Her ekrandan veya sağ alttaki altın asistan butonundan açılabilir)
    modal_chat_listview = ft.ListView(spacing=10, auto_scroll=True, expand=True)
    modal_chat_input = ft.TextField(
        hint_text="Komut yazın (Örn: Bugün markete 450 TL harcadım)...",
        border_radius=12,
        bgcolor=T["bg"],
        border_color=GOLD,
        focused_border_color=GOLD,
        color=T["text"],
        text_size=13,
        expand=True,
    )

    def refresh_assistant_modal_messages():
        modal_chat_listview.controls = build_assistant_bubble_list()
        try:
            modal_chat_listview.update()
        except Exception:
            pass

    def handle_send_assistant_command(raw_cmd_text: str, from_modal=False):
        cmd = (raw_cmd_text or "").strip()
        if not cmd:
            return
        _bot_pending["action"] = None
        save_assistant_message("user", cmd)
        bot_reply = process_assistant_nlp_command(cmd)
        save_assistant_message("bot", bot_reply)
        render_current_view()
        if from_modal:
            refresh_assistant_modal_messages()
        page.update()
        action = _bot_pending.get("action")
        _bot_pending["action"] = None
        if not action:
            return
        kind, arg = action
        if from_modal and kind != "theme":
            close_popup(assistant_chat_dialog, reset=False)
        if kind == "theme":
            toggle_theme(target=arg)
        elif kind == "rerender":
            render_current_view()
            _start_snow()
            page.update()
        elif kind == "menu":
            open_feature_menu()
        elif kind == "tab":
            go_to_tab(arg)
        elif kind == "receipt":
            open_receipt_scan_from_menu()
        elif kind == "statement":
            open_statement_analyzer_dialog()
        elif kind == "report":
            open_monthly_report_dialog()
        elif kind == "crypto_add":
            go_to_tab(4)
            open_add_crypto_dialog()
        elif kind == "crypto_refresh":
            refresh_crypto_wallets()

    def on_modal_chat_submit(e=None):
        txt = (modal_chat_input.value or "").strip()
        if not txt:
            return
        modal_chat_input.value = ""
        handle_send_assistant_command(txt, from_modal=True)

    modal_chat_input.on_submit = on_modal_chat_submit

    def open_assistant_chat_modal(e=None):
        refresh_assistant_modal_messages()
        show_popup(assistant_chat_dialog)

    assistant_chat_dialog = ft.AlertDialog(
        bgcolor=T["card"],
        title=ft.Row([
            ft.Row([
                ft.Icon(Icons.SMART_TOY, color=GOLD, size=22),
                ft.Column([
                    ft.Text("FinansKoç Asistan Botu", size=15, weight=ft.FontWeight.BOLD, color=GOLD),
                    ft.Text("Çevrimdışı Doğal Dil Komut Merkezi", size=10, color=TEXT_MUTED),
                ], spacing=1),
            ], spacing=8),
            ft.Row([
                ft.IconButton(
                    icon=Icons.VISIBILITY_OFF if PRIVACY_STATE.get("masked") else Icons.VISIBILITY,
                    icon_color=GOLD,
                    icon_size=18,
                    tooltip="Gizlilik Modu (****)",
                    on_click=lambda e: (toggle_privacy_mode(), refresh_assistant_modal_messages())
                ),
                ft.IconButton(
                    icon=Icons.DELETE_SWEEP,
                    icon_color=TEXT_MUTED,
                    icon_size=18,
                    tooltip="Sohbet Geçmişini Temizle",
                    on_click=clear_assistant_history
                ),
            ], spacing=0)
        ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
        content=ft.Container(
            content=ft.Column([
                ft.Container(
                    content=modal_chat_listview,
                    expand=True,
                    padding=6,
                    border_radius=12,
                    bgcolor=T["card"],
                    border=border.all(1, GOLD)
                ),
                ft.Row([
                    TextButton("🛒 450₺ Market", on_click=lambda e: handle_send_assistant_command("Bugün markete 450 TL harcadım", from_modal=True)),
                    TextButton("🤝 Ortak Bölüşüm", on_click=lambda e: handle_send_assistant_command("Ahmet ile 1.200 TL ortak yemek harcadık", from_modal=True)),
                    TextButton("🎯 Birikim Hedefi", on_click=lambda e: handle_send_assistant_command("50.000 TL Tatil birikim hedefi ekle", from_modal=True)),
                    TextButton("🛡️ Günlük Limit?", on_click=lambda e: handle_send_assistant_command("Bugün ne kadar harcayabilirim?", from_modal=True)),
                    TextButton("💳 Kart Borcum?", on_click=lambda e: handle_send_assistant_command("Kart borcum ne kadar?", from_modal=True)),
                ], scroll=ft.ScrollMode.AUTO, spacing=4),
                ft.Row([
                    modal_chat_input,
                    ft.IconButton(
                        icon=Icons.SEND,
                        icon_color="#0F172A",
                        bgcolor=GOLD,
                        tooltip="Gönder",
                        on_click=on_modal_chat_submit
                    )
                ], spacing=6),
            ], spacing=8),
            width=370,
            height=470,
        ),
        actions=[
            TextButton("Tam Ekran Asistan Sekmesine Git", on_click=lambda e: (close_popup(assistant_chat_dialog), switch_to_assistant_tab())),
            Button("Kapat", bgcolor=T["line"], color=T["text"], on_click=lambda e: close_popup(assistant_chat_dialog)),
        ]
    )

    # ==========================================
    # SEKMELERİN GÖRÜNÜMLERİ (VIEWS)
    # ==========================================

    main_content_area = ft.Container(expand=True)

    # SEKME 0: DASHBOARD & FİNANS KOÇU
    def view_dashboard():
        metrics = calculate_coach_metrics()
        conn = get_db()
        cur = conn.cursor()
        cur.execute("SELECT * FROM accounts WHERE type IN ('Nakit', 'Banka')")
        liquid_accounts = cur.fetchall()
        cur.execute("SELECT * FROM accounts WHERE type = 'Kredi Kartı'")
        credit_cards = cur.fetchall()
        conn.close()

        # 1. Nakit ve Banka Hesap Kartları (Toplam Bakiyeye Dahil Olanlar)
        acc_cards = []
        for acc in liquid_accounts:
            icon_name = Icons.PAYMENTS if acc["type"] == "Nakit" else Icons.ACCOUNT_BALANCE
            acc_cards.append(
                ft.Container(
                    content=ft.Column([
                        ft.Row([
                            ft.Row([
                                ft.Icon(icon_name, color="white", size=18),
                                ft.Text(acc["type"], size=11, color="#E2E8F0", weight=ft.FontWeight.W_500)
                            ], spacing=4),
                            ft.IconButton(
                                icon=Icons.CLOSE,
                                icon_color="#CBD5E1",
                                icon_size=14,
                                tooltip="Bu Hesabı Sil",
                                on_click=lambda e, aid=acc["id"], aname=acc["name"]: confirm_action("Hesabı Sil", f"'{aname}' hesabını silmek istediğinize emin misiniz?", lambda: delete_single_account(aid, aname))
                            )
                        ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                        ft.Text(acc["name"], size=13, color="white", weight=ft.FontWeight.BOLD),
                        ft.Text(format_tl(acc["balance"]), size=15, color="white", weight=ft.FontWeight.BOLD),
                    ], spacing=4),
                    width=160,
                    padding=12,
                    border_radius=12,
                    gradient=ft.LinearGradient(
                        begin=align.top_left,
                        end=align.bottom_right,
                        colors=[acc["color"] or "#0284C7", "#0F172A"]
                    )
                )
            )

        if not acc_cards:
            acc_cards.append(
                ft.Container(
                    content=ft.Row([
                        ft.Icon(Icons.ACCOUNT_BALANCE_WALLET, color=ACCENT, size=22),
                        ft.Text("Nakit veya Banka hesabı eklemek için dokunun.", size=12, color=TEXT_MUTED)
                    ], spacing=10),
                    padding=14,
                    border_radius=12,
                    bgcolor=CARD_BG,
                    border=border.all(1, T["line"]),
                    on_click=lambda e: open_add_account_modal("Banka")
                )
            )

        # 2. Kredi Kartlarım (Toplam Limit, Kullanılabilir Limit, Hesap Kesim / Son Ödeme Günleri & Borç Yönetimi)
        cc_widgets = []
        for cc in credit_cards:
            t_limit = cc["total_limit"] or 0.0
            c_debt = cc["current_debt"] or 0.0  # Toplam kullanılan (bloke) limit
            p_debt = cc["period_debt"] if "period_debt" in cc.keys() and cc["period_debt"] is not None else 0.0
            p_debt = min(c_debt, max(0.0, p_debt))
            c_day = int(cc["cutoff_day"] if "cutoff_day" in cc.keys() and cc["cutoff_day"] is not None else 15)
            d_day = int(cc["due_day"] if "due_day" in cc.keys() and cc["due_day"] is not None else 25)
            days_to_cutoff, _ = calculate_days_until_day(c_day, metrics["today"])
            days_to_due, _ = calculate_days_until_day(d_day, metrics["today"])
            future_installment_debt = max(0.0, c_debt - p_debt)
            avail_limit = max(0.0, t_limit - c_debt)
            usage_ratio = min(1.0, c_debt / t_limit) if t_limit > 0 else 0.0
            usage_pct = int(usage_ratio * 100)
            bar_color = DANGER if usage_pct >= 80 else (WARNING if usage_pct >= 50 else ACCENT)
            due_badge_color = DANGER if (p_debt > 0 and days_to_due <= 3) else (WARNING if (p_debt > 0 and days_to_due <= 7) else T["line"])

            cc_widgets.append(
                ft.Container(
                    content=ft.Column([
                        ft.Row([
                            ft.Row([
                                ft.Icon(Icons.CREDIT_CARD, color="#818CF8", size=22),
                                ft.Column([
                                    ft.Text(cc["name"], size=15, weight=ft.FontWeight.BOLD, color="white"),
                                    ft.Text("Borçlanma Aracı • Limit Nakit Bakiyeye Eklenmez", size=10, color=TEXT_MUTED),
                                ], spacing=1),
                            ], spacing=8),
                            ft.Row([
                                ft.Container(
                                    content=ft.Text(f"%{usage_pct} Bloke", size=10.5, color="white", weight=ft.FontWeight.BOLD),
                                    bgcolor=bar_color,
                                    padding=pad.symmetric(horizontal=8, vertical=3),
                                    border_radius=8
                                ),
                                ft.IconButton(
                                    icon=Icons.EDIT,
                                    icon_color="#818CF8",
                                    icon_size=17,
                                    tooltip="Limitleri, Hesap Kesim / Son Ödeme Gününü ve Dönem Borcunu Düzenle",
                                    on_click=lambda e, cid=cc["id"], cname=cc["name"], tlim=t_limit, alim=avail_limit, pdebt=p_debt, cday=c_day, dday=d_day: open_edit_cc_limits_dialog(cid, cname, tlim, alim, pdebt, cday, dday)
                                ),
                                ft.IconButton(
                                    icon=Icons.RESTART_ALT,
                                    icon_color=WARNING,
                                    icon_size=17,
                                    tooltip="Kart Borcunu Sıfırla (Kullanılabilir Limiti Tam Doldur)",
                                    on_click=lambda e, cid=cc["id"], cname=cc["name"]: confirm_action("Kart Borcunu Sıfırla", f"'{cname}' kartının borcunu 0,00 ₺ yapıp kullanılabilir limitini tam limite eşitlemek istiyor musunuz?", lambda: reset_single_cc_debt(cid, cname))
                                ),
                                ft.IconButton(
                                    icon=Icons.DELETE_OUTLINE,
                                    icon_color=DANGER,
                                    icon_size=17,
                                    tooltip="Bu Kredi Kartını Sil",
                                    on_click=lambda e, cid=cc["id"], cname=cc["name"]: confirm_action("Kredi Kartını Sil", f"'{cname}' kredi kartını silmek istiyor musunuz?", lambda: delete_single_account(cid, cname))
                                ),
                            ], spacing=0)
                        ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),

                        # HESAP KESİM GÜNÜ VE SON ÖDEME GÜNÜ BİLGİ ŞERİDİ
                        ft.Row([
                            ft.Container(
                                content=ft.Row([
                                    ft.Icon(Icons.CONTENT_CUT, color=T["info"], size=14),
                                    ft.Text(
                                        f"Hesap Kesim: Ayın {c_day}'i " + ("(Bugün!)" if days_to_cutoff == 0 else f"({days_to_cutoff} gün)"),
                                        size=10.5,
                                        color=T["text"],
                                        weight=ft.FontWeight.W_600
                                    ),
                                ], spacing=4),
                                padding=pad.symmetric(horizontal=8, vertical=5),
                                border_radius=8,
                                bgcolor=T["bg"],
                                border=border.all(1, T["line"]),
                                expand=True,
                            ),
                            ft.Container(
                                content=ft.Row([
                                    ft.Icon(Icons. EVENT_AVAILABLE, color=WARNING if (p_debt > 0 and days_to_due <= 7) else ACCENT, size=14),
                                    ft.Text(
                                        f"Son Ödeme: Ayın {d_day}'i " + ("(Bugün!)" if days_to_due == 0 else f"({days_to_due} gün)"),
                                        size=10.5,
                                        color="white" if (p_debt > 0 and days_to_due <= 7) else T["text"],
                                        weight=ft.FontWeight.W_600
                                    ),
                                ], spacing=4),
                                padding=pad.symmetric(horizontal=8, vertical=5),
                                border_radius=8,
                                bgcolor=due_badge_color if (p_debt > 0 and days_to_due <= 7) else T["bg"],
                                border=border.all(1, due_badge_color),
                                expand=True,
                            ),
                        ], spacing=8),

                        # TOPLAM LİMİT, GÜNCEL BORÇ & KALAN (KULLANILABİLİR) LİMİT AYRI KART KUTULARI
                        ft.Row([
                            ft.Container(
                                content=ft.Column([
                                    ft.Text("TOPLAM LİMİT", size=9.5, color=TEXT_MUTED, weight=ft.FontWeight.BOLD),
                                    ft.Text(format_tl(t_limit), size=13.5, weight=ft.FontWeight.BOLD, color=T["text"]),
                                ], spacing=3),
                                padding=9,
                                border_radius=10,
                                bgcolor=T["bg"],
                                border=border.all(1, T["line"]),
                                expand=True,
                            ),
                            ft.Container(
                                content=ft.Column([
                                    ft.Text("GÜNCEL BORÇ", size=9.5, color=DANGER if c_debt > 0 else TEXT_MUTED, weight=ft.FontWeight.BOLD),
                                    ft.Text(format_tl(c_debt), size=13.5, weight=ft.FontWeight.BOLD, color=DANGER if c_debt > 0 else T["text"]),
                                ], spacing=3),
                                padding=9,
                                border_radius=10,
                                bgcolor=T["bg"],
                                border=border.all(1, DANGER if c_debt > 0 else T["line"]),
                                expand=True,
                            ),
                            ft.Container(
                                content=ft.Column([
                                    ft.Text("KALAN LİMİT", size=9.5, color=ACCENT, weight=ft.FontWeight.BOLD),
                                    ft.Text(format_tl(avail_limit), size=13.5, weight=ft.FontWeight.BOLD, color=ACCENT),
                                ], spacing=3),
                                padding=9,
                                border_radius=10,
                                bgcolor=T["bg"],
                                border=border.all(1, "#10B981"),
                                expand=True,
                            ),
                        ], spacing=6),

                        ft.ProgressBar(value=usage_ratio, color=bar_color, bgcolor=T["line"]),

                        # BU AY ÖDENECEK DÖNEM BORCU vs İLERİ AYLAR TAKSİT BLOKESİ AYRIMI
                        ft.Container(
                            content=ft.Column([
                                ft.Row([
                                    ft.Text("💳 Bu Ay Ödenecek Dönem Borcu:", size=11.5, color=T["text"], weight=ft.FontWeight.W_500),
                                    ft.Text(format_tl(p_debt), size=13, weight=ft.FontWeight.BOLD, color=DANGER if p_debt > 0 else ACCENT),
                                ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                                ft.Row([
                                    ft.Text("⏳ İleri Aylar Taksit Blokesi (Şimdi Ödenmez):", size=11, color=TEXT_MUTED),
                                    ft.Text(format_tl(future_installment_debt), size=11.5, weight=ft.FontWeight.BOLD, color=WARNING if future_installment_debt > 0 else TEXT_MUTED),
                                ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                            ], spacing=4),
                            padding=10,
                            border_radius=10,
                            bgcolor=T["bg"],
                            border=border.all(1, T["line"]),
                        ),

                        ft.Row([
                            Button(
                                "💳 Karttan Harca",
                                bgcolor="#312E81",
                                color="white",
                                expand=True,
                                on_click=lambda e, cid=cc["id"]: (refresh_account_dropdown(), setattr(input_account, "value", str(cid)), show_popup(add_transaction_dialog))
                            ),
                            Button(
                                "💰 Dönem Borcu Öde",
                                bgcolor="#065F46" if c_debt > 0 else T["line"],
                                color="white" if c_debt > 0 else T["text"],
                                expand=True,
                                on_click=lambda e, cid=cc["id"], cname=cc["name"], cdebt=c_debt, pdebt=p_debt: open_pay_cc_dialog(cid, cname, cdebt, pdebt) if c_debt > 0 else notify("Bu kartın borcu bulunmuyor! ✨", ACCENT)
                            ),
                        ], spacing=8)
                    ], spacing=10),
                    padding=14,
                    border_radius=14,
                    gradient=ft.LinearGradient(
                        begin=align.top_left,
                        end=align.bottom_right,
                        colors=["#1E293B", "#1E1B4B"]
                    ),
                    border=border.all(1, "#4338CA")
                )
            )

        if not cc_widgets:
            cc_widgets.append(
                ft.Container(
                    content=ft.Row([
                        ft.Icon(Icons.ADD_CARD, color=T["indigo"], size=22),
                        ft.Text("Henüz kredi kartı tanımlanmadı. Toplam ve kullanılabilir limit takibi için ekleyin.", size=12, color=TEXT_MUTED, expand=True)
                    ], spacing=10),
                    padding=14,
                    border_radius=12,
                    bgcolor=CARD_BG,
                    border=border.all(1, T["line"]),
                    on_click=lambda e: open_add_account_modal("Kredi Kartı")
                )
            )

        advice_widgets = [
            ft.Container(
                content=ft.Row([
                    ft.Icon(Icons.AUTO_AWESOME, color="#F59E0B", size=22),
                    ft.Text(adv, size=12.5, color=T["text"], expand=True)
                ], vertical_alignment=ft.CrossAxisAlignment.START),
                padding=10,
                border_radius=10,
                bgcolor=T["card"],
                border=border.all(1, T["line"])
            ) for adv in metrics["advice"]
        ]

        # 3. Özel Yatırım Varlıkları Portföyü (Fon, Hisse, Kripto, Döviz, Altın/Gümüş, Gayrimenkul vb. - Fiyat Takipsiz, Sadece Miktar/Adet)
        custom_invs = get_custom_investments()
        cat_color_map = {k: col for k, _, col, _ in INVESTMENT_CATEGORIES}
        inv_asset_cards = []
        for inv in custom_invs:
            c_col = cat_color_map.get(inv["category"], "#38BDF8")
            inv_asset_cards.append(
                ft.Container(
                    content=ft.Row([
                        ft.Column([
                            ft.Row([
                                ft.Container(
                                    content=ft.Text(inv["category"], size=9.5, color="white", weight=ft.FontWeight.BOLD),
                                    bgcolor=c_col,
                                    padding=pad.symmetric(horizontal=7, vertical=2),
                                    border_radius=6
                                ),
                                ft.Text(inv["name"], size=13.5, weight=ft.FontWeight.BOLD, color=T["text"]),
                            ], spacing=6),
                        ], spacing=2, expand=True),
                        ft.Row([
                            ft.Text(
                                format_asset_quantity(inv["quantity"], inv["unit"]),
                                size=14,
                                weight=ft.FontWeight.BOLD,
                                color=c_col
                            ),
                            ft.IconButton(
                                icon=Icons.EDIT,
                                icon_color=T["muted"],
                                icon_size=16,
                                tooltip="Miktarı / Varlığı Düzenle",
                                on_click=lambda e, item=dict(inv): open_investment_asset_dialog(edit_item=item)
                            ),
                            ft.IconButton(
                                icon=Icons.DELETE_OUTLINE,
                                icon_color=DANGER,
                                icon_size=16,
                                tooltip="Bu Varlığı Sil",
                                on_click=lambda e, iid=inv["id"], iname=inv["name"]: confirm_action(
                                    "Yatırım Varlığını Sil",
                                    f"'{iname}' varlığını portföyünüzden silmek istiyor musunuz?",
                                    lambda: delete_single_investment(iid, iname)
                                )
                            ),
                        ], spacing=0),
                    ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                    padding=pad.symmetric(horizontal=12, vertical=8),
                    border_radius=10,
                    bgcolor=T["card"],
                    border=border.all(1, T["line"])
                )
            )

        if not inv_asset_cards:
            inv_asset_cards.append(
                ft.Container(
                    content=ft.Row([
                        ft.Icon(Icons.ADD_CHART, color=ACCENT, size=20),
                        ft.Text(
                            "Henüz yatırım varlığı eklenmedi. Hisse Senedi (örn. THYAO), Fon, Kripto, Döviz, Eurobond, Altın/Gümüş veya Gayrimenkul eklemek için dokunun.",
                            size=11.5,
                            color=TEXT_MUTED,
                            expand=True
                        )
                    ], spacing=8),
                    padding=12,
                    border_radius=10,
                    bgcolor=T["card"],
                    border=border.all(1, T["line"]),
                    on_click=lambda e: open_investment_asset_dialog()
                )
            )

        active_today = metrics["today"]
        m_name = metrics["month_name"]
        m_total_days = metrics["num_days"]
        rem_days = metrics["remaining_days"]

        return ft.ListView(build_newyear_banner() + [
            ft.Container(
                content=ft.Column([
                    ft.Row([
                        ft.Column([
                            ft.Row([
                                ft.Icon(Icons.CALENDAR_MONTH, color=ACCENT, size=15),
                                ft.Text(f"{format_turkish_date(active_today)} ({m_name}: {m_total_days} Gün)", size=12, color=ACCENT, weight=ft.FontWeight.W_600),
                            ], spacing=4),
                            ft.Text(("🎄 " if IS_NEWYEAR else "") + "Finansal Durumun", size=20, weight=ft.FontWeight.BOLD, color=T["text"]),
                        ], spacing=2),
                        ft.Row([
                            ft.IconButton(
                                icon=Icons.SMART_TOY,
                                icon_color=GOLD,
                                tooltip="FinansKoç Asistan Botu (Sohbet Ederek İşlem Yap)",
                                on_click=open_assistant_chat_modal
                            ),
                            ft.IconButton(
                                icon=Icons.VISIBILITY_OFF if PRIVACY_STATE.get("masked") else Icons.VISIBILITY,
                                icon_color="#F59E0B" if PRIVACY_STATE.get("masked") else T["text"],
                                tooltip="Gizlilik Modu: Tüm Bakiye, Varlık ve İşlem Tutarlarını Gizle / Göster (****)",
                                on_click=toggle_privacy_mode
                            ),
                            theme_toggle_button(),
                            feature_menu_button(),
                            ft.IconButton(
                                icon=Icons.ANALYTICS,
                                icon_color=ACCENT,
                                tooltip="Hesap Dökümü / Ekstre Analizi (Toplu İşle)",
                                on_click=open_statement_analyzer_dialog
                            ),
                            ft.IconButton(
                                icon=Icons.CALENDAR_MONTH,
                                icon_color=T["indigo"],
                                tooltip="Aylık Takvim & Tarih Ayarı",
                                on_click=open_calendar_dialog
                            ),
                            ft.IconButton(
                                icon=Icons.DELETE_SWEEP,
                                icon_color=DANGER,
                                tooltip="Sıfırlama Merkezi (Bölümsel veya Genel)",
                                on_click=lambda e: show_popup(reset_hub_dialog)
                            ),
                            ft.IconButton(
                                icon=Icons.ADD_CARD,
                                icon_color=ACCENT,
                                tooltip="Yeni Hesap veya Kart Tanımla",
                                on_click=lambda e: open_add_account_modal("Banka")
                            ),
                        ], spacing=0)
                    ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                    
                    # AKILLI FİNANS KOÇU & GÜNLÜK HARCAMA LİMİTİ KARTI (MODÜL 2)
                    ft.Container(
                        content=ft.Column([
                            ft.Row([
                                ft.Row([
                                    ft.Icon(Icons.SHIELD_OUTLINED, color=ACCENT if metrics["daily_safe_limit"] > 300 else WARNING, size=20),
                                    ft.Text("AKILLI FİNANS KOÇU • GÜNLÜK HARCAMA LİMİTİ", size=10.5, color=ACCENT if metrics["daily_safe_limit"] > 300 else WARNING, weight=ft.FontWeight.BOLD),
                                ], spacing=6),
                                ft.Container(
                                    content=ft.Text(f"📅 {m_name} ({active_today.day}/{m_total_days}) • {rem_days} Gün Kaldı", size=10.5, color="white", weight=ft.FontWeight.BOLD),
                                    bgcolor="#065F46" if metrics["daily_safe_limit"] > 300 else "#92400E",
                                    padding=pad.symmetric(horizontal=9, vertical=3),
                                    border_radius=10,
                                    on_click=open_calendar_dialog,
                                    tooltip="Takvimi açmak veya tarihi kalibre etmek için dokunun"
                                )
                            ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                            ft.Row([
                                ft.Text(format_tl(metrics["daily_safe_limit"]), size=26, weight=ft.FontWeight.BOLD, color=T["text"]),
                                ft.Container(
                                    content=ft.Text(
                                        "🟢 Güvenli Bölge" if metrics["daily_safe_limit"] > 500 else ("🟡 Kontrollü Harca" if metrics["daily_safe_limit"] > 150 else "🔴 Kritik Limit"),
                                        size=10.5,
                                        color="white",
                                        weight=ft.FontWeight.BOLD
                                    ),
                                    bgcolor="#065F46" if metrics["daily_safe_limit"] > 500 else ("#92400E" if metrics["daily_safe_limit"] > 150 else DANGER),
                                    padding=pad.symmetric(horizontal=8, vertical=4),
                                    border_radius=8
                                )
                            ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                            ft.Container(
                                content=ft.Column([
                                    ft.Row([
                                        ft.Text("💵 Net Nakit & Banka Bakiyesi:", size=11, color=TEXT_MUTED),
                                        ft.Text(format_tl(metrics["liquid_assets"]), size=11.5, weight=ft.FontWeight.BOLD, color=ACCENT),
                                    ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                                    ft.Row([
                                        ft.Text(
                                            f"💳 Bu Ay Ödenecek Kart Borcu" + (f" (Son Ödeme: {metrics['nearest_due_days']}g)" if metrics.get("nearest_due_days") is not None else "") + ":",
                                            size=11,
                                            color=TEXT_MUTED
                                        ),
                                        ft.Text(f"-{format_tl(metrics['total_cc_period_debt'])}", size=11.5, weight=ft.FontWeight.BOLD, color=DANGER if metrics["total_cc_period_debt"] > 0 else TEXT_MUTED),
                                    ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                                    ft.Row([
                                        ft.Text("📅 Bekleyen Otomatik Abonelikler:", size=11, color=TEXT_MUTED),
                                        ft.Text(f"-{format_tl(metrics['upcoming_subs'])}", size=11.5, weight=ft.FontWeight.BOLD, color=WARNING if metrics["upcoming_subs"] > 0 else TEXT_MUTED),
                                    ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                                    ft.Divider(color=T["line"], height=6),
                                    ft.Row([
                                        ft.Text(f"🛡️ Kalan {rem_days} Gün İçin Net Güvenli Bütçe:", size=11, color=T["text"], weight=ft.FontWeight.W_600),
                                        ft.Text(format_tl(metrics["safe_budget"]), size=12, weight=ft.FontWeight.BOLD, color=T["text"]),
                                    ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                                ], spacing=3),
                                padding=10,
                                border_radius=10,
                                bgcolor=T["bg"],
                                border=border.all(1, T["line"])
                            ),
                            ft.Text(
                                "ℹ️ Kredi kartı limiti borçlanma yetkisidir, nakit bakiyeye eklenmez. Günlük limitiniz kalan nakit paranızdan kart dönem borcu ve sabit giderler düşülerek hesaplanır.",
                                size=10.5,
                                color=TEXT_MUTED
                            )
                        ], spacing=8),
                        padding=16,
                        border_radius=16,
                        bgcolor=T["card"],
                        border=border.all(1, T["line"])
                    ),
                ], spacing=12),
                padding=pad.only(left=16, right=16, top=16)
            ),

            # BÖLÜM 1: NAKİT VE BANKA HESAPLARI (TOPLAM BAKİYE)
            ft.Container(
                content=ft.Column([
                    ft.Row([
                        ft.Text("Nakit & Banka Hesaplarım", size=15, weight=ft.FontWeight.BOLD, color=T["text"]),
                        ft.Text(f"Toplam Nakit: {format_tl(metrics['liquid_assets'])}", size=12, color=ACCENT, weight=ft.FontWeight.BOLD)
                    ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                    ft.Row(acc_cards, scroll=ft.ScrollMode.AUTO, spacing=10)
                ], spacing=8),
                padding=pad.symmetric(horizontal=16, vertical=8)
            ),

            # BÖLÜM 1B: AYRI YATIRIM HAVUZU (YATIRIM İÇİN AYRILAN BÜTÇE - HARCAMA BÜTÇESİNDEN AYRI)
            ft.Container(
                content=ft.Container(
                    content=ft.Column([
                        ft.Row([
                            ft.Row([
                                ft.Icon(Icons.SAVINGS, color=T["info"], size=20),
                                ft.Column([
                                    ft.Text("Yatırım İçin Ayrılan Bütçe Havuzu", size=14, weight=ft.FontWeight.BOLD, color=T["text"]),
                                    ft.Text("Ana harcama bütçesinden ve günlük limitten ayrı tutulur", size=10, color=TEXT_MUTED),
                                ], spacing=1),
                            ], spacing=8),
                            ft.Text(format_tl(metrics["investment_pool"]), size=17, weight=ft.FontWeight.BOLD, color=T["info"]),
                        ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                        ft.Row([
                            Button(
                                "➕ Nakitten Havuza Aktar",
                                bgcolor="#0284C7",
                                color="white",
                                expand=True,
                                on_click=lambda e: open_investment_pool_dialog("to_pool")
                            ),
                            Button(
                                "↩️ Havuzdan Nakde Çek",
                                bgcolor=T["line"],
                                color=T["text"],
                                expand=True,
                                on_click=lambda e: open_investment_pool_dialog("to_cash")
                            ),
                        ], spacing=8)
                    ], spacing=10),
                    padding=14,
                    border_radius=14,
                    bgcolor=T["bg"],
                    border=border.all(1, "#0284C7")
                ),
                padding=pad.symmetric(horizontal=16, vertical=4)
            ),

            # BÖLÜM 1C: YATIRIM VARLIKLARIM PORTFÖYÜ (FON, HİSSE, KRİPTO, DÖVİZ, ALTIN/GÜMÜŞ, GAYRİMENKUL VB. - FİYAT TAKİPSİZ, SADECE MİKTAR/ADET)
            ft.Container(
                content=ft.Container(
                    content=ft.Column([
                        ft.Row([
                            ft.Row([
                                ft.Icon(Icons.ADD_CHART, color=ACCENT, size=20),
                                ft.Column([
                                    ft.Text("Yatırım Varlıklarım (Miktar / Adet)", size=14, weight=ft.FontWeight.BOLD, color=T["text"]),
                                    ft.Text("Fiyat takibi yoktur • Hisse, Fon, Kripto, Döviz, Altın vb. adet/miktar listesi", size=10, color=TEXT_MUTED),
                                ], spacing=1),
                            ], spacing=8),
                            Button("➕ Varlık Ekle", bgcolor=ACCENT, color="white", on_click=lambda e: open_investment_asset_dialog()),
                        ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                        ft.Column(inv_asset_cards, spacing=6),
                    ], spacing=10),
                    padding=14,
                    border_radius=14,
                    bgcolor=T["bg"],
                    border=border.all(1, T["line"])
                ),
                padding=pad.symmetric(horizontal=16, vertical=4)
            ),

            # BÖLÜM 2: KREDİ KARTLARIM (LİMİT, GÜNCEL BORÇ VE KALAN LİMİT)
            ft.Container(
                content=ft.Column([
                    ft.Row([
                        ft.Row([
                            ft.Icon(Icons.CREDIT_CARD, color=T["indigo"], size=18),
                            ft.Text("Kredi Kartlarım", size=15, weight=ft.FontWeight.BOLD, color=T["text"]),
                        ], spacing=6),
                        TextButton(
                            "+ Kart Ekle",
                            on_click=lambda e: open_add_account_modal("Kredi Kartı")
                        )
                    ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                    ft.Column(cc_widgets, spacing=10)
                ], spacing=6),
                padding=pad.symmetric(horizontal=16, vertical=4)
            ),

            ft.Container(
                content=ft.Column([
                    ft.Container(
                        content=ft.Row([
                            ft.Row([
                                ft.Icon(Icons.SMART_TOY, color=GOLD, size=24),
                                ft.Column([
                                    ft.Text("🤖 FinansKoç Asistan Botu (Sohbet İle İşlem Yap)", size=13.5, weight=ft.FontWeight.BOLD, color=GOLD),
                                    ft.Text("Menülerde gezmeden yazın: 'Bugün markete 450 TL harcadım', 'Bugün ne kadar harcayabilirim?'", size=10.5, color=T["text"]),
                                ], spacing=1, expand=True),
                            ], spacing=10, expand=True),
                            Button("💬 Sohbeti Aç", bgcolor=GOLD, color="#0F172A", on_click=open_assistant_chat_modal),
                        ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                        padding=12,
                        border_radius=14,
                        bgcolor=T["bg"],
                        border=border.all(1.5, GOLD),
                        on_click=open_assistant_chat_modal
                    ),
                    ft.Row([
                        Button(
                            "➕ İşlem Ekle",
                            bgcolor=PRIMARY,
                            color="white",
                            expand=True,
                            on_click=lambda e: (refresh_account_dropdown(), show_popup(add_transaction_dialog))
                        ),
                        Button(
                            "📷 Kamera Fiş OCR",
                            bgcolor=T["line"],
                            color=T["text"],
                            expand=True,
                            on_click=lambda e: (refresh_account_dropdown(), show_popup(add_transaction_dialog), open_real_camera_and_scan())
                        ),
                    ], spacing=8),
                    Button(
                        "📄 PDF Hesap Dökümü / Ekstre Analizi (Toplu İşle)",
                        bgcolor="#065F46",
                        color="white",
                        on_click=open_statement_analyzer_dialog
                    ),
                    Button(
                        "📈 Aylık Rapor (Grafik • Karşılaştırma • PDF/Excel)",
                        bgcolor="#7C3AED",
                        color="white",
                        on_click=open_monthly_report_dialog
                    ),
                ], spacing=8),
                padding=pad.symmetric(horizontal=16, vertical=4)
            ),

            ft.Container(
                content=ft.Column([
                    ft.Row([
                        ft.Icon(Icons.PSYCHOLOGY, color=PRIMARY, size=22),
                        ft.Text("Koçun Tavsiyeleri & Analiz", size=15, weight=ft.FontWeight.BOLD, color=T["text"]),
                    ]),
                    ft.Column(advice_widgets, spacing=8)
                ], spacing=10),
                padding=pad.all(16)
            ),
        ], spacing=10, expand=True)

    # SEKME 1: İŞLEMLER & TAKSİTLER
    def view_transactions():
        process_due_subscriptions(silent=True)
        conn = get_db()
        cur = conn.cursor()
        cur.execute("""
        SELECT t.*, a.name as acc_name FROM transactions t
        LEFT JOIN accounts a ON t.account_id = a.id
        ORDER BY t.date DESC, t.id DESC
        """)
        rows = cur.fetchall()
        conn.close()

        items = []
        for r in rows:
            is_expense = r["type"] == "Gider"
            amount_color = DANGER if is_expense else ACCENT
            sign = "-" if is_expense else "+"
            
            badge = None
            if "Otomatik Ödeme" in (r["title"] or ""):
                badge = ft.Container(
                    content=ft.Text("⚡ Otomatik Ödeme", size=10, color="#A7F3D0", weight=ft.FontWeight.BOLD),
                    bgcolor="#065F46",
                    padding=pad.symmetric(horizontal=6, vertical=2),
                    border_radius=6
                )
            elif r["total_installments"] > 1:
                badge = ft.Container(
                    content=ft.Text(f"Taksit {r['installment_index']}/{r['total_installments']}", size=10, color="#C7D2FE"),
                    bgcolor="#3730A3",
                    padding=pad.symmetric(horizontal=6, vertical=2),
                    border_radius=6
                )
            elif r["is_shared"]:
                badge = ft.Container(
                    content=ft.Text("Bölüşüldü", size=10, color="#FDE68A"),
                    bgcolor="#854D0E",
                    padding=pad.symmetric(horizontal=6, vertical=2),
                    border_radius=6
                )

            row_header = ft.Row([
                ft.Text(r["title"], size=14, weight=ft.FontWeight.W_600, color=T["text"], expand=True),
                ft.Row([
                    ft.Text(f"{sign}{format_tl(r['amount'])}", size=14, weight=ft.FontWeight.BOLD, color=amount_color),
                    ft.IconButton(
                        icon=Icons.DELETE_OUTLINE,
                        icon_color=TEXT_MUTED,
                        icon_size=18,
                        tooltip="Bu İşlemi Sil",
                        on_click=lambda e, tid=r["id"], ttitle=r["title"], tamt=r["amount"], ttype=r["type"], tacc=r["account_id"]: confirm_action(
                            "İşlemi Sil",
                            f"'{ttitle}' işlemini silmek istiyor musunuz? (Hesap bakiyesi otomatik düzeltilir)",
                            lambda: delete_single_transaction(tid, ttitle, tamt, ttype, tacc)
                        )
                    )
                ], spacing=2)
            ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN)

            sub_info = ft.Row([
                ft.Text(f"{r['date']} • {r['category']} • {r['acc_name'] or 'Genel Hesap'}", size=11, color=TEXT_MUTED),
                badge if badge else ft.Container()
            ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN)

            items.append(
                ft.Container(
                    content=ft.Column([row_header, sub_info], spacing=4),
                    padding=12,
                    border_radius=10,
                    bgcolor=CARD_BG,
                    border=border.all(1, T["line"])
                )
            )

        if not items:
            items.append(
                ft.Container(
                    content=ft.Text("Henüz kaydedilmiş bir işlem yok.", color=TEXT_MUTED, text_align=ft.TextAlign.CENTER),
                    alignment=align.center,
                    padding=40
                )
            )

        return ft.Container(
            content=ft.Column([
                ft.Row([
                    ft.Text(("🎁 " if IS_NEWYEAR else "") + "İşlem & Taksit Geçmişi", size=18, weight=ft.FontWeight.BOLD, color=T["text"], expand=True),
                    ft.Row([
                        ft.IconButton(
                            icon=Icons.VISIBILITY_OFF if PRIVACY_STATE.get("masked") else Icons.VISIBILITY,
                            icon_color="#F59E0B" if PRIVACY_STATE.get("masked") else T["text"],
                            tooltip="Gizlilik Modu (****)",
                            on_click=toggle_privacy_mode
                        ),
                        theme_toggle_button(),
                        feature_menu_button(),
                        ft.IconButton(
                            icon=Icons.ANALYTICS,
                            icon_color=ACCENT,
                            tooltip="Hesap Dökümü / Ekstre Analizi",
                            on_click=open_statement_analyzer_dialog
                        ),
                        ft.IconButton(
                            icon=Icons.DELETE_SWEEP,
                            icon_color=DANGER,
                            tooltip="Sadece İşlemleri Sıfırla",
                            on_click=lambda e: confirm_action("İşlemleri Sıfırla", "Tüm işlem ve taksit geçmişiniz silinecektir. Emin misiniz?", reset_transactions_data)
                        ),
                        ft.IconButton(
                            icon=Icons.ADD,
                            icon_color=PRIMARY,
                            tooltip="Yeni İşlem Ekle",
                            on_click=lambda e: (refresh_account_dropdown(), show_popup(add_transaction_dialog))
                        ),
                    ], spacing=0)
                ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                ft.Row([
                    Button("📄 PDF Ekstre Yükle", bgcolor="#065F46", color="white", expand=True, on_click=open_statement_analyzer_dialog),
                    Button("📷 Kamera Fiş OCR", bgcolor=T["line"], color=T["text"], expand=True, on_click=lambda e: (refresh_account_dropdown(), show_popup(add_transaction_dialog), open_real_camera_and_scan())),
                ], spacing=8),
                Button("📈 Aylık Rapor (Grafik • Karşılaştırma • PDF/Excel)", bgcolor="#7C3AED", color="white", on_click=open_monthly_report_dialog),
                ft.ListView(items, spacing=8, expand=True)
            ], spacing=12, expand=True),
            padding=16,
            expand=True
        )

    # SEKME 2: ABONELİKLER & SABİT GİDERLER (OTOMATİK ÖDEME TAKİPLİ - MODÜL 1)
    def view_subscriptions():
        process_due_subscriptions(silent=True)
        active_d = get_active_date()
        current_ym = active_d.strftime("%Y-%m")
        today_day = active_d.day

        conn = get_db()
        cur = conn.cursor()
        cur.execute("""
            SELECT s.*, a.name as acc_name
            FROM subscriptions s
            LEFT JOIN accounts a ON s.account_id = a.id
            ORDER BY s.billing_day ASC
        """)
        subs = cur.fetchall()
        conn.close()

        total_sub_cost = sum([s["amount"] for s in subs])

        sub_cards = []
        for s in subs:
            b_day = s["billing_day"]
            diff = b_day - today_day
            is_paid_this_month = ("last_paid_month" in s.keys() and s["last_paid_month"] == current_ym)
            acc_label = s["acc_name"] or "Varsayılan Hesap"

            if is_paid_this_month:
                day_badge = ft.Container(
                    content=ft.Text(f"✅ Otomatik Ödendi (Ayın {b_day}'i • {acc_label})", size=10, color="#A7F3D0", weight=ft.FontWeight.BOLD),
                    bgcolor="#065F46",
                    padding=pad.symmetric(horizontal=6, vertical=2),
                    border_radius=6
                )
            elif diff == 0:
                day_badge = ft.Container(content=ft.Text(f"Bugün Kesilecek! ({acc_label})", size=10, color="white"), bgcolor=DANGER, padding=pad.symmetric(horizontal=6, vertical=2), border_radius=6)
            elif 0 < diff <= 3:
                day_badge = ft.Container(content=ft.Text(f"{diff} Gün Kaldı • Ayın {b_day}'i ({acc_label})", size=10, color="white"), bgcolor=WARNING, padding=pad.symmetric(horizontal=6, vertical=2), border_radius=6)
            elif diff < 0:
                day_badge = ft.Container(content=ft.Text(f"Ödendi (Ayın {b_day}'i • {acc_label})", size=10, color=TEXT_MUTED), bgcolor=T["line"], padding=pad.symmetric(horizontal=6, vertical=2), border_radius=6)
            else:
                day_badge = ft.Container(content=ft.Text(f"{diff} Gün Sonra • Ayın {b_day}'i ({acc_label})", size=10, color=T["muted"]), bgcolor=T["card"], border=border.all(1, T["card_border"]), padding=pad.symmetric(horizontal=6, vertical=2), border_radius=6)

            sub_cards.append(
                ft.Container(
                    content=ft.Row([
                        ft.Column([
                            ft.Text(s["name"], size=15, weight=ft.FontWeight.BOLD, color=T["text"]),
                            day_badge
                        ], spacing=6, expand=True),
                        ft.Row([
                            ft.Text(format_tl(s["amount"]), size=15, weight=ft.FontWeight.BOLD, color=T["text"]),
                            ft.IconButton(
                                icon=Icons.DELETE_OUTLINE,
                                icon_color=TEXT_MUTED,
                                icon_size=18,
                                tooltip="Bu Aboneliği Sil",
                                on_click=lambda e, sid=s["id"], sname=s["name"]: confirm_action("Aboneliği Sil", f"'{sname}' aboneliğini silmek istiyor musunuz?", lambda: delete_single_subscription(sid, sname))
                            )
                        ], spacing=4)
                    ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                    padding=14,
                    border_radius=12,
                    bgcolor=CARD_BG,
                    border=border.all(1, T["line"])
                )
            )

        return ft.Container(
            content=ft.Column([
                ft.Row([
                    ft.Text(("🔔 " if IS_NEWYEAR else "") + "Otomatik Abonelik Takibi", size=18, weight=ft.FontWeight.BOLD, color=T["text"], expand=True),
                    ft.Row([
                        ft.IconButton(
                            icon=Icons.VISIBILITY_OFF if PRIVACY_STATE.get("masked") else Icons.VISIBILITY,
                            icon_color="#F59E0B" if PRIVACY_STATE.get("masked") else T["text"],
                            tooltip="Gizlilik Modu (****)",
                            on_click=toggle_privacy_mode
                        ),
                        theme_toggle_button(),
                        feature_menu_button(),
                        ft.IconButton(
                            icon=Icons.DELETE_SWEEP,
                            icon_color=DANGER,
                            tooltip="Sadece Abonelikleri Sıfırla",
                            on_click=lambda e: confirm_action("Abonelikleri Sıfırla", "Tüm abonelik ve sabit giderleriniz silinecektir. Emin misiniz?", reset_subscriptions_data)
                        ),
                        ft.IconButton(
                            icon=Icons.ADD,
                            icon_color=PRIMARY,
                            tooltip="Yeni Abonelik Ekle",
                            on_click=open_add_sub_dialog
                        ),
                    ], spacing=0)
                ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                
                ft.Container(
                    content=ft.Column([
                        ft.Row([
                            ft.Column([
                                ft.Text("Aylık Otomatik Fatura & Abonelik Yükü", size=12, color=TEXT_MUTED),
                                ft.Text(format_tl(total_sub_cost), size=22, weight=ft.FontWeight.BOLD, color="#F59E0B")
                            ]),
                            ft.Icon(Icons.CALENDAR_MONTH, size=32, color="#F59E0B")
                        ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                        ft.Text(
                            "⚡ Ödeme günü gelen abonelikler seçili hesabınızdan otomatik düşülür ve işlem geçmişine 'Otomatik Ödeme' olarak kaydedilir.",
                            size=11,
                            color=ACCENT
                        )
                    ], spacing=6),
                    padding=14,
                    border_radius=12,
                    bgcolor=T["card"],
                    border=border.all(1, T["line"])
                ),
                
                ft.Text("Takip Edilen Servisler", size=14, weight=ft.FontWeight.W_600, color=TEXT_MUTED),
                ft.ListView(sub_cards, spacing=8, expand=True)
            ], spacing=12, expand=True),
            padding=16,
            expand=True
        )

    # SEKME 3: HESAP BÖLÜŞÜMÜ & ALACAK/VERECEK
    def view_debts():
        conn = get_db()
        cur = conn.cursor()
        cur.execute("SELECT * FROM receivables ORDER BY is_collected ASC, id DESC")
        rec_list = cur.fetchall()
        conn.close()

        total_receivable = sum([r["amount"] for r in rec_list if not r["is_collected"]])

        def mark_collected(rec_id):
            conn = get_db()
            cur = conn.cursor()
            cur.execute("UPDATE receivables SET is_collected = 1 WHERE id = ?", (rec_id,))
            conn.commit()
            conn.close()
            notify("Alacak tahsil edildi olarak işaretlendi! 💰", ACCENT)
            render_current_view()
            page.update()

        cards = []
        for r in rec_list:
            is_done = bool(r["is_collected"])
            cards.append(
                ft.Container(
                    content=ft.Row([
                        ft.Column([
                            ft.Text(r["title"], size=14, weight=ft.FontWeight.BOLD, color=T["text"] if not is_done else TEXT_MUTED),
                            ft.Text(f"Kişi: {r['person_name']} • {r['date']}", size=11, color=TEXT_MUTED)
                        ], spacing=4, expand=True),
                        ft.Row([
                            ft.Text(format_tl(r["amount"]), size=14, weight=ft.FontWeight.BOLD, color=ACCENT if not is_done else TEXT_MUTED),
                            ft.IconButton(
                                icon=Icons.CHECK_CIRCLE if is_done else Icons.RADIO_BUTTON_UNCHECKED,
                                icon_color=ACCENT if is_done else T["muted"],
                                tooltip="Tahsil Edildi" if is_done else "Tahsil Et",
                                on_click=lambda e, rid=r["id"]: mark_collected(rid) if not is_done else None
                            ),
                            ft.IconButton(
                                icon=Icons.DELETE_OUTLINE,
                                icon_color=TEXT_MUTED,
                                icon_size=18,
                                tooltip="Bu Kaydı Sil",
                                on_click=lambda e, rid=r["id"], rtitle=r["title"]: confirm_action("Kaydı Sil", f"'{rtitle}' alacak kaydını silmek istiyor musunuz?", lambda: delete_single_receivable(rid, rtitle))
                            )
                        ], spacing=0)
                    ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                    padding=12,
                    border_radius=10,
                    bgcolor=CARD_BG if not is_done else T["card_alt"],
                    border=border.all(1, T["line"])
                )
            )

        if not cards:
            cards.append(
                ft.Container(
                    content=ft.Text("Bekleyen alacak kaydı bulunmuyor.", color=TEXT_MUTED, text_align=ft.TextAlign.CENTER),
                    alignment=align.center,
                    padding=40
                )
            )

        return ft.Container(
            content=ft.Column([
                ft.Row([
                    ft.Text(("🥂 " if IS_NEWYEAR else "") + "Ortak Harcama & Alacak Takibi", size=18, weight=ft.FontWeight.BOLD, color=T["text"], expand=True),
                    ft.Row([
                        ft.IconButton(
                            icon=Icons.VISIBILITY_OFF if PRIVACY_STATE.get("masked") else Icons.VISIBILITY,
                            icon_color="#F59E0B" if PRIVACY_STATE.get("masked") else T["text"],
                            tooltip="Gizlilik Modu (****)",
                            on_click=toggle_privacy_mode
                        ),
                        theme_toggle_button(),
                        feature_menu_button(),
                        ft.IconButton(
                            icon=Icons.DELETE_SWEEP,
                            icon_color=DANGER,
                            tooltip="Sadece Alacakları Sıfırla",
                            on_click=lambda e: confirm_action("Alacakları Sıfırla", "Tüm ortak harcama ve alacak kayıtları silinecektir. Emin misiniz?", reset_receivables_data)
                        )
                    ], spacing=0)
                ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                
                ft.Container(
                    content=ft.Row([
                        ft.Column([
                            ft.Text("Bekleyen Toplam Alacağın", size=12, color=TEXT_MUTED),
                            ft.Text(format_tl(total_receivable), size=22, weight=ft.FontWeight.BOLD, color=ACCENT)
                        ]),
                        ft.Icon(Icons.HANDSHAKE, size=32, color=ACCENT)
                    ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                    padding=14,
                    border_radius=12,
                    bgcolor=T["card"],
                    border=border.all(1, T["line"])
                ),
                
                ft.Text("Bölüşülen Hesaplar", size=14, weight=ft.FontWeight.W_600, color=TEXT_MUTED),
                ft.ListView(cards, spacing=8, expand=True)
            ], spacing=12, expand=True),
            padding=16,
            expand=True
        )

    # SEKME 4: BİRİKİM HEDEFLERİ
    # ==========================================
    # KRİPTO CÜZDAN İZLEME ARAYÜZÜ (sadece okuma: adres girilir, para gönderilemez)
    # ==========================================
    _crypto_state = {"refreshing": False, "auto_done": False, "detail_id": None}
    CRYPTO_NET_SHORT = {"btc": "Bitcoin", "evm": "EVM • 6 ağ", "sol": "Solana", "tron": "Tron"}
    CRYPTO_NET_ICON = {"btc": (Icons.CURRENCY_BITCOIN, "#F7931A"), "evm": (Icons.TOKEN, "#627EEA"),
                       "sol": (Icons.BLUR_ON, "#9945FF"), "tron": (Icons.CHANGE_HISTORY, "#EF0027")}

    crypto_detect_text = ft.Text("Desteklenen: Bitcoin, Ethereum/BNB/Polygon/Avalanche/Arbitrum/Base (0x…), Solana, Tron",
                                 size=10.5, color=TEXT_MUTED)
    crypto_label_field = ft.TextField(label="Cüzdan Adı (isteğe bağlı)", hint_text="Örn: MetaMask, Trust Wallet, Ledger",
                                      border_radius=10, text_size=13, color=T["text"])

    def _on_crypto_addr_change(e=None):
        addr = (crypto_addr_field.value or "").strip()
        crypto_addr_field.error_text = None
        if not addr:
            crypto_detect_text.value = "Desteklenen: Bitcoin, Ethereum/BNB/Polygon/Avalanche/Arbitrum/Base (0x…), Solana, Tron"
            crypto_detect_text.color = TEXT_MUTED
        elif looks_like_secret(addr):
            crypto_detect_text.value = "⛔ Bu bir GİZLİ ANAHTAR / KURTARMA İFADESİ gibi görünüyor. Bunu hiçbir uygulamaya girme!"
            crypto_detect_text.color = DANGER
        else:
            net = detect_crypto_network(addr)
            if net:
                crypto_detect_text.value = f"✅ Algılanan ağ: {CRYPTO_NETWORK_LABELS[net]}"
                crypto_detect_text.color = ACCENT
            else:
                crypto_detect_text.value = "⚠️ Adres biçimi tanınmadı. Cüzdan uygulamandaki 'Al / Receive' adresini kopyala."
                crypto_detect_text.color = WARNING
        try:
            page.update()
        except Exception:
            pass

    crypto_addr_field = ft.TextField(label="Herkese Açık Cüzdan Adresi", hint_text="0x…, bc1…, T…, veya Solana adresi",
                                     border_radius=10, text_size=12.5, color=T["text"], on_change=_on_crypto_addr_change)

    def refresh_crypto_wallets(ids=None, silent=False):
        if _crypto_state["refreshing"]:
            return
        wallets = [w for w in get_crypto_wallets() if not ids or w["id"] in ids]
        if not wallets:
            return
        _crypto_state["refreshing"] = True
        if not silent:
            try:
                render_current_view()
                page.update()
            except Exception:
                pass

        def work():
            ok, fail = 0, 0
            for w in wallets:
                try:
                    res = refresh_wallet_values(w["address"], w["network"])
                    store_crypto_wallet_result(w["id"], result=res)
                    ok += 1
                except Exception as ex:
                    store_crypto_wallet_result(w["id"], error=ex)
                    fail += 1
            _crypto_state["refreshing"] = False
            try:
                render_current_view()
                if _crypto_state.get("detail_id") and getattr(crypto_detail_dialog, "open", False):
                    _fill_crypto_detail(_crypto_state["detail_id"])
                if not silent:
                    if fail and not ok:
                        notify("📡 Kripto bakiyeleri alınamadı. İnternet bağlantını kontrol et; son kayıtlı değerler gösteriliyor.", WARNING)
                    else:
                        notify(f"🪙 {ok} kripto cüzdan güncellendi." + (f" ({fail} tanesi alınamadı)" if fail else ""))
                page.update()
            except Exception:
                pass

        _run_bg(work)

    def save_crypto_wallet_click(e=None):
        addr = (crypto_addr_field.value or "").strip()
        if looks_like_secret(addr):
            crypto_addr_field.value = ""
            crypto_addr_field.error_text = "Gizli anahtar / kurtarma ifadesi kaydedilmez. Sadece herkese açık adresi gir."
            page.update()
            return
        net = detect_crypto_network(addr)
        if not net:
            crypto_addr_field.error_text = "Geçerli bir Bitcoin, 0x (EVM), Solana veya Tron adresi gir."
            page.update()
            return
        label = (crypto_label_field.value or "").strip() or f"{CRYPTO_NET_SHORT[net].split(' •')[0]} Cüzdanım"
        try:
            wid = save_crypto_wallet(label, addr, net)
        except Exception as ex:
            crypto_addr_field.error_text = f"Kaydedilemedi: {ex}"
            page.update()
            return
        if wid is None:
            crypto_addr_field.error_text = "Bu adres zaten ekli."
            page.update()
            return
        close_popup(add_crypto_dialog)
        notify(f"🔗 '{label}' bağlandı. Bakiye çekiliyor...")
        refresh_crypto_wallets([wid])

    add_crypto_dialog = ft.AlertDialog(
        title=ft.Row([ft.Icon(Icons.LINK, color=ACCENT, size=20),
                      ft.Text("Kripto Cüzdan Bağla", size=15, weight=ft.FontWeight.BOLD, color=T["text"])], spacing=8),
        content=ft.Container(width=350, content=ft.Column([
            ft.Container(
                content=ft.Row([
                    ft.Icon(Icons.SHIELD, color=ACCENT, size=18),
                    ft.Text("Sadece izleme: yalnızca HERKESE AÇIK adresini gir. FinansKoç bakiyeni görür ama para "
                            "gönderemez. 12/24 kelimelik kurtarma ifadeni veya gizli anahtarını ASLA isteme/girme.",
                            size=10.5, color=T["text2"], expand=True),
                ], spacing=8, vertical_alignment=ft.CrossAxisAlignment.START),
                padding=8, border_radius=10, bgcolor=T["bg"], border=border.all(1, T["line"]),
            ),
            crypto_label_field,
            crypto_addr_field,
            crypto_detect_text,
            ft.Text("İpucu: Cüzdan uygulamanda 'Al / Receive' bölümündeki adresi kopyalayıp yapıştır. "
                    "0x… adresi tek seferde Ethereum, BNB Chain, Polygon, Avalanche, Arbitrum ve Base ağlarında taranır "
                    "(yerel coin + USDT/USDC).", size=10, color=TEXT_MUTED),
        ], spacing=8, tight=True, scroll=ft.ScrollMode.AUTO)),
        actions=[
            TextButton("İptal", on_click=lambda e: close_popup(add_crypto_dialog)),
            Button("Bağla", bgcolor=ACCENT, color="white", on_click=save_crypto_wallet_click),
        ],
    )

    def open_add_crypto_dialog(e=None):
        crypto_label_field.value = ""
        crypto_addr_field.value = ""
        crypto_addr_field.error_text = None
        _on_crypto_addr_change()
        show_popup(add_crypto_dialog)

    crypto_detail_title = ft.Text("", size=15, weight=ft.FontWeight.BOLD, color=T["text"])
    crypto_detail_body = ft.Column([], spacing=6, tight=True, scroll=ft.ScrollMode.AUTO)

    def _fill_crypto_detail(wid):
        w = next((x for x in get_crypto_wallets() if x["id"] == wid), None)
        if not w:
            return
        icon, col = CRYPTO_NET_ICON.get(w["network"], (Icons.TOKEN, ACCENT))
        crypto_detail_title.value = w["label"]
        rows = [
            ft.Row([ft.Icon(icon, color=col, size=16),
                    ft.Text(CRYPTO_NETWORK_LABELS.get(w["network"], w["network"]), size=11, color=TEXT_MUTED, expand=True)], spacing=6),
            ft.Text(w["address"], size=10.5, color=T["text2"], selectable=True),
            ft.Divider(color=T["line"], height=6),
        ]
        hs = [h for h in (w.get("holdings") or []) if (h.get("amount") or 0) > 0]
        if not hs:
            rows.append(ft.Text("Bu adreste şu an bakiye görünmüyor." if w.get("updated_at") else "Henüz güncellenmedi.",
                                size=12, color=TEXT_MUTED))
        for h in hs:
            val = h.get("value_try")
            rows.append(ft.Container(
                content=ft.Row([
                    ft.Column([
                        ft.Text(format_crypto_amount(h["amount"], h["symbol"]), size=13, weight=ft.FontWeight.BOLD, color=T["text"]),
                        ft.Text(h.get("chain", ""), size=10, color=TEXT_MUTED),
                    ], spacing=0, expand=True),
                    ft.Text(format_tl(val) if val is not None else "fiyat yok", size=12.5, color=ACCENT, weight=ft.FontWeight.BOLD),
                ]),
                padding=pad.symmetric(horizontal=10, vertical=6), border_radius=10, bgcolor=T["bg"],
            ))
        rows.append(ft.Divider(color=T["line"], height=6))
        rows.append(ft.Row([ft.Text("Toplam", size=13, weight=ft.FontWeight.BOLD, color=T["text"]),
                            ft.Text(format_tl(w.get("total_try") or 0), size=15, weight=ft.FontWeight.BOLD, color=ACCENT)],
                           alignment=ft.MainAxisAlignment.SPACE_BETWEEN))
        info = f"Son güncelleme: {w['updated_at']}" if w.get("updated_at") else "Son güncelleme: —"
        if _crypto_state["refreshing"]:
            info = "🔄 Güncelleniyor..."
        rows.append(ft.Text(info, size=10.5, color=TEXT_MUTED))
        if w.get("last_error"):
            rows.append(ft.Text("⚠️ Son denemede bakiye alınamadı (internet / servis). Gösterilen değer son başarılı güncellemeye ait.",
                                size=10.5, color=WARNING))
        crypto_detail_body.controls = rows
        try:
            page.update()
        except Exception:
            pass

    def _delete_current_crypto():
        wid = _crypto_state.get("detail_id")
        if wid:
            delete_crypto_wallet(wid)
            _crypto_state["detail_id"] = None
            notify("🗑️ Kripto cüzdan bağlantısı kaldırıldı (cüzdanın ve paran etkilenmez).")

    def _ask_delete_crypto(e=None):
        close_popup(crypto_detail_dialog, reset=False)
        confirm_action("Cüzdan Bağlantısını Kaldır",
                       "Bu adres FinansKoç'tan kaldırılacak. Cüzdanındaki kripto paralar etkilenmez. Devam edilsin mi?",
                       _delete_current_crypto)

    crypto_detail_dialog = ft.AlertDialog(
        title=ft.Row([ft.Icon(Icons.ACCOUNT_BALANCE_WALLET, color=ACCENT, size=20), crypto_detail_title], spacing=8),
        content=ft.Container(width=350, height=380, content=crypto_detail_body),
        actions=[
            TextButton("Kaldır", on_click=_ask_delete_crypto),
            TextButton("🔄 Güncelle", on_click=lambda e: refresh_crypto_wallets([_crypto_state["detail_id"]])),
            TextButton("Kapat", on_click=lambda e: close_popup(crypto_detail_dialog, reset=False)),
        ],
    )

    def open_crypto_detail(wid):
        _crypto_state["detail_id"] = wid
        _fill_crypto_detail(wid)
        show_popup(crypto_detail_dialog)

    def _crypto_needs_auto_refresh(wallets) -> bool:
        if _crypto_state["auto_done"] or not wallets:
            return False
        for w in wallets:
            try:
                t = datetime.datetime.strptime(w.get("updated_at") or "", "%d.%m.%Y %H:%M")
                if (datetime.datetime.now() - t).total_seconds() > 900:
                    return True
            except Exception:
                return True
        return False

    def build_crypto_card():
        wallets = get_crypto_wallets()
        total = sum(float(w.get("total_try") or 0) for w in wallets)
        if _crypto_needs_auto_refresh(wallets):
            _crypto_state["auto_done"] = True
            refresh_crypto_wallets(silent=True)
        rows = []
        for w in wallets:
            icon, col = CRYPTO_NET_ICON.get(w["network"], (Icons.TOKEN, ACCENT))
            if _crypto_state["refreshing"]:
                right = ft.ProgressRing(width=14, height=14, stroke_width=2, color=ACCENT)
            elif not w.get("updated_at"):
                right = ft.Text("bekliyor", size=11, color=TEXT_MUTED)
            else:
                right = ft.Text(format_tl(w.get("total_try") or 0), size=13.5, weight=ft.FontWeight.BOLD,
                                color=WARNING if w.get("last_error") else ACCENT)
            rows.append(ft.Container(
                content=ft.Row([
                    ft.Icon(icon, color=col, size=20),
                    ft.Column([
                        ft.Text(w["label"], size=13, weight=ft.FontWeight.BOLD, color=T["text"]),
                        ft.Text(f"{short_address(w['address'])} • {CRYPTO_NET_SHORT.get(w['network'], '')}", size=10, color=TEXT_MUTED),
                    ], spacing=0, expand=True),
                    right,
                    ft.Icon(Icons.CHEVRON_RIGHT, color=TEXT_MUTED, size=16),
                ], spacing=8),
                padding=pad.symmetric(horizontal=10, vertical=7), border_radius=10, bgcolor=T["bg"],
                on_click=lambda e, wid=w["id"]: open_crypto_detail(wid),
            ))
        if not wallets:
            rows.append(ft.Text("Kripto cüzdanın varsa herkese açık adresini ekle; bakiye ve TL karşılığı otomatik gelsin. "
                                "Gizli anahtar gerekmez.", size=11, color=TEXT_MUTED))
        last = [w.get("updated_at") for w in wallets if w.get("updated_at")]
        sub = ("🔄 Güncelleniyor..." if _crypto_state["refreshing"]
               else (f"{len(wallets)} cüzdan • son güncelleme {last[-1]}" if last else "Sadece izleme • internet gerekir"))
        return ft.Container(
            content=ft.Column([
                ft.Row([
                    ft.Column([
                        ft.Text("🪙 Kripto Cüzdanlarım", size=13, weight=ft.FontWeight.BOLD, color=T["text"]),
                        ft.Text(sub, size=10, color=TEXT_MUTED),
                    ], spacing=0, expand=True),
                    ft.Text(format_tl(total), size=16, weight=ft.FontWeight.BOLD, color=ACCENT) if wallets else ft.Container(),
                ]),
                ft.Column(rows, spacing=6),
                ft.Row([
                    Button("🔗 Cüzdan Bağla", bgcolor=ACCENT, color="white", on_click=open_add_crypto_dialog),
                    Button("🔄 Güncelle", bgcolor=T["line"], color=T["text"],
                           on_click=lambda e: refresh_crypto_wallets()) if wallets else ft.Container(),
                ], spacing=8),
            ], spacing=8),
            padding=12, border_radius=12, bgcolor=T["card"], border=border.all(1, T["line"]),
        )

    def view_savings():
        conn = get_db()
        cur = conn.cursor()
        cur.execute("SELECT * FROM savings_goals ORDER BY id DESC")
        goals = cur.fetchall()
        conn.close()

        def open_deposit(gid):
            active_goal_id["id"] = gid
            show_popup(deposit_goal_dialog)

        goal_cards = []
        for g in goals:
            ratio = min(1.0, g["current_amount"] / g["target_amount"]) if g["target_amount"] > 0 else 0.0
            percent = int(ratio * 100)
            is_completed = percent >= 100

            goal_cards.append(
                ft.Container(
                    content=ft.Column([
                        ft.Row([
                            ft.Row([
                                ft.Icon(Icons.SAVINGS, color=ACCENT if is_completed else PRIMARY, size=24),
                                ft.Text(g["title"], size=16, weight=ft.FontWeight.BOLD, color=T["text"])
                            ], spacing=8),
                            ft.Row([
                                ft.Container(
                                    content=ft.Text(f"%{percent}", size=12, color="white", weight=ft.FontWeight.BOLD),
                                    bgcolor=ACCENT if is_completed else PRIMARY,
                                    padding=pad.symmetric(horizontal=8, vertical=3),
                                    border_radius=10
                                ),
                                ft.IconButton(
                                    icon=Icons.RESTART_ALT,
                                    icon_color=WARNING,
                                    icon_size=18,
                                    tooltip="Bu Hedefin Birikimini Sıfırla (0 ₺ Yap)",
                                    on_click=lambda e, gid=g["id"], gtitle=g["title"]: confirm_action("Hedef Birikimini Sıfırla", f"'{gtitle}' hedefinde biriken tutarı 0,00 ₺ olarak sıfırlamak istiyor musunuz?", lambda: reset_single_goal_progress(gid, gtitle))
                                ),
                                ft.IconButton(
                                    icon=Icons.DELETE_OUTLINE,
                                    icon_color=DANGER,
                                    icon_size=18,
                                    tooltip="Bu Hedefi Sil",
                                    on_click=lambda e, gid=g["id"], gtitle=g["title"]: confirm_action("Hedefi Sil", f"'{gtitle}' hedefini tamamen silmek istiyor musunuz?", lambda: delete_single_goal(gid, gtitle))
                                ),
                            ], spacing=0)
                        ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                        
                        ft.ProgressBar(value=ratio, color=ACCENT if is_completed else PRIMARY, bgcolor=T["line"]),
                        
                        ft.Row([
                            ft.Text(f"Biriken: {format_tl(g['current_amount'])}", size=12, color=TEXT_MUTED),
                            ft.Text(f"Hedef: {format_tl(g['target_amount'])}", size=12, color=TEXT_MUTED),
                        ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                        
                        Button(
                            "Hedefe Para Ekle" if not is_completed else "🎉 Tamamlandı!",
                            icon=Icons.ADD if not is_completed else Icons.CHECK,
                            bgcolor=T["line"] if not is_completed else "#065F46",
                            color=T["text"] if not is_completed else "white",
                            on_click=lambda e, gid=g["id"]: open_deposit(gid) if not is_completed else None
                        )
                    ], spacing=10),
                    padding=16,
                    border_radius=14,
                    bgcolor=CARD_BG,
                    border=border.all(1, T["line"])
                )
            )

        if not goal_cards:
            goal_cards.append(
                ft.Container(
                    content=ft.Text("Henüz birikim hedefi eklenmedi.", color=TEXT_MUTED, text_align=ft.TextAlign.CENTER),
                    alignment=align.center,
                    padding=40
                )
            )

        custom_invs = get_custom_investments()
        cat_color_map = {k: col for k, _, col, _ in INVESTMENT_CATEGORIES}
        inv_rows_ui = []
        for inv in custom_invs:
            c_col = cat_color_map.get(inv["category"], "#38BDF8")
            inv_rows_ui.append(
                ft.Container(
                    content=ft.Row([
                        ft.Column([
                            ft.Row([
                                ft.Container(
                                    content=ft.Text(inv["category"], size=9.5, color="white", weight=ft.FontWeight.BOLD),
                                    bgcolor=c_col,
                                    padding=pad.symmetric(horizontal=7, vertical=2),
                                    border_radius=6
                                ),
                                ft.Text(inv["name"], size=13.5, weight=ft.FontWeight.BOLD, color=T["text"]),
                            ], spacing=6),
                        ], spacing=2, expand=True),
                        ft.Row([
                            ft.Text(format_asset_quantity(inv["quantity"], inv["unit"]), size=14, weight=ft.FontWeight.BOLD, color=c_col),
                            ft.IconButton(
                                icon=Icons.EDIT,
                                icon_color=T["muted"],
                                icon_size=16,
                                tooltip="Varlığı / Miktarı Düzenle",
                                on_click=lambda e, item=dict(inv): open_investment_asset_dialog(edit_item=item)
                            ),
                            ft.IconButton(
                                icon=Icons.DELETE_OUTLINE,
                                icon_color=DANGER,
                                icon_size=16,
                                tooltip="Bu Varlığı Sil",
                                on_click=lambda e, iid=inv["id"], iname=inv["name"]: confirm_action(
                                    "Yatırım Varlığını Sil",
                                    f"'{iname}' varlığını portföyünüzden silmek istiyor musunuz?",
                                    lambda: delete_single_investment(iid, iname)
                                )
                            ),
                        ], spacing=0),
                    ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                    padding=pad.symmetric(horizontal=10, vertical=6),
                    border_radius=10,
                    bgcolor=T["bg"],
                    border=border.all(1, T["line"])
                )
            )

        if not inv_rows_ui:
            inv_rows_ui.append(
                ft.Container(
                    content=ft.Text(
                        "Henüz yatırım varlığı eklenmedi. '➕ Varlık Ekle' butonuyla Fon, Hisse (örn. THYAO), Kripto, Döviz, Eurobond, Altın/Gümüş veya Gayrimenkul ekleyebilirsiniz.",
                        size=11.5,
                        color=TEXT_MUTED
                    ),
                    padding=8
                )
            )

        inv_pool_bal = get_investment_pool_balance()

        return ft.Container(
            content=ft.Column([
                ft.Row([
                    ft.Text(("⭐ " if IS_NEWYEAR else "") + "Yatırım Portföyü & Birikim", size=17.5, weight=ft.FontWeight.BOLD, color=T["text"], expand=True),
                    ft.Row([
                        ft.IconButton(
                            icon=Icons.VISIBILITY_OFF if PRIVACY_STATE.get("masked") else Icons.VISIBILITY,
                            icon_color="#F59E0B" if PRIVACY_STATE.get("masked") else T["text"],
                            tooltip="Gizlilik Modu (****)",
                            on_click=toggle_privacy_mode
                        ),
                        theme_toggle_button(),
                        feature_menu_button(),
                        ft.IconButton(
                            icon=Icons.DELETE_SWEEP,
                            icon_color=DANGER,
                            tooltip="Tüm Hedefleri Sıfırla",
                            on_click=lambda e: confirm_action("Tüm Hedefleri Sıfırla", "Tüm birikim hedefleriniz silinecektir. Emin misiniz?", reset_goals_data)
                        ),
                        ft.IconButton(
                            icon=Icons.ADD,
                            icon_color=PRIMARY,
                            tooltip="Yeni Birikim Hedefi Ekle",
                            on_click=lambda e: show_popup(add_goal_dialog)
                        ),
                    ], spacing=0)
                ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),

                # YATIRIM HAVUZU VE ÖZEL YATIRIM VARLIKLARI PORTFÖY KARTI
                ft.Container(
                    content=ft.Column([
                        ft.Row([
                            ft.Column([
                                ft.Text("💼 Yatırım İçin Ayrılan Bütçe Havuzu", size=12, color=T["info"], weight=ft.FontWeight.BOLD),
                                ft.Text("Ana hesaptan düşülerek yatırım için ayrılan nakit havuzu", size=10, color=TEXT_MUTED),
                                ft.Text(format_tl(inv_pool_bal), size=18, weight=ft.FontWeight.BOLD, color=T["text"]),
                            ], spacing=1, expand=True),
                            ft.Column([
                                Button("➕ Havuza Aktar", bgcolor="#0284C7", color="white", on_click=lambda e: open_investment_pool_dialog("to_pool")),
                                Button("↩️ Nakde Çek", bgcolor=T["line"], color=T["text"], on_click=lambda e: open_investment_pool_dialog("to_cash")),
                            ], spacing=4),
                        ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                        ft.Divider(color=T["line"], height=8),
                        ft.Row([
                            ft.Text("📈 Yatırım Varlıklarım (Miktar / Adet)", size=13, weight=ft.FontWeight.BOLD, color=T["text"]),
                            Button("➕ Varlık Ekle", bgcolor=ACCENT, color="white", on_click=lambda e: open_investment_asset_dialog()),
                        ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                        ft.Column(inv_rows_ui, spacing=6),
                    ], spacing=8),
                    padding=12,
                    border_radius=12,
                    bgcolor=T["card"],
                    border=border.all(1, T["line"])
                ),

                build_crypto_card(),

                ft.Text("Birikim Hedeflerim", size=14, weight=ft.FontWeight.BOLD, color=T["text"]),
                ft.Column(goal_cards, spacing=10),
            ], spacing=10, expand=True, scroll=ft.ScrollMode.AUTO),
            padding=16,
            expand=True
        )

    # SEKME 5: FİNANSKOÇ ASİSTAN BOTU (TAM EKRAN SOHBET PANELİ - #D4AF37 ŞAMPANYA ALTINI & KOYU TEMA)
    tab_chat_input = ft.TextField(
        hint_text="Türkçe komut yazın (Örn: Bugün markete 450 TL harcadım)...",
        border_radius=12,
        bgcolor=T["bg"],
        border_color=GOLD,
        focused_border_color=GOLD,
        color=T["text"],
        text_size=13.5,
        expand=True,
    )

    def on_tab_chat_submit(e=None):
        txt = (tab_chat_input.value or "").strip()
        if not txt:
            return
        tab_chat_input.value = ""
        handle_send_assistant_command(txt, from_modal=False)

    tab_chat_input.on_submit = on_tab_chat_submit

    def view_assistant():
        bubbles = build_assistant_bubble_list()
        quick_prompts = ([
            ("🎁 800₺ Yılbaşı Hediyesi", "Bugün yılbaşı hediyesi için 800 TL harcadım"),
            ("🎄 Yılbaşı Fonu Hedefi", "20.000 TL Yılbaşı Fonu birikim hedefi ekle"),
        ] if IS_NEWYEAR else []) + [
            ("🛒 450₺ Market", "Bugün markete 450 TL harcadım"),
            ("💰 25.000₺ Maaş", "Maaştan 25.000 TL gelir ekle"),
            ("🤝 Ortak Yemek Bölüş", "Ahmet ile 1.200 TL ortak yemek harcadık"),
            ("🤝 500₺ Alacak Ekle", "Burak'tan 500 TL alacak ekle"),
            ("🎯 Tatil Hedefi Aç", "50.000 TL Tatil birikim hedefi ekle"),
            ("🎯 Hedefe 2.500₺ Ekle", "Tatil hedefine 2.500 TL birikim ekle"),
            ("💳 1.200₺ Kart", "Garanti kartıma 1.200 TL harcama yaz"),
            ("❓ Kart Borcum?", "Kart borcum ne kadar?"),
            ("📅 Spotify Abonelik", "Her ayın 15'inde 200 TL Spotify aboneliği ekle"),
            ("💼 3.000₺ Yatırıma", "Ana hesaptan yatırıma 3.000 TL aktar"),
            ("🪙 5 Gr Altın", "Portföyüme 5 gram altın ekle"),
            ("📈 2 THYAO Hisse", "2 adet THYAO hissesi ekle"),
            ("🪙 Kripto Cüzdanım?", "Kripto cüzdanım ne kadar?"),
            ("🛡️ Günlük Limitim?", "Bugün ne kadar harcayabilirim?"),
            ("💵 Nakit Bakiyem?", "Nakit bakiyem ne kadar?"),
            ("🔒 Bakiyeleri Gizle", "Bakiyeleri gizle"),
            ("👁️ Gizliliği Kapat", "Gizlilik modunu kapat"),
        ]

        chip_controls = [
            ft.Container(
                content=ft.Text(lbl, size=11, color=GOLD, weight=ft.FontWeight.W_600),
                padding=pad.symmetric(horizontal=10, vertical=6),
                border_radius=16,
                bgcolor=T["bg"],
                border=border.all(1, GOLD),
                on_click=lambda e, cmd_str=cmd_text: handle_send_assistant_command(cmd_str, from_modal=False),
                tooltip=f"Komutu çalıştır: '{cmd_text}'"
            )
            for lbl, cmd_text in quick_prompts
        ]

        return ft.Container(
            content=ft.Column([
                ft.Container(
                    content=ft.Row([
                        ft.Row([
                            ft.Icon(Icons.SMART_TOY, color=GOLD, size=26),
                            ft.Column([
                                ft.Text(("🎅 " if IS_NEWYEAR else "") + "FinansKoç Asistan Botu", size=17.5, weight=ft.FontWeight.BOLD, color=GOLD),
                                ft.Text("Çevrimdışı Doğal Dil Komut Merkezi • Tüm Modüllere Tam Erişim", size=10.5, color=TEXT_MUTED),
                            ], spacing=1),
                        ], spacing=10),
                        ft.Row([
                            ft.IconButton(
                                icon=Icons.VISIBILITY_OFF if PRIVACY_STATE.get("masked") else Icons.VISIBILITY,
                                icon_color=GOLD,
                                tooltip="Gizlilik Modu (****)",
                                on_click=toggle_privacy_mode
                            ),
                            theme_toggle_button(),
                            feature_menu_button(),
                            ft.IconButton(
                                icon=Icons.DELETE_SWEEP,
                                icon_color=DANGER,
                                tooltip="Sohbet Geçmişini Sıfırla",
                                on_click=clear_assistant_history
                            ),
                        ], spacing=0)
                    ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                    padding=pad.symmetric(horizontal=12, vertical=10),
                    border_radius=12,
                    bgcolor=T["bg"],
                    border=border.all(1.2, GOLD)
                ),

                ft.Container(
                    content=ft.ListView(bubbles, spacing=10, auto_scroll=True, expand=True),
                    expand=True,
                    padding=10,
                    border_radius=14,
                    bgcolor=T["card"],
                    border=border.all(1, T["line"])
                ),

                ft.Column([
                    ft.Text("⚡ Tek Dokunuşla Örnek Komutlar:", size=11, color=GOLD, weight=ft.FontWeight.BOLD),
                    ft.Row(chip_controls, scroll=ft.ScrollMode.AUTO, spacing=6),
                ], spacing=4),

                ft.Row([
                    tab_chat_input,
                    ft.IconButton(
                        icon=Icons.SEND,
                        icon_color="#0F172A",
                        bgcolor=GOLD,
                        icon_size=22,
                        tooltip="Komutu Gönder",
                        on_click=on_tab_chat_submit
                    )
                ], spacing=8),
            ], spacing=10, expand=True),
            padding=16,
            expand=True
        )

    def switch_to_assistant_tab():
        nonlocal current_tab_index
        current_tab_index = 5
        try:
            page.navigation_bar.selected_index = 5
        except Exception:
            pass
        render_current_view()
        page.update()

    # GÖRÜNÜM YENİLEYİCİ
    def render_current_view():
        if current_tab_index == 0:
            main_content_area.content = view_dashboard()
        elif current_tab_index == 1:
            main_content_area.content = view_transactions()
        elif current_tab_index == 2:
            main_content_area.content = view_subscriptions()
        elif current_tab_index == 3:
            main_content_area.content = view_debts()
        elif current_tab_index == 4:
            main_content_area.content = view_savings()
        elif current_tab_index == 5:
            main_content_area.content = view_assistant()
        if IS_NEWYEAR:
            del _GARLAND_BULBS[:]
            main_content_area.content = ft.Column(
                [garland_strip(), ft.Container(content=main_content_area.content, expand=True)],
                spacing=0, expand=True)

    def on_navigation_change(e):
        nonlocal current_tab_index
        current_tab_index = e.control.selected_index
        render_current_view()
        page.update()

    # Sağ Alt Köşe Hızlı Asistan Sohbet Butonu (Şampanya Altını #D4AF37 Tasarım)
    try:
        page.floating_action_button = ft.FloatingActionButton(
            icon=Icons.SMART_TOY,
            bgcolor=PRIMARY if IS_NEWYEAR else GOLD,
            foreground_color="#F8F5E7" if IS_NEWYEAR else "#0F172A",
            tooltip="FinansKoç Asistan Botu ile Sohbet Et",
            on_click=open_assistant_chat_modal
        )
    except Exception:
        pass

    # Alt Navigasyon Çubuğu (Bottom Navigation Bar)
    page.navigation_bar = ft.NavigationBar(
        selected_index=0,
        bgcolor=T["nav"],
        indicator_color=PRIMARY if IS_NEWYEAR else GOLD,
        on_change=on_navigation_change,
        destinations=[
            NavDestination(icon=Icons.FOREST_OUTLINED if IS_NEWYEAR else Icons.DASHBOARD_OUTLINED,
                           selected_icon=Icons.FOREST if IS_NEWYEAR else Icons.DASHBOARD, label="Panel"),
            NavDestination(icon=Icons.RECEIPT_LONG_OUTLINED, selected_icon=Icons.RECEIPT_LONG, label="İşlemler"),
            NavDestination(icon=Icons.CALENDAR_MONTH_OUTLINED, selected_icon=Icons.CALENDAR_MONTH, label="Abonelik"),
            NavDestination(icon=Icons.HANDSHAKE_OUTLINED, selected_icon=Icons.HANDSHAKE, label="Bölüşüm"),
            NavDestination(icon=Icons.CARD_GIFTCARD_OUTLINED if IS_NEWYEAR else Icons.SAVINGS_OUTLINED,
                           selected_icon=Icons.CARD_GIFTCARD if IS_NEWYEAR else Icons.SAVINGS, label="Birikim"),
            NavDestination(icon=Icons.SMART_TOY_OUTLINED, selected_icon=Icons.SMART_TOY, label="Asistan"),
        ]
    )

    # MOBİL (ANDROID APK / WEB) GERÇEK KAMERA & PDF KÖPRÜSÜ (Overlay'e FilePicker eklemeden %100 uyumlu)
    def _start_camera_and_pdf_bridge():
        import http.server
        import json
        import base64
        import tempfile

        HTML_PAGE = """<!DOCTYPE html>
<html lang="tr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>FinansKoç • Gerçek Kamera & PDF Yükleyici</title>
<style>
  body { background:#0F172A; color:#F8FAFC; font-family:system-ui,sans-serif; padding:20px; text-align:center; }
  .card { background:#1E293B; border:1px solid #334155; border-radius:16px; padding:22px; max-width:420px; margin:16px auto; }
  .btn { display:block; width:100%; box-sizing:border-box; padding:14px; margin-top:12px; border-radius:12px; border:none; font-size:15px; font-weight:bold; color:white; cursor:pointer; }
  .btn-cam { background:#4F46E5; }
  .btn-pdf { background:#10B981; }
  #status { margin-top:14px; font-size:14px; color:#A7F3D0; }
</style>
</head>
<body>
  <div class="card">
    <h2 style="margin-top:0">📸 Gerçek Kamera Fiş OCR</h2>
    <p style="color:#94A3B8;font-size:13px">Kameranızla fiş çekin veya galeriden seçin; tutar ve işyeri otomatik okunup FinansKoç'a aktarılır.</p>
    <input type="file" id="camInput" accept="image/*" capture="environment" style="display:none" onchange="uploadFile(this, 'receipt')">
    <input type="file" id="galInput" accept="image/*,.pdf" style="display:none" onchange="uploadFile(this, 'receipt')">
    <button class="btn btn-cam" onclick="document.getElementById('camInput').click()">📷 Kamerayı Aç & Fiş Çek</button>
    <button class="btn" style="background:#334155" onclick="document.getElementById('galInput').click()">🖼️ Galeriden Fiş / PDF Seç</button>
  </div>
  <div class="card">
    <h2 style="margin-top:0">📄 PDF Banka Ekstresi Yükle</h2>
    <p style="color:#94A3B8;font-size:13px">Banka veya kredi kartı ekstrenizi (.pdf, .csv, .txt) seçin; gelir ve gider kalemleri otomatik ayrıştırılır.</p>
    <input type="file" id="pdfInput" accept=".pdf,.csv,.txt,application/pdf,text/csv,text/plain" style="display:none" onchange="uploadFile(this, 'statement')">
    <button class="btn btn-pdf" onclick="document.getElementById('pdfInput').click()">📂 PDF / CSV Ekstre Dosyası Seç</button>
  </div>
  <div id="status"></div>
<script>
function uploadFile(input, mode) {
  if (!input.files || !input.files[0]) return;
  const file = input.files[0];
  const st = document.getElementById('status');
  st.innerText = '⏳ ' + file.name + ' okunuyor, lütfen bekleyin...';
  const reader = new FileReader();
  reader.onload = function(e) {
    const b64 = e.target.result.split(',')[1];
    fetch('/api/upload', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({filename: file.name, mode: mode, data: b64})
    }).then(r => r.json()).then(res => {
      st.innerText = '✅ ' + (res.message || 'Aktarıldı!') + '\n\n👉 Şimdi FinansKoç uygulamasına geri dönün; okunan tutar formda olacak.';
    }).catch(err => {
      st.innerText = '❌ Hata: ' + err;
    });
  };
  reader.readAsDataURL(file);
}
window.onload = function() {
  if (window.location.pathname === '/camera') {
    setTimeout(() => document.getElementById('camInput').click(), 300);
  } else if (window.location.pathname === '/statement') {
    setTimeout(() => document.getElementById('pdfInput').click(), 300);
  }
};
</script>
</body>
</html>"""

        class BridgeHandler(http.server.BaseHTTPRequestHandler):
            def log_message(self, format, *args):
                pass

            def do_GET(self):
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.end_headers()
                self.wfile.write(HTML_PAGE.encode("utf-8"))

            def do_POST(self):
                if self.path == "/api/upload":
                    try:
                        length = int(self.headers.get("Content-Length", "0"))
                        body = json.loads(self.rfile.read(length).decode("utf-8"))
                        fname = os.path.basename(body.get("filename") or "dosya.pdf")
                        mode = body.get("mode") or "receipt"
                        raw_bytes = base64.b64decode(body.get("data") or "")
                        tmp_dir = tempfile.gettempdir()
                        save_path = os.path.join(tmp_dir, fname)
                        with open(save_path, "wb") as wf:
                            wf.write(raw_bytes)
                        _tgt = _BRIDGE_TARGETS.get("statement" if mode == "statement" else "receipt")
                        if _tgt:
                            _tgt(save_path)
                        self.send_response(200)
                        self.send_header("Content-Type", "application/json; charset=utf-8")
                        self.end_headers()
                        self.wfile.write(json.dumps({"ok": True, "message": f"'{fname}' FinansKoç'a aktarıldı ve analiz ediliyor!"}).encode("utf-8"))
                        return
                    except Exception as ex:
                        self.send_response(500)
                        self.end_headers()
                        self.wfile.write(json.dumps({"ok": False, "message": str(ex)}).encode("utf-8"))
                        return
                self.send_response(404)
                self.end_headers()

        try:
            srv = http.server.ThreadingHTTPServer(("0.0.0.0", 8551), BridgeHandler)
            srv.serve_forever()
        except Exception:
            pass

    _BRIDGE_TARGETS["receipt"] = process_receipt_file_path
    _BRIDGE_TARGETS["statement"] = process_statement_file_path
    if not _BRIDGE_TARGETS.get("started") and not IS_PYODIDE:
        _BRIDGE_TARGETS["started"] = True
        import threading
        threading.Thread(target=_start_camera_and_pdf_bridge, daemon=True).start()

    _snapshot_form_defaults([v for v in list(locals().values()) if isinstance(v, ft.AlertDialog)])
    # Tema değişince kullanıcı aynı sekmeye geri döner
    try:
        current_tab_index = int(_APP_RESTORE.pop("tab", 0) or 0)
        page.navigation_bar.selected_index = current_tab_index
    except Exception:
        current_tab_index = 0
    render_current_view()
    page.add(main_content_area)
    _start_snow()
    if IS_NEWYEAR and hasattr(page, "run_task"):
        _snow_state["gen_tw"] += 1
        page.run_task(_twinkle_loop, _snow_state["gen_tw"])
    _show_newyear_splash()

if __name__ == "__main__":
    import sys

    if IS_PYODIDE:
        ft.run(main)
    elif os.environ.get("FLET_PLATFORM") in ("android", "ios"):
        if hasattr(ft, "app"):
            ft.app(target=main)
        elif hasattr(ft, "run"):
            ft.run(main)
        else:
            import flet.app
            flet.app.run(main)
    else:
        import socket
        import threading
        import webbrowser

        try:
            local_ip = socket.gethostbyname(socket.gethostname())
        except Exception:
            local_ip = "127.0.0.1"

        is_web = "--web" in sys.argv
        if is_web:
            print("\n" + "="*50)
            print("  🚀 FINANS KOÇU WEB SUNUCUSU BAŞLATILDI!")
            print(f"  📱 Telefonunuzdan (aynı Wi-Fi):")
            print(f"     http://{local_ip}:8550")
            print(f"  💻 Bilgisayardan:")
            print(f"     http://localhost:8550")
            print("="*50 + "\n")
            try:
                webbrowser.open("http://localhost:8550")
            except Exception:
                pass
            
            try:
                import uvicorn
                app_asgi = ft.run(main, export_asgi_app=True)
                uvicorn.run(app_asgi, host="0.0.0.0", port=8550)
            except Exception:
                ft.run(main, host="0.0.0.0", port=8550, view=None)
        else:
            # Masaüstü penceresi açılırken aynı anda arka planda 8550 portunda mobil web sunucusunu da başlat
            def _start_bg_mobile_server():
                try:
                    import uvicorn
                    app_asgi = ft.run(main, export_asgi_app=True)
                    print("\n" + "="*50)
                    print("  📱 MOBİL WEB SUNUCUSU ARKA PLANDA AKTİF!")
                    print(f"  👉 Telefonunuzdan girmek için: http://{local_ip}:8550")
                    print("="*50 + "\n")
                    uvicorn.run(app_asgi, host="0.0.0.0", port=8550, log_level="error")
                except Exception:
                    pass

            threading.Thread(target=_start_bg_mobile_server, daemon=True).start()

            _assets_path = os.path.join(_SCRIPT_DIR, "assets") if os.path.isdir(os.path.join(_SCRIPT_DIR, "assets")) else _SCRIPT_DIR
            if hasattr(ft, "run"):
                try:
                    ft.run(main, assets_dir=_assets_path)
                except Exception:
                    ft.run(main)
            elif hasattr(ft, "app"):
                try:
                    ft.app(target=main, assets_dir=_assets_path)
                except Exception:
                    ft.app(target=main)
            else:
                import flet.app
                flet.app.run(main)
