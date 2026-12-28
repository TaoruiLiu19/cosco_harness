# 程序自身的配置：名称、账号、口令、文件后缀。
# 验算用的系数表与车辆规格在 app/core/standards.py。

# 软件名称与版本号
APP_NAME = "公路大件运输绑扎验算系统"
APP_VERSION = "V1.0"
WINDOW_TITLE = APP_NAME + APP_VERSION
# 工具菜单里显示的验算依据
ACCEPTANCE_NOTE = (
    "本系统验算方法，执行中国水利电力物资流通协会，于2024年05月15日发布并实施的"
    "中国水利电力物资流通协会团体标准T/APD 0010—2024《公路大件运输加固计算方法》。"
)
# 登录账号
LOGIN_USERS = {
    "中远海运": "0000",
    "admin": "admin",
}
LOGIN_USER = "中远海运"
LOGIN_PWD = "0000"
# Word 导出口令
EXPORT_PWD = "565656"
# 模型文件后缀
MODEL_SUFFIX = ".trans_model"
