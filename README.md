# MyShop - 个人独立电商平台

一个基于 **Flask + SQLite** 的完整个人独立电商平台示例，包含前台商城、用户系统、购物车、下单流程和后台管理。

## 功能模块

- 用户注册 / 登录 / 退出
- 商品列表、搜索、详情页
- 购物车（加入、修改数量、删除）
- 结算下单（库存校验、订单生成、扣减库存）
- 我的订单
- 管理后台（统计看板、商品创建、商品上下架）

## 技术栈

- Python 3.10+
- Flask
- SQLite（内置数据库）
- Jinja2 模板
- 纯 CSS

## 快速启动

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

启动后访问：

- 前台：`http://127.0.0.1:5000`
- 管理员默认账号：`admin@example.com`
- 管理员默认密码：`admin123`

## 项目结构

```text
.
├── app.py
├── requirements.txt
├── templates/
│   ├── base.html
│   ├── index.html
│   ├── product_detail.html
│   ├── login.html
│   ├── register.html
│   ├── cart.html
│   ├── checkout.html
│   ├── orders.html
│   └── admin_dashboard.html
└── static/
    └── style.css
```

## 可扩展建议

- 接入支付网关（Stripe/支付宝/微信支付）
- 增加订单详情页、发货管理、退款流程
- 增加地址簿、优惠券、评价系统
- 接入对象存储作为商品图片 CDN
- 接入 Celery/Redis 实现异步任务
