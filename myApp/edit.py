
from flask_login import login_required, current_user
from flask import url_for, flash, request, redirect, render_template, Blueprint, jsonify
from myApp.user import Blog
from myApp import db
from myApp.index import invalidate_stats_cache
from sqlalchemy import func
import os
import uuid
from werkzeug.utils import secure_filename

myEdit = Blueprint("myEdit", __name__)

UPLOAD_FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'static', 'uploads')
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'webp', 'svg', 'bmp'}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def get_existing_categories():
    """获取所有已有分类列表（合并 NULL/空字符串/未分类）"""
    results = db.session.query(
        func.coalesce(func.nullif(Blog.category, ''), '未分类').label('cat_name')
    ).group_by('cat_name').order_by(func.count(Blog.id).desc()).all()
    return [r[0] for r in results if r[0]]

@myEdit.route('/blog/edit/<int:blog_id>', methods=['GET', 'POST'])
@login_required  # 登录保护
def edit(blog_id):
    blog = Blog.query.get_or_404(blog_id)
    if request.method == 'POST':  # 处理编辑表单的提交请求
        title = request.form['title']
        text = request.form['text']
        category = request.form.get('category', '未分类').strip() or '未分类'
        if not title or not text or len(title) > 60:
            flash('输入无效，请检查标题和内容')
            return redirect(url_for('myEdit.edit', blog_id=blog_id))  # 重定向回对应的编辑页面
        blog.title = title  # 更新标题
        blog.text = text  # 更新内容
        blog.category = category  # 更新分类
        blog.hidden = 'hidden' in request.form  # 更新隐藏状态
        blog.pinned = 'pinned' in request.form  # 更新置顶状态
        blog.pin_weight = int(request.form.get('pin_weight', 0))  # 更新置顶权重
        db.session.commit()  # 提交数据库会话
        invalidate_stats_cache()
        flash('文章已更新')
        return redirect(url_for('index.home'))  # 重定向回主页
    categories = get_existing_categories()
    return render_template('edit.html', blog=blog, categories=categories)  # 传入被编辑的blog记录

@myEdit.route('/blog/newBlog', methods=['GET', 'POST'])
@login_required  # 登录保护
def newBlog():
    if request.method == 'POST':
        title = request.form['title']
        text = request.form['text']
        category = request.form.get('category', '未分类').strip() or '未分类'
        if not title or not text or len(title) > 60:
            flash('输入无效，请检查标题和内容')
            return redirect(url_for('index.home'))  # 重定向回主页
        blog = Blog(title=title, text=text, category=category, hidden='hidden' in request.form,
                    pinned='pinned' in request.form, pin_weight=int(request.form.get('pin_weight', 0)))
        db.session.add(blog)
        db.session.commit()  # 提交数据库会话
        invalidate_stats_cache()
        flash('文章发布成功！')
        return redirect(url_for('index.home'))  # 重定向回主页
    categories = get_existing_categories()
    return render_template('newBlog.html', categories=categories)

@myEdit.route('/blog/toggle_hidden/<int:blog_id>', methods=['POST'])
@login_required
def toggle_hidden(blog_id):
    """切换文章隐藏/显示状态"""
    blog = Blog.query.get_or_404(blog_id)
    blog.hidden = not blog.hidden
    db.session.commit()
    invalidate_stats_cache()
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return jsonify({'hidden': blog.hidden})
    flash('文章已隐藏' if blog.hidden else '文章已显示')
    return redirect(url_for('index.home'))

@myEdit.route('/blog/toggle_all_hidden', methods=['POST'])
@login_required
def toggle_all_hidden():
    """一键切换所有隐藏文章的显示状态"""
    action = request.form.get('action', 'show')
    if action == 'show':
        # 将所有隐藏文章设为显示
        Blog.query.filter_by(hidden=True).update({Blog.hidden: False})
        db.session.commit()
        invalidate_stats_cache()
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return jsonify({'action': 'show', 'message': '所有隐藏文章已设为显示'})
        flash('所有隐藏文章已设为显示')
    else:
        # 将所有文章设为隐藏
        Blog.query.filter_by(hidden=False).update({Blog.hidden: True})
        db.session.commit()
        invalidate_stats_cache()
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return jsonify({'action': 'hide', 'message': '所有文章已设为隐藏'})
        flash('所有文章已设为隐藏')
    return redirect(url_for('index.home'))


@myEdit.route('/blog/upload_image', methods=['POST'])
@login_required
def upload_image():
    """图片上传接口"""
    if 'image' not in request.files:
        return jsonify({'success': False, 'message': '没有选择文件'}), 400
    
    file = request.files['image']
    if file.filename == '':
        return jsonify({'success': False, 'message': '没有选择文件'}), 400

    if not allowed_file(file.filename):
        return jsonify({'success': False, 'message': '不支持的文件格式，仅支持 png/jpg/jpeg/gif/webp/svg/bmp'}), 400

    # 生成唯一文件名
    ext = file.filename.rsplit('.', 1)[1].lower()
    filename = uuid.uuid4().hex[:12] + '.' + ext

    # 确保上传目录存在
    os.makedirs(UPLOAD_FOLDER, exist_ok=True)

    filepath = os.path.join(UPLOAD_FOLDER, filename)
    file.save(filepath)

    # 返回图片 URL
    image_url = url_for('static', filename='uploads/' + filename)
    return jsonify({'success': True, 'url': image_url})
from flask import url_for, flash, request, redirect, render_template, Blueprint, jsonify
from myApp.user import Blog
from myApp import db
from myApp.index import invalidate_stats_cache
from sqlalchemy import func
import os
import uuid
from werkzeug.utils import secure_filename

myEdit = Blueprint("myEdit", __name__)

UPLOAD_FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'static', 'uploads')
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'webp', 'svg', 'bmp'}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def get_existing_categories():
    """获取所有已有分类列表（合并 NULL/空字符串/未分类）"""
    results = db.session.query(
        func.coalesce(func.nullif(Blog.category, ''), '未分类').label('cat_name')
    ).group_by('cat_name').order_by(func.count(Blog.id).desc()).all()
    return [r[0] for r in results if r[0]]

@myEdit.route('/blog/edit/<int:blog_id>', methods=['GET', 'POST'])
@login_required  # 登录保护
def edit(blog_id):
    blog = Blog.query.get_or_404(blog_id)
    if request.method == 'POST':  # 处理编辑表单的提交请求
        title = request.form['title']
        text = request.form['text']
        category = request.form.get('category', '未分类').strip() or '未分类'
        if not title or not text or len(title) > 60:
            flash('输入无效，请检查标题和内容')
            return redirect(url_for('myEdit.edit', blog_id=blog_id))  # 重定向回对应的编辑页面
        blog.title = title  # 更新标题
        blog.text = text  # 更新内容
        blog.category = category  # 更新分类
        blog.hidden = 'hidden' in request.form  # 更新隐藏状态
        blog.pinned = 'pinned' in request.form  # 更新置顶状态
        blog.pin_weight = int(request.form.get('pin_weight', 0))  # 更新置顶权重
        db.session.commit()  # 提交数据库会话
        invalidate_stats_cache()
        flash('文章已更新')
        return redirect(url_for('index.home'))  # 重定向回主页
    categories = get_existing_categories()
    return render_template('edit.html', blog=blog, categories=categories)  # 传入被编辑的blog记录

@myEdit.route('/blog/newBlog', methods=['GET', 'POST'])
@login_required  # 登录保护
def newBlog():
    if request.method == 'POST':
        title = request.form['title']
        text = request.form['text']
        category = request.form.get('category', '未分类').strip() or '未分类'
        if not title or not text or len(title) > 60:
            flash('输入无效，请检查标题和内容')
            return redirect(url_for('index.home'))  # 重定向回主页
        blog = Blog(title=title, text=text, category=category, hidden='hidden' in request.form,
                    pinned='pinned' in request.form, pin_weight=int(request.form.get('pin_weight', 0)))
        db.session.add(blog)
        db.session.commit()  # 提交数据库会话
        invalidate_stats_cache()
        flash('文章发布成功！')
        return redirect(url_for('index.home'))  # 重定向回主页
    categories = get_existing_categories()
    return render_template('newBlog.html', categories=categories)

@myEdit.route('/blog/toggle_hidden/<int:blog_id>', methods=['POST'])
@login_required
def toggle_hidden(blog_id):
    """切换文章隐藏/显示状态"""
    blog = Blog.query.get_or_404(blog_id)
    blog.hidden = not blog.hidden
    db.session.commit()
    invalidate_stats_cache()
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return jsonify({'hidden': blog.hidden})
    flash('文章已隐藏' if blog.hidden else '文章已显示')
    return redirect(url_for('index.home'))

@myEdit.route('/blog/toggle_all_hidden', methods=['POST'])
@login_required
def toggle_all_hidden():
    """一键切换所有隐藏文章的显示状态"""
    action = request.form.get('action', 'show')
    if action == 'show':
        # 将所有隐藏文章设为显示
        Blog.query.filter_by(hidden=True).update({Blog.hidden: False})
        db.session.commit()
        invalidate_stats_cache()
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return jsonify({'action': 'show', 'message': '所有隐藏文章已设为显示'})
        flash('所有隐藏文章已设为显示')
    else:
        # 将所有文章设为隐藏
        Blog.query.filter_by(hidden=False).update({Blog.hidden: True})
        db.session.commit()
        invalidate_stats_cache()
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return jsonify({'action': 'hide', 'message': '所有文章已设为隐藏'})
        flash('所有文章已设为隐藏')
    return redirect(url_for('index.home'))


@myEdit.route('/blog/upload_image', methods=['POST'])
@login_required
def upload_image():
    """图片上传接口"""
    if 'image' not in request.files:
        return jsonify({'success': False, 'message': '没有选择文件'}), 400
    
    file = request.files['image']
    if file.filename == '':
        return jsonify({'success': False, 'message': '没有选择文件'}), 400

    if not allowed_file(file.filename):
        return jsonify({'success': False, 'message': '不支持的文件格式，仅支持 png/jpg/jpeg/gif/webp/svg/bmp'}), 400

    # 生成唯一文件名
    ext = file.filename.rsplit('.', 1)[1].lower()
    filename = uuid.uuid4().hex[:12] + '.' + ext

    # 确保上传目录存在
    os.makedirs(UPLOAD_FOLDER, exist_ok=True)

    filepath = os.path.join(UPLOAD_FOLDER, filename)
    file.save(filepath)

    # 返回图片 URL
    image_url = url_for('static', filename='uploads/' + filename)
    return jsonify({'success': True, 'url': image_url})
