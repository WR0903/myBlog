from flask_login import logout_user, login_required
from flask import url_for, flash, redirect, Blueprint


myLogout = Blueprint('myLogout', __name__)


@myLogout.route('/logout')
@login_required  # 用于视图保护，后面会详细介绍
def logout():
    logout_user()  # 登出用户
    flash('已退出登录')
    return redirect(url_for('index.home'))  # 重定向回首页
