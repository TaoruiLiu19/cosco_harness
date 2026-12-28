"""
全局配置常量
"""
import os
import sys

# 应用信息
APP_TITLE = "公路运输道路勘测系统"
APP_VERSION = "桌面版 v1.0"
COMPANY = "昆明中远海运物流有限公司"

# 登录账号
# 口令不以明文存储：仅保存 PBKDF2-SHA256 加盐哈希。verify_login() 负责比对，
# 用户名 -> 口令哈希。密码为内置初始口令，无法在源码中直接读出。
_ACCOUNT_PW_HASH = {
    "中远海运": "4ccebc3e7faeb6396ef51415080db664995da40c297e403d3ab3fb770ea8ca35",
    "admin": "f6b05d412f265f06416b62c05bd2f0376f27c9e9f2d3edf4017f19e9106454e2",
}
_PW_SALT = "rs_desktop_survey_2026"
_PW_ITER = 120000
ACCOUNTS = set(_ACCOUNT_PW_HASH.keys())


def verify_login(username, password):
    """比对用户名+口令，返回是否通过。恒时比对，降低时序侧信道。"""
    h = _ACCOUNT_PW_HASH.get(username)
    if h is None:
        # 对不存在的用户也执行一次哈希，避免用户名差异造成可分辨时序
        _pw_hash(password)
        return False
    import hmac
    got = _pw_hash(password)
    return hmac.compare_digest(h, got)


def _pw_hash(password):
    import hashlib
    return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"),
                               _PW_SALT.encode("utf-8"), _PW_ITER).hex()

# 目录结构
if getattr(sys, "frozen", False):
    # 已打包（PyInstaller）：程序位于安装目录，可能为只读（如 Program Files），
    # 因此把数据/配置/项目重定向到 %APPDATA%\<应用名>，避免权限问题。
    _BASE = os.path.dirname(os.path.abspath(sys.executable))
    _MEIPASS = getattr(sys, "_MEIPASS", _BASE)     # 打包资源解压目录（onefile 时用于找 assets）
    _DATA_HOME = os.environ.get("APPDATA") or _BASE
    _APP_HOME = os.path.join(_DATA_HOME, APP_TITLE)
else:
    _BASE = os.path.dirname(os.path.abspath(__file__))
    _MEIPASS = _BASE
    # Workbench runs keep projects/photos inside the workbench data root.
    _APP_HOME = os.path.join(os.environ["COSCO_DATA"], "survey") if os.environ.get("COSCO_DATA") else _BASE

BASE_DIR = _BASE
DATA_DIR = os.path.join(_APP_HOME, "data")
UPLOAD_DIR = os.path.join(DATA_DIR, "uploads")
PROJECTS_DIR = os.path.join(_APP_HOME, "projects")
RECENT_FILE = os.path.join(_APP_HOME, "recent_projects.json")
ASSETS_DIR = os.path.join(_MEIPASS, "assets")
# 报告页眉公司 LOGO：把公司真实 LOGO 存为 assets/logo.png 即可自动嵌入
LOGO_PATH = os.path.join(ASSETS_DIR, "logo.png")
# 报告斜向淡蓝半透明水印图（首次用到时自动生成并缓存）
WATERMARK_PATH = os.path.join(ASSETS_DIR, "watermark.png")

for _d in (DATA_DIR, UPLOAD_DIR, PROJECTS_DIR):
    os.makedirs(_d, exist_ok=True)

# 应用配置，跨重启生效
CONFIG_FILE = os.path.join(DATA_DIR, "app_config.json")
WATERMARK = False                # 报告水印开关，默认关闭
LOGO = False                     # 报告页眉 LOGO 开关，默认关闭


def _save_config():
    try:
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump({"watermark": WATERMARK, "logo": LOGO},
                      f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def _load_config():
    global WATERMARK, LOGO
    try:
        with open(CONFIG_FILE, "r", encoding="utf-8") as f:
            d = json.load(f)
        WATERMARK = bool(d.get("watermark", False))
        LOGO = bool(d.get("logo", False))
    except Exception:
        WATERMARK = False
        LOGO = False


def set_watermark(on):
    """切换报告水印并持久化"""
    global WATERMARK
    WATERMARK = bool(on)
    _save_config()


def set_logo(on):
    """切换报告页眉 LOGO 并持久化"""
    global LOGO
    LOGO = bool(on)
    _save_config()


import json
_load_config()

# 照片
MAX_PHOTOS = 3                      # 每个障碍最多照片数
ALLOW_EXT = (".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".svg", ".ico",)
MAX_PHOTO_SIZE = 500 * 1024

# 下拉选项：各类障碍分别定义，选项与界面下拉框一一对应
# 各类障碍的通行措施选项各不相同，分别定义
PASSAGE_MEASURES = ["加固", "拆除", "修便道", "桥上桥", "直接通行"]              # 桥梁
PASSAGE_MEASURES_HIGH = ["拆除", "临时升高", "下挖道路", "直接通行"]            # 高空障碍
PASSAGE_MEASURES_ROAD = ["加宽道路", "改造弯道", "移除隔离带", "铺设砂石", "直接通行"]  # 道路障碍
PASSAGE_MEASURES_OTHER = ["改造后通行", "直接通行"]                             # 其他障碍
ROAD_STANDARDS = ["一级公路", "二级公路", "三级公路", "四级公路", "高速公路", "土路"]
BRIDGE_TYPES = ["I型梁", "箱型梁", "板拱"]