from flask import Blueprint, request, redirect, url_for, flash, jsonify
from flask_login import login_required, current_user
from myApp import db
from myApp.user import Comment, Like

myComment = Blueprint("myComment", __name__)


@myComment.route('/blog/<int:blog_id>/comment', methods=['POST'])
def add_comment(blog_id):
    """提交评论"""
    content = request.form.get('content', '').strip()

    if not content:
        flash('评论内容不能为空')
        return redirect(url_for('myBlog.showBlog', blog_id=blog_id) + '#comments')
    if len(content) > 500:
        flash('评论内容不能超过500个字符')
        return redirect(url_for('myBlog.showBlog', blog_id=blog_id) + '#comments')

    # 自动生成楼号昵称：当前该博客的评论数 + 1
    comment_count = Comment.query.filter_by(blog_id=blog_id).count()
    nickname = f'楼{comment_count + 1}'

    comment = Comment(blog_id=blog_id, nickname=nickname, content=content)
    db.session.add(comment)
    db.session.commit()
    flash('评论发布成功！')
    return redirect(url_for('myBlog.showBlog', blog_id=blog_id) + '#comments')


@myComment.route('/comment/<int:comment_id>/delete', methods=['POST'])
@login_required
def delete_comment(comment_id):
    """删除评论（仅登录用户）"""
    comment = Comment.query.get_or_404(comment_id)
    blog_id = comment.blog_id
    db.session.delete(comment)
    db.session.commit()
    flash('评论已删除')
    return redirect(url_for('myBlog.showBlog', blog_id=blog_id) + '#comments')


@myComment.route('/blog/<int:blog_id>/like', methods=['POST'])
def toggle_like(blog_id):
    """点赞 / 取消点赞（AJAX）"""
    # 获取访客IP
    ip = request.headers.get('X-Forwarded-For', request.remote_addr)
    if ip and ',' in ip:
        ip = ip.split(',')[0].strip()

    existing = Like.query.filter_by(blog_id=blog_id, ip=ip).first()
    if existing:
        db.session.delete(existing)
        db.session.commit()
        liked = False
    else:
        like = Like(blog_id=blog_id, ip=ip)
        db.session.add(like)
        db.session.commit()
        liked = True

    count = Like.query.filter_by(blog_id=blog_id).count()
    return jsonify({'liked': liked, 'count': count})
