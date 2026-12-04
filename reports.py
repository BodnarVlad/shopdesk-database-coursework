from sqlalchemy import func, select

from models import Category, Customer, Order, OrderItem, Payment, Product


REPORTS = {
    "stock": ("Низькі залишки", ("Товар", "Категорія", "Залишок")),
    "orders": ("Суми замовлень", ("№", "Покупець", "Стан", "Сума, грн")),
    "sales": ("Продажі за категоріями", ("Категорія", "Продано, шт.", "Сума, грн")),
    "customers": ("Активність покупців", ("Покупець", "Замовлень", "Оплачено, грн")),
    "unpaid": ("Замовлення без оплати", ("№", "Покупець", "Дата", "Стан")),
}


def report_query(key):
    line_total = OrderItem.quantity * OrderItem.price_cents
    if key == "stock":
        return (select(Product.name, Category.name, Product.stock)
                .join(Category).where(Product.stock <= 5).order_by(Product.stock, Product.id))
    if key == "orders":
        return (select(Order.id, Customer.name, Order.status, func.coalesce(func.sum(line_total), 0) / 100.0)
                .select_from(Order).join(Customer).outerjoin(OrderItem)
                .group_by(Order.id, Customer.name, Order.status).order_by(Order.id))
    if key == "sales":
        return (select(Category.name, func.sum(OrderItem.quantity), func.sum(line_total) / 100.0)
                .select_from(Category).join(Product).join(OrderItem).join(Order)
                .where(Order.status.in_(("PAID", "SHIPPED")))
                .group_by(Category.id, Category.name).order_by(Category.name))
    if key == "customers":
        return (select(Customer.name, func.count(Order.id), func.coalesce(func.sum(Payment.amount_cents), 0) / 100.0)
                .select_from(Customer).outerjoin(Order).outerjoin(Payment)
                .group_by(Customer.id, Customer.name).order_by(func.count(Order.id).desc(), Customer.id))
    return (select(Order.id, Customer.name, Order.placed_on, Order.status)
            .select_from(Order).join(Customer).outerjoin(Payment)
            .where(Payment.id.is_(None), Order.status == "NEW").order_by(Order.placed_on, Order.id))
