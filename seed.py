from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import engine
from models import Category, Customer, Order, OrderItem, Payment, Product


def seed(session):
    if any(session.scalar(select(model.id).limit(1))
           for model in (Category, Customer, Product, Order, OrderItem, Payment)):
        print("База вже містить записи.")
        return
    session.add_all([
        Customer(id=1, name="Олена Демо", email="olena@example.com"),
        Customer(id=2, name="Андрій Демо", email="andriy@example.com"),
        Customer(id=3, name="Ірина Демо", email="iryna@example.com"),
        Category(id=1, name="Периферія"), Category(id=2, name="Кабелі"),
        Category(id=3, name="Зберігання"),
    ])
    session.flush()
    session.add_all([
        Product(id=1, category_id=1, name="Клавіатура", price_cents=135000, stock=12),
        Product(id=2, category_id=1, name="Миша", price_cents=75000, stock=4),
        Product(id=3, category_id=2, name="Кабель USB-C", price_cents=28500, stock=40),
        Product(id=4, category_id=3, name="Накопичувач SSD", price_cents=268000, stock=2),
        Product(id=5, category_id=2, name="Кабель HDMI", price_cents=34000, stock=15),
        Order(id=101, customer_id=1, placed_on=date(2026, 11, 21), status="PAID"),
        Order(id=102, customer_id=2, placed_on=date(2026, 11, 22), status="SHIPPED"),
        Order(id=103, customer_id=3, placed_on=date(2026, 11, 23), status="NEW"),
    ])
    session.flush()
    session.add_all([
        OrderItem(order_id=101, product_id=1, quantity=1, price_cents=135000),
        OrderItem(order_id=101, product_id=3, quantity=2, price_cents=28500),
        OrderItem(order_id=102, product_id=4, quantity=1, price_cents=268000),
        OrderItem(order_id=103, product_id=2, quantity=1, price_cents=75000),
        OrderItem(order_id=103, product_id=5, quantity=1, price_cents=34000),
        Payment(order_id=101, paid_on=date(2026, 11, 21), amount_cents=192000),
        Payment(order_id=102, paid_on=date(2026, 11, 22), amount_cents=268000),
    ])
    session.commit()
    print("Демонстраційні дані створено.")


if __name__ == "__main__":
    with Session(engine) as db:
        seed(db)
