
from flask import request, render_template, Blueprint, jsonify
from flask_login import current_user
from myApp.user import Blog

mySearch = Blueprint("mySearch", __name__)


@mySearch.route('/search')
def search():
    keyword = request.args.get('q', '').strip()
    page = request.args.get('page', type=int, default=1)
    per_page = 10

    if keyword:
        # 模糊搜索：匹配标题或正文内容
        filter_expr = Blog.title.ilike(f'%{keyword}%') | Blog.text.ilike(f'%{keyword}%')
        # 未登录用户不能搜索到隐藏文章
        if not current_user.is_authenticated:
            filter_expr = filter_expr & (Blog.hidden == False)
        pagination = Blog.query.filter(filter_expr).order_by(
            Blog.pinned.desc(), Blog.pin_weight.asc(), Blog.id.desc()
        ).paginate(page=page, per_page=per_page, error_out=False)
        blogs = pagination.items
    else:
        pagination = None
        blogs = []

    # 如果是 AJAX 请求，返回 JSON 数据
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        results = []
        for blog in blogs:
            results.append({
                'id': blog.id,
                'title': blog.title,
                'category': blog.category or '未分类',
                'snippet': blog.text[:150] + ('...' if len(blog.text) > 150 else ''),
            })
        return jsonify({
            'results': results,
            'total': pagination.total if pagination else 0,
            'keyword': keyword,
            'page': page,
            'per_page': per_page,
            'has_prev': pagination.has_prev if pagination else False,
            'has_next': pagination.has_next if pagination else False,
            'pages': pagination.pages if pagination else 0,
        })

    return render_template(
        'search.html',
        blogs=blogs,
        pagination=pagination,
        keyword=keyword,
        page=page,
        per_page=per_page
    )
