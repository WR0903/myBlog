from flask_login import login_required
from flask import url_for, flash, redirect, Blueprint
from myApp.user import Blog, Comment, Like, ShareToken
from myApp import db
from myApp.index import invalidate_stats_cache


myDelete = Blueprint("myDelete", __name__)


@myDelete.route('/blog/delete/<int:blog_id>', methods=['POST'])  # 限定只接受 POST 请求
@login_required  # 登录保护
def delete(blog_id):
    blog = Blog.query.get_or_404(blog_id)  # 获取电影记录
    # 级联删除关联的评论、点赞和分享令牌
    Comment.query.filter_by(blog_id=blog_id).delete()
    Like.query.filter_by(blog_id=blog_id).delete()
    ShareToken.query.filter_by(blog_id=blog_id).delete()
    db.session.delete(blog)  # 删除对应的记录
    db.session.commit()  # 提交数据库会话
    invalidate_stats_cache()
    flash('文章已删除')
    return redirect(url_for('index.home'))  # 重定向回主页
