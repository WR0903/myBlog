from werkzeug.security import generate_password_hash, check_password_hash
from flask_login import UserMixin
from myApp import db
from datetime import datetime


class User(db.Model, UserMixin):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(20))
    username = db.Column(db.String(20))  # 用户名
    password_hash = db.Column(db.String(128))  # 密码散列值

    def set_password(self, password):  # 用来设置密码的方法，接受密码作为参数
        self.password_hash = generate_password_hash(password)  # 将生成的密码保持到对应字段
    def validate_password(self, password):  # 用于验证密码的方法，接受密码作为参数
        return check_password_hash(self.password_hash, password)  # 返回布尔值


class Blog(db.Model):  # 表名将会是 blog
    id = db.Column(db.Integer, primary_key=True)  # 主键
    title = db.Column(db.String(60))  # 主题
    text = db.Column(db.Text())  # 正文
    category = db.Column(db.String(30), default='未分类', index=True)  # 分类（加索引，常用于筛选/分组）
    view_count = db.Column(db.Integer, default=0)  # 阅读量
    hidden = db.Column(db.Boolean, default=False, index=True)  # 是否隐藏（加索引，几乎所有查询都按 hidden 筛选）
    pinned = db.Column(db.Boolean, default=False, index=True)  # 是否置顶
    pin_weight = db.Column(db.Integer, default=0)  # 置顶权重（越小越靠前）
    sort_order = db.Column(db.Integer, default=0)  # 分类内排序（越小越靠前）
    created_at = db.Column(db.DateTime, default=db.func.now(), index=True)  # 创建时间（加索引，用于排序）


class CategoryOrder(db.Model):  # 分类排序表
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(30), unique=True, nullable=False)  # 分类名
    sort_order = db.Column(db.Integer, default=0)  # 排序权重（越小越靠前）


class Comment(db.Model):  # 评论表
    id = db.Column(db.Integer, primary_key=True)
    blog_id = db.Column(db.Integer, db.ForeignKey('blog.id'), nullable=False)  # 关联的博客
    nickname = db.Column(db.String(30), nullable=False)  # 评论者昵称
    content = db.Column(db.Text(), nullable=False)  # 评论内容
    created_at = db.Column(db.DateTime, default=db.func.now())  # 评论时间


class Like(db.Model):  # 点赞表
  id = db.Column(db.Integer, primary_key=True)
  blog_id = db.Column(db.Integer, db.ForeignKey('blog.id'), nullable=False)  # 关联的博客
  ip = db.Column(db.String(50), nullable=False)  # 用IP标识点赞者（防重复）


class ShareToken(db.Model):  # 文章分享令牌表
  id = db.Column(db.Integer, primary_key=True)
  token = db.Column(db.String(64), unique=True, nullable=False, index=True)  # 分享令牌
  blog_id = db.Column(db.Integer, db.ForeignKey('blog.id'), nullable=False)  # 关联的博客
  expires_at = db.Column(db.DateTime, nullable=False)  # 过期时间
  created_at = db.Column(db.DateTime, default=db.func.now())  # 创建时间
