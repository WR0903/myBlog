from flask import Flask
import os
import sys
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager
from datetime import datetime


WIN = sys.platform.startswith('win')
if WIN:  # 如果是 Windows 系统，使用三个斜线
    prefix = 'sqlite:///'
else:  # 否则使用四个斜线
    prefix = 'sqlite:////'

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', os.urandom(24).hex())
app.config['SQLALCHEMY_DATABASE_URI'] = prefix + os.path.join(app.root_path, 'data.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False  # 关闭对模型修改的监控
app.config['SQLALCHEMY_ENGINE_OPTIONS'] = {
    'pool_pre_ping': True,       # 自动检测断开的连接
    'pool_recycle': 3600,        # 连接回收时间（秒）
    'connect_args': {
        'check_same_thread': False,  # SQLite 多线程安全
        'timeout': 10,               # 连接超时（秒）
    }
}
db = SQLAlchemy(app)

login_manager = LoginManager(app)
login_manager.login_view = 'myLogin.login'

@login_manager.user_loader
def load_user(user_id):
    from myApp.user import User
    return User.query.get(int(user_id))

# 缓存博客作者名称，避免每次请求都查询数据库
_cached_blog_author = {'name': None, 'expires': 0}

def get_blog_author():
    """获取博客作者名，10 分钟缓存"""
    now = datetime.now().timestamp()
    if _cached_blog_author['name'] is None or now > _cached_blog_author['expires']:
        from myApp.user import User
        author = User.query.first()
        _cached_blog_author['name'] = author.name if author else '王然'
        _cached_blog_author['expires'] = now + 600  # 10 分钟缓存
    return _cached_blog_author['name']

def invalidate_blog_author_cache():
    """作者名更新时调用，清除缓存"""
    _cached_blog_author['name'] = None
    _cached_blog_author['expires'] = 0

# 注入全局模板变量：博客作者名称（不论是否登录都能显示）
@app.context_processor
def inject_blog_author():
    return {'blog_author': get_blog_author(), 'now': datetime.now()}

# 注册蓝图
from myApp.index import index
from myApp.login import myLogin
from myApp.logout import myLogout
from myApp.edit import myEdit
from myApp.delete import myDelete
from myApp.showBlog import myBlog
from myApp.settings import mySettings
from myApp.comment import myComment
from myApp.search import mySearch
import myApp.error  # 注册404错误处理器

app.register_blueprint(index)
app.register_blueprint(myLogin)
app.register_blueprint(myLogout)
app.register_blueprint(myEdit)
app.register_blueprint(myDelete)
app.register_blueprint(myBlog)
app.register_blueprint(mySettings)
app.register_blueprint(myComment)
app.register_blueprint(mySearch)

# 自动创建缺失的表和列
with app.app_context():
    db.create_all()
    try:
        with db.engine.begin() as conn:
            result = conn.execute(db.text("PRAGMA table_info(blog)"))
            columns = [row[1] for row in result]
            if 'sort_order' not in columns:
                conn.execute(db.text("ALTER TABLE blog ADD COLUMN sort_order INTEGER DEFAULT 0"))
    except Exception:
        pass
