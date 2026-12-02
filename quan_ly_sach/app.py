import re
from datetime import datetime
from flask import Flask, render_template, request, redirect, url_for, session, flash
from flask_sqlalchemy import SQLAlchemy
from flask_wtf import FlaskForm
from wtforms import StringField, TextAreaField, RadioField
from wtforms.validators import DataRequired, Optional, Email, ValidationError
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship
from sqlalchemy import String, Text, Float, Integer, ForeignKey, DateTime

app = Flask(__name__)

app.config["SECRET_KEY"] = "secret_key_nha_sach"
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///quanly_sach.db"


class Base(DeclarativeBase):
    pass


db = SQLAlchemy(model_class=Base)
db.init_app(app)


class Category(db.Model):
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    description: Mapped[str] = mapped_column(Text, default="")

    books: Mapped[list["Book"]] = relationship(back_populates="category")


class Book(db.Model):
    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False, unique=True)
    author: Mapped[str] = mapped_column(String(100), nullable=False)
    nhaxuatban: Mapped[str] = mapped_column(String(200), default="")
    namxuatban: Mapped[int] = mapped_column(Integer, nullable=True)
    price: Mapped[float] = mapped_column(Float, default=0)
    quantity: Mapped[int] = mapped_column(Integer, default=0)  # Tồn kho
    description: Mapped[str] = mapped_column(Text, default="")
    anhbia: Mapped[str] = mapped_column(String(255), default="")

    category_id: Mapped[int] = mapped_column(ForeignKey("category.id"), nullable=False)
    category: Mapped["Category"] = relationship(back_populates="books")

    order_items: Mapped[list["OrderItem"]] = relationship(back_populates="book")


class Order(db.Model):
    id: Mapped[int] = mapped_column(primary_key=True)
    hoten: Mapped[str] = mapped_column(String(100), nullable=False)
    sodienthoai: Mapped[str] = mapped_column(String(15), nullable=False)
    email: Mapped[str] = mapped_column(String(100), default="")
    diachi: Mapped[str] = mapped_column(String(255), nullable=False)
    ghichu: Mapped[str] = mapped_column(Text, default="")
    thanhtoan: Mapped[str] = mapped_column(String(50), default="Tiền mặt khi nhận hàng")

    tamtinh: Mapped[float] = mapped_column(Float, default=0)
    phigiaohang: Mapped[float] = mapped_column(Float, default=0)
    tongtien: Mapped[float] = mapped_column(Float, default=0)

    trangthai: Mapped[str] = mapped_column(String(50), default="Chờ xác nhận")

    ngaydat: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
    ngaygiao: Mapped[datetime] = mapped_column(DateTime, nullable=True)
    ngayhoantat: Mapped[datetime] = mapped_column(DateTime, nullable=True)
    ngayhuy: Mapped[datetime] = mapped_column(DateTime, nullable=True)

    items: Mapped[list["OrderItem"]] = relationship(back_populates="order")


class OrderItem(db.Model):
    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("order.id"), nullable=False)
    book_id: Mapped[int] = mapped_column(ForeignKey("book.id"), nullable=False)

    soluong: Mapped[int] = mapped_column(Integer, nullable=False)
    dongia: Mapped[float] = mapped_column(Float, nullable=False)

    order: Mapped["Order"] = relationship(back_populates="items")
    book: Mapped["Book"] = relationship(back_populates="order_items")


with app.app_context():
    db.create_all()


class FormDatHang(FlaskForm):
    hoten = StringField(
        "Họ tên *", validators=[DataRequired(message="Vui lòng nhập họ tên.")]
    )
    sodienthoai = StringField(
        "Số điện thoại *",
        validators=[DataRequired(message="Vui lòng nhập số điện thoại.")],
    )
    email = StringField(
        "Email", validators=[Optional(), Email(message="Email không hợp lệ.")]
    )
    diachi = TextAreaField(
        "Địa chỉ giao hàng *",
        validators=[DataRequired(message="Vui lòng nhập địa chỉ.")],
    )
    ghichu = TextAreaField("Ghi chú")
    thanhtoan = RadioField(
        "Thanh toán *",
        choices=[
            ("Tiền mặt khi nhận hàng", "Tiền mặt khi nhận hàng"),
            ("Chuyển khoản", "Chuyển khoản"),
        ],
        default="Tiền mặt khi nhận hàng",
    )

    def validate_sodienthoai(self, field):
        if not re.match(r"^0\d{9}$", field.data or ""):
            raise ValidationError("Số điện thoại gồm 10 chữ số, bắt đầu bằng 0.")


@app.context_processor
def inject_cart_count():
    gio_hang = session.get("gio_hang", {})
    tong_so_luong = sum(gio_hang.values())
    return dict(tong_so_luong_gio_hang=tong_so_luong)


@app.get("/books")
@app.get("/")
def danh_sach_sach():
    tu_khoa = request.args.get("tu_khoa", "").strip()
    ma_danh_muc = request.args.get("ma_danh_muc", type=int)

    cau_lenh = db.select(Book)

    if tu_khoa:
        cau_lenh = cau_lenh.where(
            (Book.title.ilike(f"%{tu_khoa}%")) | (Book.author.ilike(f"%{tu_khoa}%"))
        )

    if ma_danh_muc:
        cau_lenh = cau_lenh.where(Book.category_id == ma_danh_muc)

    danh_sach = db.session.scalars(cau_lenh.order_by(Book.id.desc())).all()
    tat_ca_danh_muc = db.session.scalars(
        db.select(Category).order_by(Category.name)
    ).all()

    return render_template(
        "books.html",
        danh_sach_sach=danh_sach,
        tat_ca_danh_muc=tat_ca_danh_muc,
        tu_khoa=tu_khoa,
        ma_danh_muc_chon=ma_danh_muc,
    )


@app.get("/books/<int:ma_sach>")
def chi_tiet_sach(ma_sach):
    sach = db.session.get(Book, ma_sach)
    if not sach:
        return render_template("404.html"), 404

    gio_hang = session.get("gio_hang", {})
    so_luong_da_co = gio_hang.get(str(ma_sach), 0)
    so_luong_con_lai_co_the_mua = max(0, sach.quantity - so_luong_da_co)

    return render_template(
        "book_detail.html",
        sach=sach,
        so_luong_da_co=so_luong_da_co,
        so_luong_con_lai_co_the_mua=so_luong_con_lai_co_the_mua,
    )


@app.post("/gio-hang/them/<int:ma_sach>")
def them_vao_gio(ma_sach):
    sach = db.session.get(Book, ma_sach)
    if not sach:
        flash("Sách không tồn tại!", "danger")
        return redirect(request.referrer or url_for("danh_sach_sach"))

    try:
        so_luong_mua = int(request.form.get("so_luong", 1))
    except ValueError:
        so_luong_mua = 1

    if so_luong_mua <= 0:
        flash("Số lượng mua không hợp lệ!", "danger")
        return redirect(request.referrer or url_for("danh_sach_sach"))

    gio_hang = session.get("gio_hang", {})
    ma_sach_chuoi = str(ma_sach)
    so_luong_hien_co = gio_hang.get(ma_sach_chuoi, 0)

    if so_luong_hien_co + so_luong_mua > sach.quantity:
        con_lai = sach.quantity - so_luong_hien_co
        flash(
            f"Không đủ hàng! Trong giỏ đã có {so_luong_hien_co}, chỉ có thể mua thêm tối đa {con_lai} cuốn.",
            "danger",
        )
        return redirect(request.referrer or url_for("danh_sach_sach"))

    gio_hang[ma_sach_chuoi] = so_luong_hien_co + so_luong_mua
    session["gio_hang"] = gio_hang
    session.modified = True

    flash(f"Đã thêm {so_luong_mua} × {sach.title} vào giỏ hàng.", "success")
    return redirect(request.referrer or url_for("xem_gio_hang"))


@app.get("/cart")
@app.get("/gio-hang")
def xem_gio_hang():
    gio_hang = session.get("gio_hang", {})
    danh_sach_mon_hang = []
    tong_tien = 0

    if gio_hang:
        ds_ma_sach = [int(ma) for ma in gio_hang.keys()]
        sach_trong_db = db.session.scalars(
            db.select(Book).where(Book.id.in_(ds_ma_sach))
        ).all()
        tra_cuu_sach = {s.id: s for s in sach_trong_db}

        for ma_chuoi, so_luong in gio_hang.items():
            sach = tra_cuu_sach.get(int(ma_chuoi))
            if sach:
                thanh_tien = sach.price * so_luong
                tong_tien += thanh_tien
                danh_sach_mon_hang.append(
                    {"sach": sach, "so_luong": so_luong, "thanh_tien": thanh_tien}
                )

    return render_template(
        "cart.html", danh_sach_mon_hang=danh_sach_mon_hang, tong_tien=tong_tien
    )


@app.post("/gio-hang/cap-nhat/<int:ma_sach>")
def cap_nhat_gio_hang(ma_sach):
    hanh_dong = request.form.get("hanh_dong")
    gio_hang = session.get("gio_hang", {})
    ma_sach_chuoi = str(ma_sach)
    sach = db.session.get(Book, ma_sach)

    if ma_sach_chuoi in gio_hang:
        if hanh_dong == "tang":
            if sach and gio_hang[ma_sach_chuoi] < sach.quantity:
                gio_hang[ma_sach_chuoi] += 1
            else:
                flash("Đã đạt số lượng tồn kho tối đa!", "warning")
        elif hanh_dong == "giam":
            gio_hang[ma_sach_chuoi] -= 1
            if gio_hang[ma_sach_chuoi] <= 0:
                gio_hang.pop(ma_sach_chuoi, None)
        elif hanh_dong == "xoa":
            gio_hang.pop(ma_sach_chuoi, None)

        session["gio_hang"] = gio_hang
        session.modified = True

    return redirect(url_for("xem_gio_hang"))


@app.post("/gio-hang/xoa-tat-ca")
def xoa_toan_bo_gio_hang():
    session.pop("gio_hang", None)
    flash("Đã làm trống giỏ hàng.", "info")
    return redirect(url_for("xem_gio_hang"))


@app.route("/checkout", methods=["GET", "POST"])
def thanh_toan():
    gio_hang = session.get("gio_hang", {})
    if not gio_hang:
        flash("Giỏ hàng trống! Vui lòng chọn sách trước khi đặt hàng.", "warning")
        return redirect(url_for("xem_gio_hang"))

    ds_ma_sach = [int(ma) for ma in gio_hang.keys()]
    sach_trong_db = db.session.scalars(
        db.select(Book).where(Book.id.in_(ds_ma_sach))
    ).all()
    tra_cuu_sach = {s.id: s for s in sach_trong_db}

    danh_sach_mon = []
    tamtinh = 0
    for ma_str, qty in gio_hang.items():
        sach = tra_cuu_sach.get(int(ma_str))
        if sach:
            thanh_tien = sach.price * qty
            tamtinh += thanh_tien
            danh_sach_mon.append(
                {"sach": sach, "so_luong": qty, "thanh_tien": thanh_tien}
            )

    phigiaohang = 0 if tamtinh >= 200000 else 20000
    tong_thanh_toan = tamtinh + phigiaohang

    form = FormDatHang()

    if form.validate_on_submit():
        for mon in danh_sach_mon:
            sach = mon["sach"]
            qty = mon["so_luong"]
            if sach.quantity < qty:
                flash(
                    f"Sách '{sach.title}' không đủ hàng (chỉ còn {sach.quantity} cuốn). Vui lòng cập nhật lại giỏ hàng!",
                    "danger",
                )
                return redirect(url_for("xem_gio_hang"))

        don_hang = Order(
            hoten=form.hoten.data,
            sodienthoai=form.sodienthoai.data,
            email=form.email.data or "",
            diachi=form.diachi.data,
            ghichu=form.ghichu.data or "",
            thanhtoan=form.thanhtoan.data,
            tamtinh=tamtinh,
            phigiaohang=phigiaohang,
            tongtien=tong_thanh_toan,
            trangthai="Chờ xác nhận",
        )
        db.session.add(don_hang)
        db.session.flush()

        for mon in danh_sach_mon:
            sach = mon["sach"]
            qty = mon["so_luong"]
            chi_tiet = OrderItem(
                order_id=don_hang.id,
                book_id=sach.id,
                soluong=qty,
                dongia=sach.price,
            )
            sach.quantity -= qty
            db.session.add(chi_tiet)

        db.session.commit()

        session.pop("gio_hang", None)
        flash("Đặt hàng thành công!", "success")
        return redirect(url_for("dat_hang_thanh_cong", ma_don=don_hang.id))

    return render_template(
        "checkout.html",
        form=form,
        danh_sach_mon=danh_sach_mon,
        tamtinh=tamtinh,
        phigiaohang=phigiaohang,
        tong_thanh_toan=tong_thanh_toan,
    )


@app.get("/orders/<int:ma_don>")
def dat_hang_thanh_cong(ma_don):
    don_hang = db.session.get(Order, ma_don)
    if not don_hang:
        return render_template("404.html"), 404
    return render_template("order_success.html", don_hang=don_hang)


@app.route("/admin")
@app.route("/dashboard")
def tong_quan_admin():
    hom_nay = datetime.now()
    thang_hien_tai = hom_nay.month
    nam_hien_tai = hom_nay.year

    so_dau_sach = db.session.scalar(db.select(db.func.count(Book.id))) or 0
    so_don_cho = (
        db.session.scalar(
            db.select(db.func.count(Order.id)).where(Order.trangthai == "Chờ xác nhận")
        )
        or 0
    )
    doanh_thu_thang = (
        db.session.scalar(
            db.select(db.func.sum(Order.tongtien))
            .where(Order.trangthai == "Hoàn tất")
            .where(db.extract("month", Order.ngaydat) == thang_hien_tai)
            .where(db.extract("year", Order.ngaydat) == nam_hien_tai)
        )
        or 0
    )
    so_sach_sap_het = (
        db.session.scalar(db.select(db.func.count(Book.id)).where(Book.quantity <= 5))
        or 0
    )

    don_hang_moi_nhat = db.session.scalars(
        db.select(Order).order_by(Order.ngaydat.desc()).limit(5)
    ).all()
    ds_sach_sap_het = db.session.scalars(
        db.select(Book).where(Book.quantity <= 5).order_by(Book.quantity.asc())
    ).all()

    return render_template(
        "admin_dashboard.html",
        so_dau_sach=so_dau_sach,
        so_don_cho=so_don_cho,
        doanh_thu_thang=doanh_thu_thang,
        so_sach_sap_het=so_sach_sap_het,
        thang_hien_tai=thang_hien_tai,
        don_hang_moi_nhat=don_hang_moi_nhat,
        ds_sach_sap_het=ds_sach_sap_het,
    )


@app.route("/admin/books")
@app.route("/sach")
def quan_ly_sach():
    tu_khoa = request.args.get("tu_khoa", "").strip()
    ma_danh_muc = request.args.get("ma_danh_muc", type=int)
    loc_ton_kho = request.args.get("loc_ton_kho", "")

    cau_lenh = db.select(Book)

    if tu_khoa:
        cau_lenh = cau_lenh.where(
            (Book.title.ilike(f"%{tu_khoa}%")) | (Book.author.ilike(f"%{tu_khoa}%"))
        )
    if ma_danh_muc:
        cau_lenh = cau_lenh.where(Book.category_id == ma_danh_muc)

    if loc_ton_kho == "het_hang":
        cau_lenh = cau_lenh.where(Book.quantity == 0)
    elif loc_ton_kho == "sap_het":
        cau_lenh = cau_lenh.where((Book.quantity > 0) & (Book.quantity <= 5))
    elif loc_ton_kho == "con_hang":
        cau_lenh = cau_lenh.where(Book.quantity > 5)

    ds_sach = db.session.scalars(cau_lenh.order_by(Book.id.desc())).all()
    tat_ca_danh_muc = db.session.scalars(
        db.select(Category).order_by(Category.name)
    ).all()

    return render_template(
        "admin_books.html",
        ds_sach=ds_sach,
        tat_ca_danh_muc=tat_ca_danh_muc,
        tu_khoa=tu_khoa,
        ma_danh_muc_chon=ma_danh_muc,
        loc_ton_kho=loc_ton_kho,
    )


@app.route("/admin/books/new", methods=["GET", "POST"])
def them_sach_moi():
    return _xu_ly_form_sach(sach=None)


@app.route("/admin/books/<int:ma_sach>/edit", methods=["GET", "POST"])
@app.route("/sua-sach/<int:ma_sach>", methods=["GET", "POST"])
def sua_sach_admin(ma_sach):
    sach = db.session.get(Book, ma_sach)
    if not sach:
        flash("Không tìm thấy sách!", "danger")
        return redirect(url_for("quan_ly_sach"))
    return _xu_ly_form_sach(sach=sach)


def _xu_ly_form_sach(sach):
    tat_ca_danh_muc = db.session.scalars(
        db.select(Category).order_by(Category.name)
    ).all()

    if request.method == "POST":
        ten_sach = request.form.get("title", "").strip()
        tac_gia = request.form.get("author", "").strip()
        nhaxuatban = request.form.get("nhaxuatban", "").strip()
        namxuatban = request.form.get("namxuatban", type=int)
        gia = request.form.get("price", type=float) or 0
        ton_kho = request.form.get("quantity", type=int) or 0
        ma_danh_muc = request.form.get("category_id", type=int)
        mo_ta = request.form.get("description", "").strip()

        sach_trung = db.session.scalar(
            db.select(Book).where(db.func.lower(Book.title) == db.func.lower(ten_sach))
        )
        if sach_trung and (sach is None or sach_trung.id != sach.id):
            flash(f"Tên sách '{ten_sach}' đã tồn tại!", "danger")
            return render_template(
                "book_form.html", sach=sach, tat_ca_danh_muc=tat_ca_danh_muc
            )

        if gia < 1000:
            flash("Giá sách tối thiểu là 1.000 đ!", "danger")
            return render_template(
                "book_form.html", sach=sach, tat_ca_danh_muc=tat_ca_danh_muc
            )

        if ton_kho < 0:
            flash("Tồn kho không được âm!", "danger")
            return render_template(
                "book_form.html", sach=sach, tat_ca_danh_muc=tat_ca_danh_muc
            )

        if sach is None:
            sach = Book()
            db.session.add(sach)

        sach.title = ten_sach
        sach.author = tac_gia
        sach.nhaxuatban = nhaxuatban
        sach.namxuatban = namxuatban
        sach.price = gia
        sach.quantity = ton_kho
        sach.category_id = ma_danh_muc
        sach.description = mo_ta

        db.session.commit()
        flash("Lưu thông tin sách thành công!", "success")
        return redirect(url_for("quan_ly_sach"))

    return render_template("book_form.html", sach=sach, tat_ca_danh_muc=tat_ca_danh_muc)


@app.post("/admin/books/<int:ma_sach>/delete")
@app.post("/xoa-sach/<int:ma_sach>")
def xoa_sach_admin(ma_sach):
    sach = db.session.get(Book, ma_sach)
    if not sach:
        flash("Không tìm thấy sách!", "danger")
        return redirect(url_for("quan_ly_sach"))

    if len(sach.order_items) > 0:
        flash(
            f"Không thể xoá '{sach.title}' vì sách này đã có trong đơn hàng của khách!",
            "danger",
        )
        return redirect(url_for("quan_ly_sach"))

    db.session.delete(sach)
    db.session.commit()
    flash(f"Đã xoá sách '{sach.title}' thành công.", "success")
    return redirect(url_for("quan_ly_sach"))


@app.route("/admin/categories", methods=["GET", "POST"])
@app.route("/danh-muc", methods=["GET", "POST"])
def quan_ly_danh_muc():
    if request.method == "POST":
        ten = request.form.get("name", "").strip()
        mo_ta = request.form.get("description", "").strip()

        if not ten:
            flash("Tên danh mục không được để trống!", "danger")
            return redirect(url_for("quan_ly_danh_muc"))

        da_ton_tai = db.session.scalar(
            db.select(Category).where(
                db.func.lower(Category.name) == db.func.lower(ten)
            )
        )
        if da_ton_tai:
            flash(f"Danh mục '{ten}' đã tồn tại!", "danger")
            return redirect(url_for("quan_ly_danh_muc"))

        danh_muc_moi = Category(name=ten, description=mo_ta)
        db.session.add(danh_muc_moi)
        db.session.commit()
        flash(f"Đã thêm danh mục '{ten}' thành công!", "success")
        return redirect(url_for("quan_ly_danh_muc"))

    ds_thong_ke = db.session.execute(
        db.select(Category, db.func.count(Book.id).label("so_sach"))
        .outerjoin(Book, Category.id == Book.category_id)
        .group_by(Category.id)
        .order_by(Category.name)
    ).all()

    return render_template("categories.html", ds_thong_ke=ds_thong_ke)


@app.post("/admin/categories/<int:ma_danh_muc>/delete")
@app.post("/xoa-danh-muc/<int:ma_danh_muc>")
def xoa_danh_muc(ma_danh_muc):
    danh_muc = db.session.get(Category, ma_danh_muc)
    if not danh_muc:
        flash("Không tìm thấy danh mục!", "danger")
        return redirect(url_for("quan_ly_danh_muc"))

    so_sach = len(danh_muc.books)
    if so_sach > 0:
        flash(
            f"Không thể xoá '{danh_muc.name}': còn {so_sach} cuốn sách đang thuộc danh mục này!",
            "danger",
        )
    else:
        db.session.delete(danh_muc)
        db.session.commit()
        flash(f"Đã xoá danh mục '{danh_muc.name}' thành công.", "success")

    return redirect(url_for("quan_ly_danh_muc"))


@app.route("/admin/orders")
def quan_ly_don_hang():
    trang_thai = request.args.get("status", "").strip()
    tu_khoa = request.args.get("q", "").strip()

    thong_ke_trang_thai = dict(
        db.session.execute(
            db.select(Order.trangthai, db.func.count(Order.id)).group_by(
                Order.trangthai
            )
        ).all()
    )
    tong_tat_ca_don = sum(thong_ke_trang_thai.values())

    cau_lenh = db.select(Order)

    if trang_thai and trang_thai != "all":
        cau_lenh = cau_lenh.where(Order.trangthai == trang_thai)

    if tu_khoa:
        ma_so_don = int(tu_khoa.lstrip("#")) if tu_khoa.lstrip("#").isdigit() else -1
        cau_lenh = cau_lenh.where(
            (Order.hoten.ilike(f"%{tu_khoa}%"))
            | (Order.sodienthoai.ilike(f"%{tu_khoa}%"))
            | (Order.id == ma_so_don)
        )

    ds_don_hang = db.session.scalars(cau_lenh.order_by(Order.ngaydat.desc())).all()
    tong_gia_tri_loc = sum(d.tongtien for d in ds_don_hang)

    return render_template(
        "admin_orders.html",
        ds_don_hang=ds_don_hang,
        trang_thai=trang_thai,
        tu_khoa=tu_khoa,
        thong_ke_trang_thai=thong_ke_trang_thai,
        tong_tat_ca_don=tong_tat_ca_don,
        tong_gia_tri_loc=tong_gia_tri_loc,
    )


@app.route("/admin/orders/<int:ma_don>", methods=["GET", "POST"])
def chi_tiet_don_hang_admin(ma_don):
    don_hang = db.session.get(Order, ma_don)
    if not don_hang:
        flash("Không tìm thấy đơn hàng!", "danger")
        return redirect(url_for("quan_ly_don_hang"))

    if request.method == "POST":
        hanh_dong = request.form.get("hanh_dong")

        if hanh_dong == "huy_don":
            if don_hang.trangthai in ["Chờ xác nhận", "Đang giao"]:
                for item in don_hang.items:
                    item.book.quantity += item.soluong
                don_hang.trangthai = "Đã huỷ"
                don_hang.ngayhuy = datetime.now()
                db.session.commit()
                flash(
                    f"Đã huỷ đơn hàng #{don_hang.id} và hoàn lại tồn kho thành công!",
                    "info",
                )
            else:
                flash("Đơn hàng này không thể huỷ được nữa!", "warning")

        elif hanh_dong == "cap_nhat":
            trang_thai_moi = request.form.get("trang_thai_moi")
            hop_le = False

            if don_hang.trangthai == "Chờ xác nhận" and trang_thai_moi == "Đang giao":
                don_hang.trangthai = "Đang giao"
                don_hang.ngaygiao = datetime.now()
                hop_le = True
            elif don_hang.trangthai == "Đang giao" and trang_thai_moi == "Hoàn tất":
                don_hang.trangthai = "Hoàn tất"
                don_hang.ngayhoantat = datetime.now()
                hop_le = True

            if hop_le:
                db.session.commit()
                flash(
                    f"Đã cập nhật trạng thái đơn hàng #{don_hang.id} thành '{trang_thai_moi}'.",
                    "success",
                )
            else:
                flash("Chuyển đổi trạng thái không hợp lệ!", "danger")

        return redirect(url_for("chi_tiet_don_hang_admin", ma_don=don_hang.id))

    return render_template("admin_order_detail.html", don_hang=don_hang)


if __name__ == "__main__":
    app.run(debug=True)
