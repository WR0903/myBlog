
from flask import request, url_for, redirect, flash, render_template, Blueprint, make_response, jsonify
from xml.sax.saxutils import escape as xml_escape
from flask_login import current_user
from sqlalchemy import func, or_
from myApp import db
from myApp.user import Blog
from datetime import datetime

index = Blueprint("index", __name__)

# 首页统计信息缓存（避免每次请求都做多次全表扫描）
_stats_cache = {'data': None, 'expires': 0}

def _get_home_stats(is_authenticated):
    """获取首页统计信息，5 分钟缓存"""
    now = datetime.now().timestamp()
    cache_key = 'auth' if is_authenticated else 'anon'
    if _stats_cache['data'] and _stats_cache['data'].get('_key') == cache_key and now < _stats_cache['expires']:
        return _stats_cache['data']

    if is_authenticated:
        total = Blog.query.count()
        total_words = db.session.query(func.coalesce(func.sum(func.length(Blog.text)), 0)).scalar() or 0
        hidden_count = Blog.query.filter_by(hidden=True).count()

        cat_query = db.session.query(
            func.coalesce(func.nullif(Blog.category, ''), '未分类').label('cat_name'),
            func.count(Blog.id),
            func.max(Blog.id)
        ).group_by('cat_name').order_by(func.max(Blog.id).desc()).all()
    else:
        base_q = Blog.query.filter_by(hidden=False)
        total = base_q.count()
        total_words = db.session.query(func.coalesce(func.sum(func.length(Blog.text)), 0)).filter(
            Blog.hidden == False
        ).scalar() or 0
        hidden_count = 0

        cat_query = db.session.query(
            func.coalesce(func.nullif(Blog.category, ''), '未分类').label('cat_name'),
            func.count(Blog.id),
            func.max(Blog.id)
        ).filter(Blog.hidden == False).group_by('cat_name').order_by(func.max(Blog.id).desc()).all()
        # 补充仅含隐藏文章的分类（数量显示为 0）
        hidden_only_cats = db.session.query(
            func.coalesce(func.nullif(Blog.category, ''), '未分类').label('cat_name')
        ).filter(Blog.hidden == True).group_by('cat_name').all()
        existing_cats = {c[0] for c in cat_query}
        for cat_name, in hidden_only_cats:
            if cat_name not in existing_cats:
                cat_query += ((cat_name, 0, None),)
                existing_cats.add(cat_name)

    categories_nav = []
    for cat_name, count, _max_id in cat_query:
        categories_nav.append({
            'name': cat_name,
            'count': count
        })

    stats = {
        '_key': cache_key,
        'total': total,
        'total_words': total_words,
        'hidden_count': hidden_count,
        'categories_nav': categories_nav,
    }
    _stats_cache['data'] = stats
    _stats_cache['expires'] = now + 300  # 5 分钟缓存
    return stats

def invalidate_stats_cache():
    """文章变更时调用，清除统计缓存"""
    _stats_cache['data'] = None
    _stats_cache['expires'] = 0


@index.route('/')
def home():
    stats = _get_home_stats(current_user.is_authenticated)
    return render_template('index.html',
                           total=stats['total'],
                           total_words=stats['total_words'],
                           categories_nav=stats['categories_nav'],
                           hidden_count=stats['hidden_count'])


@index.route('/api/blogs')
def api_blogs():
    """无限滚动加载接口，返回 JSON 格式文章列表"""
    page = request.args.get('page', type=int, default=1)
    per_page = 5
    category = request.args.get('category', type=str, default=None)

    if current_user.is_authenticated:
        query = Blog.query
    else:
        query = Blog.query.filter_by(hidden=False)

    if category:
        if category == '未分类':
            query = query.filter(or_(Blog.category == None, Blog.category == '', Blog.category == '未分类'))
        else:
            query = query.filter(Blog.category == category)

    pagination = query.order_by(Blog.pinned.desc(), Blog.pin_weight.asc(), Blog.id.desc()).paginate(page=page, per_page=per_page, error_out=False)
    blogs = pagination.items

    blogs_data = []
    for blog in blogs:
        blogs_data.append({
            'id': blog.id,
            'title': blog.title,
            'category': blog.category or '未分类',
            'view_count': blog.view_count or 0,
            'text_length': len(blog.text) if blog.text else 0,
            'snippet': (blog.text[:150] + '...') if blog.text and len(blog.text) > 150 else (blog.text or ''),
            'hidden': blog.hidden,
            'pinned': blog.pinned,
            'pin_weight': blog.pin_weight or 0,
            'show_url': url_for('myBlog.showBlog', blog_id=blog.id),
            'edit_url': url_for('myEdit.edit', blog_id=blog.id),
            'delete_url': url_for('myDelete.delete', blog_id=blog.id),
        })

    return jsonify({
        'blogs': blogs_data,
        'has_next': pagination.has_next,
        'page': page,
        'total': pagination.total,
        'is_authenticated': current_user.is_authenticated
    })


@index.route('/categories')
def categories():
    # 重定向到首页，保留分类功能
    return redirect(url_for('index.home'))


@index.route('/feed')
def rss_feed():
    """RSS 订阅"""
    from myApp.user import User
    author = User.query.first()
    author_name = author.name if author else '博主'
    blogs = Blog.query.filter_by(hidden=False).order_by(Blog.id.desc()).limit(20).all()

    xml = '<?xml version="1.0" encoding="UTF-8"?>\n'
    xml += '<rss version="2.0">\n'
    xml += '  <channel>\n'
    xml += f'    <title>{xml_escape(author_name)}的博客</title>\n'
    xml += f'    <link>{request.host_url}</link>\n'
    xml += f'    <description>{xml_escape(author_name)}的个人博客</description>\n'
    xml += '    <language>zh-CN</language>\n'

    for blog in blogs:
        xml += '    <item>\n'
        xml += f'      <title>{xml_escape(blog.title)}</title>\n'
        xml += f'      <link>{request.host_url}blog/show/{blog.id}</link>\n'
        xml += f'      <description>{xml_escape(blog.text[:200])}</description>\n'
        xml += f'      <category>{xml_escape(blog.category or "未分类")}</category>\n'
        xml += '    </item>\n'

    xml += '  </channel>\n'
    xml += '</rss>'

    response = make_response(xml)
    response.headers['Content-Type'] = 'application/xml; charset=utf-8'
    return response
from xml.sax.saxutils import escape as xml_escape
from flask_login import current_user
from sqlalchemy import func, or_
from myApp import db
from myApp.user import Blog
from datetime import datetime

index = Blueprint("index", __name__)

# 首页统计信息缓存（避免每次请求都做多次全表扫描）
_stats_cache = {'data': None, 'expires': 0}

def _get_home_stats(is_authenticated):
    """获取首页统计信息，5 分钟缓存"""
    now = datetime.now().timestamp()
    cache_key = 'auth' if is_authenticated else 'anon'
    if _stats_cache['data'] and _stats_cache['data'].get('_key') == cache_key and now < _stats_cache['expires']:
        return _stats_cache['data']

    if is_authenticated:
        total = Blog.query.count()
        total_words = db.session.query(func.coalesce(func.sum(func.length(Blog.text)), 0)).scalar() or 0
        hidden_count = Blog.query.filter_by(hidden=True).count()

        cat_query = db.session.query(
            func.coalesce(func.nullif(Blog.category, ''), '未分类').label('cat_name'),
            func.count(Blog.id),
            func.max(Blog.id)
        ).group_by('cat_name').order_by(func.max(Blog.id).desc()).all()
    else:
        base_q = Blog.query.filter_by(hidden=False)
        total = base_q.count()
        total_words = db.session.query(func.coalesce(func.sum(func.length(Blog.text)), 0)).filter(
            Blog.hidden == False
        ).scalar() or 0
        hidden_count = 0

        cat_query = db.session.query(
            func.coalesce(func.nullif(Blog.category, ''), '未分类').label('cat_name'),
            func.count(Blog.id),
            func.max(Blog.id)
        ).filter(Blog.hidden == False).group_by('cat_name').order_by(func.max(Blog.id).desc()).all()
        # 补充仅含隐藏文章的分类（数量显示为 0）
        hidden_only_cats = db.session.query(
            func.coalesce(func.nullif(Blog.category, ''), '未分类').label('cat_name')
        ).filter(Blog.hidden == True).group_by('cat_name').all()
        existing_cats = {c[0] for c in cat_query}
        for cat_name, in hidden_only_cats:
            if cat_name not in existing_cats:
                cat_query += ((cat_name, 0, None),)
                existing_cats.add(cat_name)

    categories_nav = []
    for cat_name, count, _max_id in cat_query:
        categories_nav.append({
            'name': cat_name,
            'count': count
        })

    stats = {
        '_key': cache_key,
        'total': total,
        'total_words': total_words,
        'hidden_count': hidden_count,
        'categories_nav': categories_nav,
    }
    _stats_cache['data'] = stats
    _stats_cache['expires'] = now + 300  # 5 分钟缓存
    return stats

def invalidate_stats_cache():
    """文章变更时调用，清除统计缓存"""
    _stats_cache['data'] = None
    _stats_cache['expires'] = 0


@index.route('/')
def home():
    stats = _get_home_stats(current_user.is_authenticated)
    return render_template('index.html',
                           total=stats['total'],
                           total_words=stats['total_words'],
                           categories_nav=stats['categories_nav'],
                           hidden_count=stats['hidden_count'])


@index.route('/api/blogs')
def api_blogs():
    """无限滚动加载接口，返回 JSON 格式文章列表"""
    page = request.args.get('page', type=int, default=1)
    per_page = 5
    category = request.args.get('category', type=str, default=None)

    if current_user.is_authenticated:
        query = Blog.query
    else:
        query = Blog.query.filter_by(hidden=False)

    if category:
        if category == '未分类':
            query = query.filter(or_(Blog.category == None, Blog.category == '', Blog.category == '未分类'))
        else:
            query = query.filter(Blog.category == category)

    pagination = query.order_by(Blog.pinned.desc(), Blog.pin_weight.asc(), Blog.id.desc()).paginate(page=page, per_page=per_page, error_out=False)
    blogs = pagination.items

    blogs_data = []
    for blog in blogs:
        blogs_data.append({
            'id': blog.id,
            'title': blog.title,
            'category': blog.category or '未分类',
            'view_count': blog.view_count or 0,
            'text_length': len(blog.text) if blog.text else 0,
            'snippet': (blog.text[:150] + '...') if blog.text and len(blog.text) > 150 else (blog.text or ''),
            'hidden': blog.hidden,
            'pinned': blog.pinned,
            'pin_weight': blog.pin_weight or 0,
            'show_url': url_for('myBlog.showBlog', blog_id=blog.id),
            'edit_url': url_for('myEdit.edit', blog_id=blog.id),
            'delete_url': url_for('myDelete.delete', blog_id=blog.id),
        })

    return jsonify({
        'blogs': blogs_data,
        'has_next': pagination.has_next,
        'page': page,
        'total': pagination.total,
        'is_authenticated': current_user.is_authenticated
    })


@index.route('/categories')
def categories():
    # 重定向到首页，保留分类功能
    return redirect(url_for('index.home'))


@index.route('/feed')
def rss_feed():
    """RSS 订阅"""
    from myApp.user import User
    author = User.query.first()
    author_name = author.name if author else '博主'
    blogs = Blog.query.filter_by(hidden=False).order_by(Blog.id.desc()).limit(20).all()

    xml = '<?xml version="1.0" encoding="UTF-8"?>\n'
    xml += '<rss version="2.0">\n'
    xml += '  <channel>\n'
    xml += f'    <title>{xml_escape(author_name)}的博客</title>\n'
    xml += f'    <link>{request.host_url}</link>\n'
    xml += f'    <description>{xml_escape(author_name)}的个人博客</description>\n'
    xml += '    <language>zh-CN</language>\n'

    for blog in blogs:
        xml += '    <item>\n'
        xml += f'      <title>{xml_escape(blog.title)}</title>\n'
        xml += f'      <link>{request.host_url}blog/show/{blog.id}</link>\n'
        xml += f'      <description>{xml_escape(blog.text[:200])}</description>\n'
        xml += f'      <category>{xml_escape(blog.category or "未分类")}</category>\n'
        xml += '    </item>\n'

    xml += '  </channel>\n'
    xml += '</rss>'

    response = make_response(xml)
    response.headers['Content-Type'] = 'application/xml; charset=utf-8'
    return response
from xml.sax.saxutils import escape as xml_escape
from flask_login import current_user
from sqlalchemy import func, or_
from myApp import db
from myApp.user import Blog
from datetime import datetime

index = Blueprint("index", __name__)

# 首页统计信息缓存（避免每次请求都做多次全表扫描）
_stats_cache = {'data': None, 'expires': 0}

def _get_home_stats(is_authenticated):
    """获取首页统计信息，5 分钟缓存"""
    now = datetime.now().timestamp()
    cache_key = 'auth' if is_authenticated else 'anon'
    if _stats_cache['data'] and _stats_cache['data'].get('_key') == cache_key and now < _stats_cache['expires']:
        return _stats_cache['data']

    if is_authenticated:
        total = Blog.query.count()
        total_words = db.session.query(func.coalesce(func.sum(func.length(Blog.text)), 0)).scalar() or 0
        hidden_count = Blog.query.filter_by(hidden=True).count()

        cat_query = db.session.query(
            func.coalesce(func.nullif(Blog.category, ''), '未分类').label('cat_name'),
            func.count(Blog.id),
            func.max(Blog.id)
        ).group_by('cat_name').order_by(func.max(Blog.id).desc()).all()
    else:
        base_q = Blog.query.filter_by(hidden=False)
        total = base_q.count()
        total_words = db.session.query(func.coalesce(func.sum(func.length(Blog.text)), 0)).filter(
            Blog.hidden == False
        ).scalar() or 0
        hidden_count = 0

        cat_query = db.session.query(
            func.coalesce(func.nullif(Blog.category, ''), '未分类').label('cat_name'),
            func.count(Blog.id),
            func.max(Blog.id)
        ).filter(Blog.hidden == False).group_by('cat_name').order_by(func.max(Blog.id).desc()).all()
        # 补充仅含隐藏文章的分类（数量显示为 0）
        hidden_only_cats = db.session.query(
            func.coalesce(func.nullif(Blog.category, ''), '未分类').label('cat_name')
        ).filter(Blog.hidden == True).group_by('cat_name').all()
        existing_cats = {c[0] for c in cat_query}
        for cat_name, in hidden_only_cats:
            if cat_name not in existing_cats:
                cat_query += ((cat_name, 0, None),)
                existing_cats.add(cat_name)

    categories_nav = []
    for cat_name, count, _max_id in cat_query:
        categories_nav.append({
            'name': cat_name,
            'count': count
        })

    stats = {
        '_key': cache_key,
        'total': total,
        'total_words': total_words,
        'hidden_count': hidden_count,
        'categories_nav': categories_nav,
    }
    _stats_cache['data'] = stats
    _stats_cache['expires'] = now + 300  # 5 分钟缓存
    return stats

def invalidate_stats_cache():
    """文章变更时调用，清除统计缓存"""
    _stats_cache['data'] = None
    _stats_cache['expires'] = 0


@index.route('/')
def home():
    stats = _get_home_stats(current_user.is_authenticated)
    return render_template('index.html',
                           total=stats['total'],
                           total_words=stats['total_words'],
                           categories_nav=stats['categories_nav'],
                           hidden_count=stats['hidden_count'])


@index.route('/api/blogs')
def api_blogs():
    """无限滚动加载接口，返回 JSON 格式文章列表"""
    page = request.args.get('page', type=int, default=1)
    per_page = 5
    category = request.args.get('category', type=str, default=None)

    if current_user.is_authenticated:
        query = Blog.query
    else:
        query = Blog.query.filter_by(hidden=False)

    if category:
        if category == '未分类':
            query = query.filter(or_(Blog.category == None, Blog.category == '', Blog.category == '未分类'))
        else:
            query = query.filter(Blog.category == category)

    pagination = query.order_by(Blog.pinned.desc(), Blog.pin_weight.asc(), Blog.id.desc()).paginate(page=page, per_page=per_page, error_out=False)
    blogs = pagination.items

    blogs_data = []
    for blog in blogs:
        blogs_data.append({
            'id': blog.id,
            'title': blog.title,
            'category': blog.category or '未分类',
            'view_count': blog.view_count or 0,
            'text_length': len(blog.text) if blog.text else 0,
            'snippet': (blog.text[:150] + '...') if blog.text and len(blog.text) > 150 else (blog.text or ''),
            'hidden': blog.hidden,
            'pinned': blog.pinned,
            'pin_weight': blog.pin_weight or 0,
            'show_url': url_for('myBlog.showBlog', blog_id=blog.id),
            'edit_url': url_for('myEdit.edit', blog_id=blog.id),
            'delete_url': url_for('myDelete.delete', blog_id=blog.id),
        })

    return jsonify({
        'blogs': blogs_data,
        'has_next': pagination.has_next,
        'page': page,
        'total': pagination.total,
        'is_authenticated': current_user.is_authenticated
    })


@index.route('/categories')
def categories():
    # 重定向到首页，保留分类功能
    return redirect(url_for('index.home'))


@index.route('/feed')
def rss_feed():
    """RSS 订阅"""
    from myApp.user import User
    author = User.query.first()
    author_name = author.name if author else '博主'
    blogs = Blog.query.filter_by(hidden=False).order_by(Blog.id.desc()).limit(20).all()

    xml = '<?xml version="1.0" encoding="UTF-8"?>\n'
    xml += '<rss version="2.0">\n'
    xml += '  <channel>\n'
    xml += f'    <title>{xml_escape(author_name)}的博客</title>\n'
    xml += f'    <link>{request.host_url}</link>\n'
    xml += f'    <description>{xml_escape(author_name)}的个人博客</description>\n'
    xml += '    <language>zh-CN</language>\n'

    for blog in blogs:
        xml += '    <item>\n'
        xml += f'      <title>{xml_escape(blog.title)}</title>\n'
        xml += f'      <link>{request.host_url}blog/show/{blog.id}</link>\n'
        xml += f'      <description>{xml_escape(blog.text[:200])}</description>\n'
        xml += f'      <category>{xml_escape(blog.category or "未分类")}</category>\n'
        xml += '    </item>\n'

    xml += '  </channel>\n'
    xml += '</rss>'

    response = make_response(xml)
    response.headers['Content-Type'] = 'application/xml; charset=utf-8'
    return response
from xml.sax.saxutils import escape as xml_escape
from flask_login import current_user
from sqlalchemy import func, or_
from myApp import db
from myApp.user import Blog
from datetime import datetime

index = Blueprint("index", __name__)

# 首页统计信息缓存（避免每次请求都做多次全表扫描）
_stats_cache = {'data': None, 'expires': 0}

def _get_home_stats(is_authenticated):
    """获取首页统计信息，5 分钟缓存"""
    now = datetime.now().timestamp()
    cache_key = 'auth' if is_authenticated else 'anon'
    if _stats_cache['data'] and _stats_cache['data'].get('_key') == cache_key and now < _stats_cache['expires']:
        return _stats_cache['data']

    if is_authenticated:
        total = Blog.query.count()
        total_words = db.session.query(func.coalesce(func.sum(func.length(Blog.text)), 0)).scalar() or 0
        hidden_count = Blog.query.filter_by(hidden=True).count()

        cat_query = db.session.query(
            func.coalesce(func.nullif(Blog.category, ''), '未分类').label('cat_name'),
            func.count(Blog.id),
            func.max(Blog.id)
        ).group_by('cat_name').order_by(func.max(Blog.id).desc()).all()
    else:
        base_q = Blog.query.filter_by(hidden=False)
        total = base_q.count()
        total_words = db.session.query(func.coalesce(func.sum(func.length(Blog.text)), 0)).filter(
            Blog.hidden == False
        ).scalar() or 0
        hidden_count = 0

        cat_query = db.session.query(
            func.coalesce(func.nullif(Blog.category, ''), '未分类').label('cat_name'),
            func.count(Blog.id),
            func.max(Blog.id)
        ).filter(Blog.hidden == False).group_by('cat_name').order_by(func.max(Blog.id).desc()).all()
        # 补充仅含隐藏文章的分类（数量显示为 0）
        hidden_only_cats = db.session.query(
            func.coalesce(func.nullif(Blog.category, ''), '未分类').label('cat_name')
        ).filter(Blog.hidden == True).group_by('cat_name').all()
        existing_cats = {c[0] for c in cat_query}
        for cat_name, in hidden_only_cats:
            if cat_name not in existing_cats:
                cat_query += ((cat_name, 0, None),)
                existing_cats.add(cat_name)

    categories_nav = []
    for cat_name, count, _max_id in cat_query:
        categories_nav.append({
            'name': cat_name,
            'count': count
        })

    stats = {
        '_key': cache_key,
        'total': total,
        'total_words': total_words,
        'hidden_count': hidden_count,
        'categories_nav': categories_nav,
    }
    _stats_cache['data'] = stats
    _stats_cache['expires'] = now + 300  # 5 分钟缓存
    return stats

def invalidate_stats_cache():
    """文章变更时调用，清除统计缓存"""
    _stats_cache['data'] = None
    _stats_cache['expires'] = 0


@index.route('/')
def home():
    stats = _get_home_stats(current_user.is_authenticated)
    return render_template('index.html',
                           total=stats['total'],
                           total_words=stats['total_words'],
                           categories_nav=stats['categories_nav'],
                           hidden_count=stats['hidden_count'])


@index.route('/api/blogs')
def api_blogs():
    """无限滚动加载接口，返回 JSON 格式文章列表"""
    page = request.args.get('page', type=int, default=1)
    per_page = 5
    category = request.args.get('category', type=str, default=None)

    if current_user.is_authenticated:
        query = Blog.query
    else:
        query = Blog.query.filter_by(hidden=False)

    if category:
        if category == '未分类':
            query = query.filter(or_(Blog.category == None, Blog.category == '', Blog.category == '未分类'))
        else:
            query = query.filter(Blog.category == category)

    pagination = query.order_by(Blog.pinned.desc(), Blog.pin_weight.asc(), Blog.id.desc()).paginate(page=page, per_page=per_page, error_out=False)
    blogs = pagination.items

    blogs_data = []
    for blog in blogs:
        blogs_data.append({
            'id': blog.id,
            'title': blog.title,
            'category': blog.category or '未分类',
            'view_count': blog.view_count or 0,
            'text_length': len(blog.text) if blog.text else 0,
            'snippet': (blog.text[:150] + '...') if blog.text and len(blog.text) > 150 else (blog.text or ''),
            'hidden': blog.hidden,
            'pinned': blog.pinned,
            'pin_weight': blog.pin_weight or 0,
            'show_url': url_for('myBlog.showBlog', blog_id=blog.id),
            'edit_url': url_for('myEdit.edit', blog_id=blog.id),
            'delete_url': url_for('myDelete.delete', blog_id=blog.id),
        })

    return jsonify({
        'blogs': blogs_data,
        'has_next': pagination.has_next,
        'page': page,
        'total': pagination.total,
        'is_authenticated': current_user.is_authenticated
    })


@index.route('/categories')
def categories():
    # 重定向到首页，保留分类功能
    return redirect(url_for('index.home'))


@index.route('/feed')
def rss_feed():
    """RSS 订阅"""
    from myApp.user import User
    author = User.query.first()
    author_name = author.name if author else '博主'
    blogs = Blog.query.filter_by(hidden=False).order_by(Blog.id.desc()).limit(20).all()

    xml = '<?xml version="1.0" encoding="UTF-8"?>\n'
    xml += '<rss version="2.0">\n'
    xml += '  <channel>\n'
    xml += f'    <title>{xml_escape(author_name)}的博客</title>\n'
    xml += f'    <link>{request.host_url}</link>\n'
    xml += f'    <description>{xml_escape(author_name)}的个人博客</description>\n'
    xml += '    <language>zh-CN</language>\n'

    for blog in blogs:
        xml += '    <item>\n'
        xml += f'      <title>{xml_escape(blog.title)}</title>\n'
        xml += f'      <link>{request.host_url}blog/show/{blog.id}</link>\n'
        xml += f'      <description>{xml_escape(blog.text[:200])}</description>\n'
        xml += f'      <category>{xml_escape(blog.category or "未分类")}</category>\n'
        xml += '    </item>\n'

    xml += '  </channel>\n'
    xml += '</rss>'

    response = make_response(xml)
    response.headers['Content-Type'] = 'application/xml; charset=utf-8'
    return response
from xml.sax.saxutils import escape as xml_escape
from flask_login import current_user
from sqlalchemy import func, or_
from myApp import db
from myApp.user import Blog
from datetime import datetime

index = Blueprint("index", __name__)

# 首页统计信息缓存（避免每次请求都做多次全表扫描）
_stats_cache = {'data': None, 'expires': 0}

def _get_home_stats(is_authenticated):
    """获取首页统计信息，5 分钟缓存"""
    now = datetime.now().timestamp()
    cache_key = 'auth' if is_authenticated else 'anon'
    if _stats_cache['data'] and _stats_cache['data'].get('_key') == cache_key and now < _stats_cache['expires']:
        return _stats_cache['data']

    if is_authenticated:
        total = Blog.query.count()
        total_words = db.session.query(func.coalesce(func.sum(func.length(Blog.text)), 0)).scalar() or 0
        hidden_count = Blog.query.filter_by(hidden=True).count()

        cat_query = db.session.query(
            func.coalesce(func.nullif(Blog.category, ''), '未分类').label('cat_name'),
            func.count(Blog.id),
            func.max(Blog.id)
        ).group_by('cat_name').order_by(func.max(Blog.id).desc()).all()
    else:
        base_q = Blog.query.filter_by(hidden=False)
        total = base_q.count()
        total_words = db.session.query(func.coalesce(func.sum(func.length(Blog.text)), 0)).filter(
            Blog.hidden == False
        ).scalar() or 0
        hidden_count = 0

        cat_query = db.session.query(
            func.coalesce(func.nullif(Blog.category, ''), '未分类').label('cat_name'),
            func.count(Blog.id),
            func.max(Blog.id)
        ).filter(Blog.hidden == False).group_by('cat_name').order_by(func.max(Blog.id).desc()).all()
        # 补充仅含隐藏文章的分类（数量显示为 0）
        hidden_only_cats = db.session.query(
            func.coalesce(func.nullif(Blog.category, ''), '未分类').label('cat_name')
        ).filter(Blog.hidden == True).group_by('cat_name').all()
        existing_cats = {c[0] for c in cat_query}
        for cat_name, in hidden_only_cats:
            if cat_name not in existing_cats:
                cat_query += ((cat_name, 0, None),)
                existing_cats.add(cat_name)

    categories_nav = []
    for cat_name, count, _max_id in cat_query:
        categories_nav.append({
            'name': cat_name,
            'count': count
        })

    stats = {
        '_key': cache_key,
        'total': total,
        'total_words': total_words,
        'hidden_count': hidden_count,
        'categories_nav': categories_nav,
    }
    _stats_cache['data'] = stats
    _stats_cache['expires'] = now + 300  # 5 分钟缓存
    return stats

def invalidate_stats_cache():
    """文章变更时调用，清除统计缓存"""
    _stats_cache['data'] = None
    _stats_cache['expires'] = 0


@index.route('/')
def home():
    stats = _get_home_stats(current_user.is_authenticated)
    return render_template('index.html',
                           total=stats['total'],
                           total_words=stats['total_words'],
                           categories_nav=stats['categories_nav'],
                           hidden_count=stats['hidden_count'])


@index.route('/api/blogs')
def api_blogs():
    """无限滚动加载接口，返回 JSON 格式文章列表"""
    page = request.args.get('page', type=int, default=1)
    per_page = 5
    category = request.args.get('category', type=str, default=None)

    if current_user.is_authenticated:
        query = Blog.query
    else:
        query = Blog.query.filter_by(hidden=False)

    if category:
        if category == '未分类':
            query = query.filter(or_(Blog.category == None, Blog.category == '', Blog.category == '未分类'))
        else:
            query = query.filter(Blog.category == category)

    pagination = query.order_by(Blog.pinned.desc(), Blog.pin_weight.asc(), Blog.id.desc()).paginate(page=page, per_page=per_page, error_out=False)
    blogs = pagination.items

    blogs_data = []
    for blog in blogs:
        blogs_data.append({
            'id': blog.id,
            'title': blog.title,
            'category': blog.category or '未分类',
            'view_count': blog.view_count or 0,
            'text_length': len(blog.text) if blog.text else 0,
            'snippet': (blog.text[:150] + '...') if blog.text and len(blog.text) > 150 else (blog.text or ''),
            'hidden': blog.hidden,
            'pinned': blog.pinned,
            'pin_weight': blog.pin_weight or 0,
            'show_url': url_for('myBlog.showBlog', blog_id=blog.id),
            'edit_url': url_for('myEdit.edit', blog_id=blog.id),
            'delete_url': url_for('myDelete.delete', blog_id=blog.id),
        })

    return jsonify({
        'blogs': blogs_data,
        'has_next': pagination.has_next,
        'page': page,
        'total': pagination.total,
        'is_authenticated': current_user.is_authenticated
    })


@index.route('/categories')
def categories():
    # 重定向到首页，保留分类功能
    return redirect(url_for('index.home'))


@index.route('/feed')
def rss_feed():
    """RSS 订阅"""
    from myApp.user import User
    author = User.query.first()
    author_name = author.name if author else '博主'
    blogs = Blog.query.filter_by(hidden=False).order_by(Blog.id.desc()).limit(20).all()

    xml = '<?xml version="1.0" encoding="UTF-8"?>\n'
    xml += '<rss version="2.0">\n'
    xml += '  <channel>\n'
    xml += f'    <title>{xml_escape(author_name)}的博客</title>\n'
    xml += f'    <link>{request.host_url}</link>\n'
    xml += f'    <description>{xml_escape(author_name)}的个人博客</description>\n'
    xml += '    <language>zh-CN</language>\n'

    for blog in blogs:
        xml += '    <item>\n'
        xml += f'      <title>{xml_escape(blog.title)}</title>\n'
        xml += f'      <link>{request.host_url}blog/show/{blog.id}</link>\n'
        xml += f'      <description>{xml_escape(blog.text[:200])}</description>\n'
        xml += f'      <category>{xml_escape(blog.category or "未分类")}</category>\n'
        xml += '    </item>\n'

    xml += '  </channel>\n'
    xml += '</rss>'

    response = make_response(xml)
    response.headers['Content-Type'] = 'application/xml; charset=utf-8'
    return response
