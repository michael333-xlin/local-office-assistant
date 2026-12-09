# -*- coding: utf-8 -*-
"""按路由表分发请求。

每个 app/routes/ 里的接口类用类属性 routes 声明自己负责的地址，server.py 用 merge_routes 合并成总表：
    pages        GET 静态页面：地址 -> (文件名, Content-Type)
    get          GET 公开接口：地址 -> 方法名，方法无参数
    get_prefix   GET 前缀匹配：[(前缀, 方法名)]，方法参数为去掉前缀后的部分
    post         POST 公开接口：地址 -> 方法名，方法无参数
    admin_get    GET 管理接口（已校验密码）：地址 -> 方法名，参数为查询字符串 qs
    admin_upload POST 管理上传（已校验密码，不读 JSON）：地址 -> 方法名，参数为地址
    admin_post   POST 管理接口（已校验密码，已读 JSON）：地址 -> 方法名，参数为请求 JSON
"""

from urllib.parse import parse_qs, urlparse

TABLES = ("pages", "get", "get_prefix", "post", "admin_get", "admin_upload", "admin_post")


def merge_routes(*classes):
    """合并各接口类的路由表；同一地址被声明两次时直接报错，避免悄悄覆盖。"""
    merged = {t: ([] if t == "get_prefix" else {}) for t in TABLES}
    for cls in classes:
        for t, table in cls.__dict__.get("routes", {}).items():
            if t not in merged:
                raise ValueError("unknown route table %s in %s" % (t, cls.__name__))
            if t == "get_prefix":
                merged[t].extend(table)
                continue
            dup = set(table) & set(merged[t])
            if dup:
                raise ValueError("duplicate routes %s in %s" % (sorted(dup), cls.__name__))
            merged[t].update(table)
    return merged


class Router:
    """do_GET / do_POST：查表分发。ROUTES 由 server.py 在组合 Handler 时设置。"""

    ROUTES = {t: ([] if t == "get_prefix" else {}) for t in TABLES}

    def do_GET(self):
        u = urlparse(self.path)
        path, qs = u.path, parse_qs(u.query)
        r = self.ROUTES
        if path in r["pages"]:
            return self.send_static(*r["pages"][path])
        if path in r["get"]:
            return getattr(self, r["get"][path])()
        for prefix, name in r["get_prefix"]:
            if path.startswith(prefix):
                return getattr(self, name)(path[len(prefix):])
        if not path.startswith("/api/admin/"):
            return self.send_error(404)
        if not self.is_admin():
            return
        if path in r["admin_get"]:
            return getattr(self, r["admin_get"][path])(qs)
        return self.send_error(404)

    def do_POST(self):
        path = urlparse(self.path).path
        r = self.ROUTES
        if path in r["post"]:
            return getattr(self, r["post"][path])()
        if not path.startswith("/api/admin/"):
            return self.send_error(404)
        if not self.is_admin():
            return
        try:
            if path in r["admin_upload"]:
                return getattr(self, r["admin_upload"][path])(path)
            data = self.read_json()
            if path in r["admin_post"]:
                return getattr(self, r["admin_post"][path])(data)
        except ValueError as e:
            return self.send_json({"error": str(e) if str(e) != "too_large" else "内容太大"}, 400)
        return self.send_error(404)
