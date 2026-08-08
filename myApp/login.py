from flask_login import login_user
from flask import url_for, flash, redirect, request, render_template, Blueprint
from myApp.user import User


myLogin = Blueprint("myLogin", __name__)


@myLogin.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        if not username or not password:
            flash('请输入用户名和密码')
            return redirect(url_for('myLogin.login'))
        user = User.query.first()
        if not user:
            flash('没有注册账号，请联系管理员')
            return redirect(url_for('myLogin.login'))
        # 验证用户名和密码是否一致
        if username == user.username and user.validate_password(password):
            login_user(user)  # 登入用户
            flash('登录成功！')
            next_page = request.form.get('next') or request.args.get('next')
            return redirect(next_page or url_for('index.home'))  # 优先跳转回之前页面
        flash('用户名或密码错误')  # 如果验证失败，显示错误消息
        return redirect(url_for('myLogin.login'))  # 重定向回登录页面
    return render_template('login.html')
