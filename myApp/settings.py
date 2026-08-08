from flask_login import login_required, current_user
from flask import url_for, flash, redirect, request, render_template, Blueprint
from myApp import db, invalidate_blog_author_cache

mySettings = Blueprint("mySettings", __name__)


@mySettings.route('/settings', methods=['GET', 'POST'])
@login_required
def settings():
    if request.method == 'POST':
        action = request.form.get('action', 'update_name')

        if action == 'change_password':
            old_password = request.form.get('old_password', '')
            new_password = request.form.get('new_password', '')
            confirm_password = request.form.get('confirm_password', '')

            if not old_password or not new_password or not confirm_password:
                flash('请填写所有密码字段')
                return redirect(url_for('mySettings.settings'))

            if not current_user.validate_password(old_password):
                flash('当前密码不正确')
                return redirect(url_for('mySettings.settings'))

            if len(new_password) < 6:
                flash('新密码长度不能少于6位')
                return redirect(url_for('mySettings.settings'))

            if new_password != confirm_password:
                flash('两次输入的新密码不一致')
                return redirect(url_for('mySettings.settings'))

            current_user.set_password(new_password)
            db.session.commit()
            flash('密码修改成功')
            return redirect(url_for('index.home'))

        # 默认：修改显示名称
        name = request.form['name']

        if not name or len(name) > 20:
            flash('输入无效，名称不能为空且不超过20个字符')
            return redirect(url_for('mySettings.settings'))

        current_user.name = name
        db.session.commit()
        invalidate_blog_author_cache()  # 清除作者名缓存
        flash('设置已更新')
        return redirect(url_for('index.home'))

    return render_template('settings.html')
