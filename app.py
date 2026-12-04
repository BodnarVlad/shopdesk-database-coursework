import os
from datetime import date
from pathlib import Path

from secrets import compare_digest, token_urlsafe

from flask import Flask, abort, flash, redirect, render_template, request, session as browser_session, url_for
from sqlalchemy import URL, create_engine, event, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from models import Base, Category, Customer, Order, OrderItem, Payment, Product
from reports import REPORTS, report_query

app = Flask(__name__)
app.secret_key = os.environ.get("SHOP_SECRET") or os.urandom(32)
db_path = Path(os.environ.get("SHOP_DB", Path(__file__).with_name("shop.sqlite3")))
engine = create_engine(URL.create("sqlite", database=str(db_path)))


@event.listens_for(engine, "connect")
def enable_foreign_keys(connection, _):
    connection.execute("PRAGMA foreign_keys=ON")


ENTITIES = {
    "customers": ("Покупці", Customer, [
        ("name", "Ім’я", "text"), ("email", "Електронна пошта", "email")]),
    "categories": ("Категорії", Category, [("name", "Назва", "text")]),
    "products": ("Товари", Product, [
        ("category_id", "Категорія", "categories"), ("name", "Назва", "text"),
        ("price_cents", "Ціна, коп.", "number"), ("stock", "Залишок, шт.", "number")]),
    "orders": ("Замовлення", Order, [
        ("customer_id", "Покупець", "customers"), ("placed_on", "Дата", "date"), ("status", "Стан", "status")]),
    "items": ("Позиції замовлень", OrderItem, [
        ("order_id", "Замовлення", "orders"), ("product_id", "Товар", "products"),
        ("quantity", "Кількість", "number"), ("price_cents", "Ціна на момент замовлення, коп.", "number")]),
    "payments": ("Оплати", Payment, [
        ("order_id", "Замовлення", "orders"), ("paid_on", "Дата оплати", "date"),
        ("amount_cents", "Сума, коп.", "number")]),
}
STATUSES = dict(NEW="Нове", PAID="Оплачено", SHIPPED="Відправлено", CANCELLED="Скасовано")


@app.before_request
def protect_forms():
    if request.method == "POST":
        expected = browser_session.get("csrf", "").encode()
        if not expected or not compare_digest(expected, request.form.get("csrf", "").encode()):
            abort(400)


def entity(key):
    if key not in ENTITIES:
        abort(404)
    return ENTITIES[key]


def options(session, fields):
    data = {"status": STATUSES}
    for _, _, kind in fields:
        if kind in ENTITIES and kind not in data:
            model = ENTITIES[kind][1]
            data[kind] = {obj.id: getattr(obj, "name", f"№{obj.id}")
                          for obj in session.scalars(select(model).order_by(model.id))}
    return data


def parse(fields, choices):
    values = {}
    for name, _, kind in fields:
        value = request.form.get(name, "").strip()
        if not value or len(value) > 254:
            raise ValueError("Заповніть усі поля. Максимальна довжина тексту 254 символи.")
        if kind == "date":
            value = date.fromisoformat(value)
        elif kind == "number" or kind in ENTITIES:
            value = int(value)
            if not 0 <= value <= 1_000_000_000:
                raise ValueError("Число поза допустимим діапазоном.")
        elif kind == "email" and ("@" not in value or value.startswith("@") or value.endswith("@")):
            raise ValueError("Вкажіть коректну електронну пошту.")
        if kind in choices and value not in choices[kind]:
            raise ValueError("Вибране значення відсутнє.")
        values[name] = value
    return values


@app.get("/")
def index():
    return redirect(url_for("records", key="products"))


@app.get("/records/<key>")
def records(key):
    title, model, fields = entity(key)
    with Session(engine) as session:
        rows = session.scalars(select(model).order_by(model.id)).all()
        return render_template("records.html", page="records", key=key, title=title, fields=fields,
                               rows=rows, choices=options(session, fields))


@app.route("/records/<key>/new", methods=["GET", "POST"])
@app.route("/records/<key>/<int:row_id>/edit", methods=["GET", "POST"])
def edit(key, row_id=None):
    title, model, fields = entity(key)
    with Session(engine) as session:
        row = model() if row_id is None else session.get(model, row_id)
        if row is None:
            abort(404)
        choices = options(session, fields)
        if request.method == "POST":
            try:
                for name, value in parse(fields, choices).items():
                    setattr(row, name, value)
                session.add(row)
                session.commit()
                flash("Запис збережено.")
                return redirect(url_for("records", key=key))
            except IntegrityError:
                session.rollback()
                flash("Запис порушує правило унікальності, зв’язку або допустимого значення.", "error")
            except ValueError as error:
                flash(str(error), "error")
            values = request.form
        else:
            values = {name: getattr(row, name, None) for name, _, _ in fields}
        return render_template("records.html", page="edit", key=key, title=title, fields=fields,
                               row_id=row_id, choices=choices, values=values)


@app.post("/records/<key>/<int:row_id>/delete")
def delete(key, row_id):
    _, model, _ = entity(key)
    with Session(engine) as session:
        row = session.get(model, row_id)
        if row is None:
            abort(404)
        try:
            session.delete(row)
            session.commit()
            flash("Запис видалено.")
        except IntegrityError:
            session.rollback()
            flash("На запис посилаються інші записи. Спочатку змініть або видаліть залежні записи.", "error")
    return redirect(url_for("records", key=key))


@app.get("/reports/<key>")
def reports(key):
    if key not in REPORTS:
        abort(404)
    title, columns = REPORTS[key]
    with Session(engine) as session:
        rows = session.execute(report_query(key)).all()
    return render_template("records.html", page="report", key=key, title=title, columns=columns, rows=rows)


@app.context_processor
def navigation():
    if "csrf" not in browser_session:
        browser_session["csrf"] = token_urlsafe(24)
    return {"entities": ENTITIES, "reports": REPORTS, "csrf": browser_session["csrf"]}


Base.metadata.create_all(engine)

if __name__ == "__main__":
    app.run(port=int(os.environ.get("SHOP_PORT", 5083)))
