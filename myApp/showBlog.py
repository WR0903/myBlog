from flask import render_template, Blueprint, request, abort, jsonify, url_for
from flask_login import current_user, login_required
from markupsafe import Markup
from myApp import db
from myApp.user import Blog
from myApp.user import Comment, Like, ShareToken
from marko.ext.gfm import gfm
import secrets
from datetime import datetime, timedelta

myBlog = Blueprint("myBlog", __name__)


@myBlog.route('/blog/show/<int:blog_id>')
def showBlog(blog_id):
    blog = Blog.query.get_or_404(blog_id)

    # 隐藏文章：未登录不可访问，除非携带有效分享令牌
    if blog.hidden and not current_user.is_authenticated:
        token_param = request.args.get('token', '')
        if not token_param:
            abort(404)
        share = ShareToken.query.filter_by(token=token_param, blog_id=blog_id).first()
        if not share or share.expires_at < datetime.utcnow():
            abort(404)

    # 阅读量 +1（仅非隐藏文章计数，或通过分享令牌访问的隐藏文章也计数）
    if not blog.hidden:
        blog.view_count = (blog.view_count or 0) + 1
        db.session.commit()
    text = Markup(gfm.convert(blog.text))

    # 获取评论列表（按时间正序）
    comments = Comment.query.filter_by(blog_id=blog_id).order_by(Comment.created_at.asc()).all()

    # 获取点赞数
    like_count = Like.query.filter_by(blog_id=blog_id).count()

    # 判断当前访客是否已点赞
    ip = request.headers.get('X-Forwarded-For', request.remote_addr)
    if ip and ',' in ip:
        ip = ip.split(',')[0].strip()
    user_liked = Like.query.filter_by(blog_id=blog_id, ip=ip).first() is not None

    # 上一篇 / 下一篇（文章倒序：id 大的为较新文章 = 上一篇，id 小的为较老文章 = 下一篇）
    if current_user.is_authenticated:
        prev_blog = Blog.query.filter(Blog.id > blog_id).order_by(Blog.id.asc()).first()
        next_blog = Blog.query.filter(Blog.id < blog_id).order_by(Blog.id.desc()).first()
    else:
        prev_blog = Blog.query.filter(Blog.id > blog_id, Blog.hidden == False).order_by(Blog.id.asc()).first()
        next_blog = Blog.query.filter(Blog.id < blog_id, Blog.hidden == False).order_by(Blog.id.desc()).first()

    return render_template(
        'show.html',
        blog=blog,
        title=blog.title,
        text=text,
        blog_id=blog_id,
        comments=comments,
        like_count=like_count,
        user_liked=user_liked,
        prev_blog=prev_blog,
        next_blog=next_blog
    )


@myBlog.route('/blog/share/<int:blog_id>', methods=['POST'])
@login_required
def generate_share_token(blog_id):
    """为隐藏文章生成1小时有效的分享令牌"""
    blog = Blog.query.get_or_404(blog_id)
    if not blog.hidden:
        # 非隐藏文章不需要分享令牌
        return jsonify({'url': url_for('myBlog.showBlog', blog_id=blog_id, _external=True)})

    token = secrets.token_urlsafe(32)
    expires_at = datetime.utcnow() + timedelta(hours=1)
    share = ShareToken(token=token, blog_id=blog_id, expires_at=expires_at)
    db.session.add(share)
    db.session.commit()

    share_url = url_for('myBlog.showBlog', blog_id=blog_id, token=token, _external=True)
    return jsonify({'url': share_url, 'expires_in': 3600})
