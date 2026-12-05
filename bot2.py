import asyncio
import os
from utils import *
from texts import texts
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import StatesGroup, State
from dotenv import load_dotenv
from aiogram import Bot, Dispatcher, types
from aiogram.filters import Command
from aiogram.types import Message
import sqlite3
from datetime import datetime

load_dotenv()
TOKEN = os.getenv("BOT_TOKEN")
bot = Bot(token=TOKEN)
dp = Dispatcher()
data = sqlite3.connect("../shop.db")
cur = data.cursor()


# Start the bot
# 启动机器人
async def main():
    create_tables(data)
    print("Бот работает!")
    await dp.start_polling(bot)


# States for adding a product
# 添加商品时使用的状态
class AddProduct(StatesGroup):
    name = State()
    description = State()
    price = State()
    count = State()
    img = State()


# States for editing a product
# 编辑商品时使用的状态
class EditProduct(StatesGroup):
    name = State()
    edit = State()
    edit_text = State()


# States for working with the cart
# 购物车操作时使用的状态
class CartProduct(StatesGroup):
    name = State()
    count = State()


# States for buying a product
# 购买商品时使用的状态
class BuyProduct(StatesGroup):
    name = State()
    count = State()
    confirm = State()

class ChooseLanguage(StatesGroup):
    language = State()


language_question = ("На каком языке вы хотите общаться?\n"
                     "Which language would you like to use?\n"
                     "您想使用哪种语言？\n\nРусский / English / 中文")


async def get_language(message: Message):
    cur.execute("select language from languages where user_id = ?", (message.from_user.id,))
    row = cur.fetchone()
    return {"lang": row[0] if row else None}


dp.message.filter(get_language)


@dp.message(Command("start"))
async def cmd_start(message: Message, state: FSMContext):
    await state.clear()
    clear_empty(data)
    data.commit()
    await state.set_state(ChooseLanguage.language)
    await message.answer(language_question)


@dp.message(ChooseLanguage.language)
async def choose_language(message: Message, state: FSMContext):
    answer = (message.text or "").strip().lower()
    if answer in ["русский", "russian", "俄语", "ru"]:
        lang = "ru"
    elif answer in ["английский", "english", "英语", "en"]:
        lang = "en"
    elif answer in ["китайский", "chinese", "中文", "汉语", "zh"]:
        lang = "zh"
    else:
        await message.answer(language_question)
        return
    cur.execute("insert or replace into languages (user_id, language) values (?, ?)",
                (message.from_user.id, lang))
    data.commit()
    await state.clear()
    text = texts[lang]["menu"]
    if check_admin(message, cur):
        text += texts[lang]["admin_menu"]
    await message.answer(text)


@dp.message(lambda message, lang: lang is None)
async def first_message(message: Message, state: FSMContext):
    await state.set_state(ChooseLanguage.language)
    await message.answer(language_question)


@dp.message(Command("cancel"))
async def cmd_cancel(message: Message, state: FSMContext, lang: str):
    await state.clear()
    await message.answer(texts[lang]["cancel"])


# Start adding a product
# 开始添加商品
@dp.message(Command("add"))
async def cmd_add(message: Message, state: FSMContext, lang: str):
    if check_admin(message, cur):
        await message.answer(texts[lang]["enter_name"])
        await state.set_state(AddProduct.name)
    else:
        await message.answer(texts[lang]["admin_only"])


# Save the product name
# 保存商品名称
@dp.message(AddProduct.name)
async def add_name(message: Message, state: FSMContext, lang: str):
    if check_name(message, cur):
        await message.answer(texts[lang]["duplicate_name"])
    else:
        await state.update_data(name=message.text)
        await message.answer(texts[lang]["enter_description"])
        await state.set_state(AddProduct.description)


# Save the product description
# 保存商品描述
@dp.message(AddProduct.description)
async def add_desc(message: Message, state: FSMContext, lang: str):
    await state.update_data(desc=message.text)
    await message.answer(texts[lang]["enter_price"])
    await state.set_state(AddProduct.price)


# Save the product price
# 保存商品价格
@dp.message(AddProduct.price)
async def add_price(message: Message, state: FSMContext, lang: str):
    price = check_number(message.text)
    if price is None:
        await message.answer(texts[lang]["positive_price"])
        return
    await state.update_data(price=price)
    await message.answer(texts[lang]["enter_count"])
    await state.set_state(AddProduct.count)


# Save the product quantity
# 保存商品数量
@dp.message(AddProduct.count)
async def add_count(message: Message, state: FSMContext, lang: str):
    count = check_number(message.text)
    if count is None:
        await message.answer(texts[lang]["positive_count"])
        return
    await state.update_data(count=count)
    await message.answer(texts[lang]["enter_image"])
    await state.set_state(AddProduct.img)


# Save the image and add the product to the database
# 保存图片并将商品添加到数据库
@dp.message(AddProduct.img)
async def add_count(message: Message, state: FSMContext, lang: str):
    await state.update_data(img=message.text)
    product = await state.get_data()
    data.execute("insert into shop (name,description,price,count,img) values (?,?,?,?,?)", list(product.values()))
    data.commit()
    await state.clear()
    await message.answer(texts[lang]["added"].format(product["name"], product["desc"], product["price"], product["count"], product["img"]))


# Start editing a product
# 开始编辑商品
@dp.message(Command("update"))
async def cmd_add(message: Message, state: FSMContext, lang: str):
    if check_admin(message, cur):
        await message.answer(texts[lang]["enter_name"])
        await state.set_state(EditProduct.name)
    else:
        await message.answer(texts[lang]["admin_only"])


# Save the product name for editing
# 保存需要编辑的商品名称
@dp.message(EditProduct.name)
async def edit_name(message: Message, state: FSMContext, lang: str):
    await state.update_data(name=message.text)
    await message.answer(texts[lang]["edit_field"])
    await state.set_state(EditProduct.edit)


# Select the field to edit
# 选择需要修改的字段
@dp.message(EditProduct.edit)
async def edit(message: Message, state: FSMContext, lang: str):
    if message.text in ["name", "description", "price", "count", "img"]:
        await state.update_data(edit=message.text)
        await message.answer(texts[lang]["new_value"])
        await state.set_state(EditProduct.edit_text)
    else:
        await message.answer(texts[lang]["choose_field"])


# Update the selected product field
# 更新选中的商品字段
@dp.message(EditProduct.edit_text)
async def edit_text(message: Message, state: FSMContext, lang: str):
    await state.update_data(edit_text=message.text)
    product = await state.get_data()
    if product["edit"] in ["price","count"] and check_number(message.text) is None:
        await message.answer(texts[lang]["positive_value"])
        return
    cur.execute(f"""update shop set {product["edit"]} = '{product["edit_text"]}' where name = '{product["name"]}'""")
    clear_empty(data)
    data.commit()
    await message.answer(texts[lang]["updated"])
    await state.clear()


# Show the product list
# 显示商品列表
@dp.message(Command("list"))
async def cmd_list(message: Message, lang: str):
    await message.answer(texts[lang]["catalog"].format(get_products_text(cur, lang)))


# Start buying a product
# 开始购买商品
@dp.message(Command("buy"))
async def cmd_buy(message: Message, state: FSMContext, lang: str):
    text = get_products_text(cur, lang)
    if text:
        await message.answer(texts[lang]["choose_product"].format(text))
        await state.set_state(BuyProduct.name)
    else:
        await message.answer(texts[lang]["empty_shop"])


# Check the selected product
# 检查选择的商品
@dp.message(BuyProduct.name)
async def buy_name(message: Message, state: FSMContext, lang: str):
    name = message.text
    cur.execute("select id, count from shop where name = ?", (name,))
    buy = cur.fetchone()
    if buy != None:
        await state.update_data(name=name)
        await message.answer(texts[lang]["in_stock"].format(buy[1]))
        await state.set_state(BuyProduct.count)
    else:
        await message.answer(texts[lang]["missing"])


# Check the quantity and calculate the total price
# 检查数量并计算总价格
@dp.message(BuyProduct.count)
async def Buy_count(message: Message, state: FSMContext, lang: str):
    user = message.from_user.id
    try:
        count = int(message.text)
        if count <= 0:
            await message.answer(texts[lang]["positive_count"])
            return
        await state.update_data(count=message.text)
        buy = await state.get_data()
        cur.execute(f"""select price,count from shop where name = '{buy["name"]}'""")
        price = cur.fetchone()
        tot_price = int(price[0]) * int(buy["count"])
        if int(buy["count"]) <= 0:
            await message.answer(texts[lang]["positive_count"])
            return
        if int(buy["count"]) > price[1]:
            await message.answer(texts[lang]["available"].format(price[1]))
            return
        await message.answer(
            texts[lang]["confirm"].format(buy['name'], buy["count"], price[0], tot_price)
        )
        await state.set_state(BuyProduct.confirm)
    except:
        await message.answer(texts[lang]["numeric_count"])
        return


# Confirm the purchase and update the stock
# 确认购买并更新库存
@dp.message(BuyProduct.confirm)
async def buy_confirm(message: Message, state: FSMContext, lang: str):
    answer = (message.text or "").strip().lower()
    if answer == {"ru": "да", "en": "yes", "zh": "是"}[lang]:
        user = message.from_user.id
        buy = await state.get_data()
        price, tot_price = make_order(user, buy["name"], buy["count"], data, cur)
        await state.clear()
        await message.answer(
            texts[lang]["purchased"].format(buy['name'], buy['count'], price, tot_price)
        )
        clear_empty(data)
        data.commit()
    else:
        await state.clear()
        await message.answer(texts[lang]["cancelled"])


# Start adding a product to the cart
# 开始将商品加入购物车
@dp.message(Command("cart"))
async def cmd_add_to_cart(message: Message, state: FSMContext, lang: str):
    text = get_products_text(cur, lang)
    if text:
        await message.answer(texts[lang]["choose_product"].format(text))
        await state.set_state(CartProduct.name)
    else:
        await message.answer(texts[lang]["empty_shop"])


# Check the selected product for the cart
# 检查购物车中选择的商品
@dp.message(CartProduct.name)
async def cart_name(message: Message, state: FSMContext, lang: str):
    name = message.text
    user = message.from_user.id
    cur.execute("select id, count from shop where name = ?", (name,))
    cart = cur.fetchone()
    cur.execute("select count from cart where name = ? and user = ?", (name,user ))
    x = cur.fetchall()
    if cart != None:
        curcount = cart[1] - sum(i[0] for i in x)
        await state.update_data(name=name)
        await message.answer(texts[lang]["in_stock"].format(curcount))
        await state.set_state(CartProduct.count)
    else:
        await message.answer(texts[lang]["missing"])


# Add the selected product to the cart
# 将选择的商品加入购物车
@dp.message(CartProduct.count)
async def Cart_count(message: Message, state: FSMContext, lang: str):
    user = message.from_user.id
    try:
        mes = int(message.text)
    except:
        await message.answer(texts[lang]["numeric_count"])
        return
    if mes <= 0:
        await message.answer(texts[lang]["positive_count"])
        return
    await state.update_data(count=mes)
    acart = await state.get_data()
    cur.execute("select price,count,img from shop where name = ?", (acart["name"],))
    cart = cur.fetchone()
    print(cart)
    cur.execute("select count from cart where name = ? and user = ?", (acart["name"], user))
    x = cur.fetchall()
    sum_count = sum(i[0] for i in x) + int(mes)
    print(sum(i[0] for i in x))
    if cart is None:
        await message.answer(texts[lang]["missing"])
        return
    if sum_count <= cart[1]:
        price = acart["count"] * cart[0]
        data.execute("insert into cart (user,name,count,price,image) values (?,?,?,?,?)",
                     [user, acart["name"], acart["count"], price,cart[2]])
        data.commit()
        await state.clear()
        await message.answer(
            texts[lang]["cart_added"].format(acart["name"], acart["count"], price)
        )
    else:
        await message.answer(
            texts[lang]["available"].format(cart[1])
        )


# Show the user's orders
# 显示用户的订单
@dp.message(Command("orders"))
async def cmd_list(message: Message, lang: str):
    user = message.from_user.id
    cur.execute(f"select date,name,tot_price,count from orders where user = {user}")
    orders = cur.fetchall()
    text = texts[lang]["my_orders"]
    for date, name, total_price, count in orders:
        text += (
            texts[lang]["order"].format(date, name, count, total_price)
        )
    await message.answer(text)


# Show all orders for the administrator
# 显示管理员的所有订单
@dp.message(Command("all_orders"))
async def cmd_list(message: Message, lang: str):
    if check_admin(message, cur):
        cur.execute("select user,date,name,tot_price,count from orders")
        orders = cur.fetchall()
        text = texts[lang]["all_orders"]
        for user, date, name, total_price, count in orders:
            userinfo = await bot.get_chat(user)
            text += (
                texts[lang]["user_order"].format(userinfo.username, date, name, count, total_price)
            )
        await message.answer(text)
    else:
        await message.answer(texts[lang]["admin_only"])


# Add the current user to the admin table
# 将当前用户添加到管理员表
@dp.message(Command("admin5987"))
async def cmd_list(message: Message, lang: str):
    user_id = message.from_user.id
    cur.execute(f"select user_id from admin where user_id = {user_id}")
    usid = cur.fetchone()
    if usid is None:
        cur.execute("insert into admin (user_id) values (?)", (user_id,))
        data.commit()
        await message.answer(texts[lang]["admin_granted"])
    else:
        await message.answer(texts[lang]["already_admin"])


# Show the current user's cart
# 显示当前用户的购物车
@dp.message(Command("cart_list"))
async def cmd_clist(message: Message, lang: str):
    user = message.from_user.id
    cur.execute(f"select name,count,price,image from cart where user = {user}")
    cart = cur.fetchall()
    tot_price = 0
    text = texts[lang]["your_cart"]
    for name, count, price,image in cart:
        tot_price += price
        text += texts[lang]["cart_item"].format(name, count, price, image)
    await message.answer(texts[lang]["cart_total"].format(text, tot_price))


@dp.message(Command("cart_clear"))
async def cart_clear(message: Message, state: FSMContext, lang: str):
    user_id = message.from_user.id
    cur.execute(f"delete from cart where user = {user_id}")
    await message.answer(texts[lang]["cart_cleared"])


# Buy all products from the cart
# 购买购物车中的所有商品
@dp.message(Command("cart_buy"))
async def cmd_cbuy(message: Message, lang: str):
    user = message.from_user.id
    cur.execute("select name, count, price from cart where user = ?", (user,))
    cart_items = cur.fetchall()
    if not cart_items:
        await message.answer(texts[lang]["empty_cart"])
        return

    # Sum the quantity of the same products in the cart
    # 合并购物车中相同商品的数量
    cart_count = {}
    for name, count, price in cart_items:
        cart_count[name] = cart_count.get(name, 0) + count

    # Check the stock before buying
    # 购买前检查库存
    for name, count in cart_count.items():
        cur.execute("select count from shop where name = ?", (name,))
        product = cur.fetchone()
        if product is None:
            await message.answer(texts[lang]["gone"].format(name))
            return
        if count > product[0]:
            await message.answer(
                texts[lang]["short_stock"].format(name, product[0], count)
            )
            return

    total_price = 0
    for name, count, price in cart_items:
        shop_price, item_price = make_order(user, name, count, data, cur)
        total_price += item_price
    clear_empty(data)
    data.commit()
    await message.answer(
        texts[lang]["checkout"].format(len(cart_items), total_price)
    )


# Run the bot
# 运行机器人
asyncio.run(main())
