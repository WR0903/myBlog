"""
运行此脚本以创建/更新数据库表
在 myApp 包所在目录执行：
    python init_db.py
"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from myApp import app, db

with app.app_context():
    db.create_all()

    # 为已有的 blog 表添加 category 列（如果不存在）
    with db.engine.begin() as conn:
        result = conn.execute(db.text("PRAGMA table_info(blog)"))
        columns = [row[1] for row in result]
        if 'category' not in columns:
            conn.execute(db.text("ALTER TABLE blog ADD COLUMN category VARCHAR(30) DEFAULT '未分类'"))
            print("已为 blog 表添加 category 列")
        if 'view_count' not in columns:
            conn.execute(db.text("ALTER TABLE blog ADD COLUMN view_count INTEGER DEFAULT 0"))
            print("已为 blog 表添加 view_count 列")
        if 'hidden' not in columns:
            conn.execute(db.text("ALTER TABLE blog ADD COLUMN hidden BOOLEAN DEFAULT 0"))
            print("已为 blog 表添加 hidden 列")
        if 'pinned' not in columns:
            conn.execute(db.text("ALTER TABLE blog ADD COLUMN pinned BOOLEAN DEFAULT 0"))
            print("已为 blog 表添加 pinned 列")
        if 'pin_weight' not in columns:
            conn.execute(db.text("ALTER TABLE blog ADD COLUMN pin_weight INTEGER DEFAULT 0"))
            print("已为 blog 表添加 pin_weight 列")
        if 'created_at' not in columns:
            conn.execute(db.text("ALTER TABLE blog ADD COLUMN created_at DATETIME"))
            conn.execute(db.text("UPDATE blog SET created_at = datetime('now') WHERE created_at IS NULL"))
            print("已为 blog 表添加 created_at 列并回填已有记录")
        if 'sort_order' not in columns:
            conn.execute(db.text("ALTER TABLE blog ADD COLUMN sort_order INTEGER DEFAULT 0"))
            print("已为 blog 表添加 sort_order 列")

    # 为已有数据库添加索引（如果不存在）
    with db.engine.begin() as conn:
        existing_indexes = set()
        result = conn.execute(db.text("SELECT name FROM sqlite_master WHERE type='index' AND tbl_name='blog'"))
        for row in result:
            existing_indexes.add(row[0])

        indexes_to_add = [
            ('ix_blog_hidden', 'CREATE INDEX ix_blog_hidden ON blog (hidden)'),
            ('ix_blog_category', 'CREATE INDEX ix_blog_category ON blog (category)'),
            ('ix_blog_created_at', 'CREATE INDEX ix_blog_created_at ON blog (created_at)'),
            ('ix_blog_pinned', 'CREATE INDEX ix_blog_pinned ON blog (pinned)'),
        ]
        for idx_name, idx_sql in indexes_to_add:
            if idx_name not in existing_indexes:
                conn.execute(db.text(idx_sql))
                print(f"已创建索引 {idx_name}")

    # 清理过期的分享令牌
    from datetime import datetime
    from myApp.user import ShareToken
    expired = ShareToken.query.filter(ShareToken.expires_at < datetime.utcnow()).delete()
    if expired:
        db.session.commit()
        print(f"已清理 {expired} 条过期分享令牌")

    print("数据库表创建/更新成功")
