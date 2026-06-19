from __future__ import annotations

import calendar
import csv
import io
import os
import sqlite3
from datetime import datetime, date, timedelta
from functools import wraps
from pathlib import Path

from flask import (
    Flask,
    Response,
    flash,
    g,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "instance" / "ordens_servico.sqlite3"

STATUSES = ["Aberta", "Agendada", "Em andamento", "Aguardando cliente", "Finalizada", "Cancelada"]
PRIORITIES = ["Baixa", "Média", "Alta", "Urgente"]

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("OS_APP_SECRET", "troque-esta-chave-em-producao")
app.config["DATABASE"] = str(DB_PATH)


def get_db() -> sqlite3.Connection:
    if "db" not in g:
        DB_PATH.parent.mkdir(parents=True, exist_ok=True)
        g.db = sqlite3.connect(app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(error=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def query(sql: str, args: tuple = (), one: bool = False):
    cur = get_db().execute(sql, args)
    rows = cur.fetchall()
    cur.close()
    return (rows[0] if rows else None) if one else rows


def execute(sql: str, args: tuple = ()) -> int:
    db = get_db()
    cur = db.execute(sql, args)
    db.commit()
    return int(cur.lastrowid)


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("user_id"):
            return redirect(url_for("login", next=request.path))
        return view(*args, **kwargs)

    return wrapped


@app.template_filter("money")
def money(value):
    try:
        amount = float(value or 0)
        return f"R$ {amount:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    except (TypeError, ValueError):
        return "R$ 0,00"


@app.template_filter("dt")
def format_datetime(value):
    if not value:
        return "—"
    try:
        value = str(value).replace("T", " ")
        parsed = datetime.fromisoformat(value)
        return parsed.strftime("%d/%m/%Y %H:%M")
    except Exception:
        return str(value)


@app.template_filter("date_br")
def date_br(value):
    if not value:
        return "—"
    try:
        return datetime.fromisoformat(str(value)[:10]).strftime("%d/%m/%Y")
    except Exception:
        return str(value)


def status_class(status: str) -> str:
    return {
        "Aberta": "status-open",
        "Agendada": "status-scheduled",
        "Em andamento": "status-progress",
        "Aguardando cliente": "status-waiting",
        "Finalizada": "status-done",
        "Cancelada": "status-cancelled",
    }.get(status, "status-open")


def priority_class(priority: str) -> str:
    return {
        "Baixa": "priority-low",
        "Média": "priority-medium",
        "Alta": "priority-high",
        "Urgente": "priority-urgent",
    }.get(priority, "priority-medium")


@app.context_processor
def inject_globals():
    company = query("SELECT * FROM company_settings WHERE id = 1", one=True) if "db" in g else None
    operational_endpoints = {
        "dashboard", "agenda", "orders", "order_detail", "order_new", "order_edit",
        "order_print", "reports", "export_orders_csv"
    }
    admin_endpoints = {"admin_dashboard", "clients", "client_detail", "technicians", "technician_toggle", "services", "settings"}
    finance_endpoints = {"finance"}
    endpoint = request.endpoint or "dashboard"
    if endpoint in admin_endpoints:
        active_panel = "admin"
    elif endpoint in finance_endpoints:
        active_panel = "finance"
    else:
        active_panel = "operational"
    return {
        "STATUSES": STATUSES,
        "PRIORITIES": PRIORITIES,
        "status_class": status_class,
        "priority_class": priority_class,
        "company": company,
        "current_year": date.today().year,
        "active_panel": active_panel,
        "operational_endpoints": operational_endpoints,
        "admin_endpoints": admin_endpoints,
        "finance_endpoints": finance_endpoints,
    }


def init_db():
    db = get_db()
    db.executescript(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            name TEXT NOT NULL,
            password_hash TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS company_settings (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            name TEXT NOT NULL,
            document TEXT,
            email TEXT,
            phone TEXT,
            address TEXT,
            city TEXT,
            state TEXT,
            logo_url TEXT
        );

        CREATE TABLE IF NOT EXISTS clients (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            type TEXT DEFAULT 'Empresa',
            document TEXT,
            email TEXT,
            phone TEXT,
            contact_name TEXT,
            address TEXT,
            city TEXT,
            state TEXT,
            notes TEXT,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS technicians (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT,
            phone TEXT,
            specialty TEXT,
            active INTEGER NOT NULL DEFAULT 1,
            color TEXT DEFAULT '#2563eb',
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS services (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            description TEXT,
            base_price REAL DEFAULT 0,
            default_checklist TEXT,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS equipment (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            client_id INTEGER NOT NULL,
            tag TEXT,
            name TEXT NOT NULL,
            model TEXT,
            serial TEXT,
            location TEXT,
            notes TEXT,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(client_id) REFERENCES clients(id)
        );

        CREATE TABLE IF NOT EXISTS service_orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_number TEXT UNIQUE NOT NULL,
            client_id INTEGER NOT NULL,
            technician_id INTEGER,
            service_id INTEGER,
            equipment_id INTEGER,
            title TEXT NOT NULL,
            description TEXT,
            address TEXT,
            city TEXT,
            state TEXT,
            scheduled_at TEXT,
            due_at TEXT,
            completed_at TEXT,
            priority TEXT NOT NULL DEFAULT 'Média',
            status TEXT NOT NULL DEFAULT 'Aberta',
            source TEXT DEFAULT 'Interno',
            contact_name TEXT,
            contact_phone TEXT,
            estimated_price REAL DEFAULT 0,
            final_price REAL DEFAULT 0,
            internal_notes TEXT,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(client_id) REFERENCES clients(id),
            FOREIGN KEY(technician_id) REFERENCES technicians(id),
            FOREIGN KEY(service_id) REFERENCES services(id),
            FOREIGN KEY(equipment_id) REFERENCES equipment(id)
        );

        CREATE TABLE IF NOT EXISTS checklist_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id INTEGER NOT NULL,
            label TEXT NOT NULL,
            done INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(order_id) REFERENCES service_orders(id)
        );

        CREATE TABLE IF NOT EXISTS comments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id INTEGER NOT NULL,
            author TEXT NOT NULL DEFAULT 'Admin',
            body TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(order_id) REFERENCES service_orders(id)
        );

        CREATE TABLE IF NOT EXISTS history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id INTEGER NOT NULL,
            field TEXT NOT NULL,
            old_value TEXT,
            new_value TEXT,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(order_id) REFERENCES service_orders(id)
        );
        """
    )
    db.commit()

    if not query("SELECT id FROM users LIMIT 1", one=True):
        execute(
            "INSERT INTO users (username, name, password_hash) VALUES (?, ?, ?)",
            ("admin", "Administrador", generate_password_hash("admin123")),
        )

    if not query("SELECT id FROM company_settings WHERE id = 1", one=True):
        execute(
            """INSERT INTO company_settings (id, name, document, email, phone, address, city, state)
               VALUES (1, ?, ?, ?, ?, ?, ?, ?)""",
            (
                "Virtual Service",
                "00.000.000/0001-00",
                "contato@suaempresa.com.br",
                "(00) 00000-0000",
                "Rua Principal, 100",
                "Sua Cidade",
                "UF",
            ),
        )

    if not query("SELECT id FROM clients LIMIT 1", one=True):
        seed_data()


def seed_data():
    clients = [
        ("Condomínio Alpha", "Empresa", "12.345.678/0001-90", "sindico@alpha.com", "(11) 98888-1000", "Marcos Lima", "Av. Central, 1500", "São Paulo", "SP", "Cliente com contrato mensal."),
        ("Clínica Vida Mais", "Empresa", "98.765.432/0001-10", "adm@vidamais.com", "(11) 97777-2200", "Fernanda Alves", "Rua Saúde, 420", "São Paulo", "SP", "Atendimento preferencial pela manhã."),
        ("Carlos Roberto", "Pessoa Física", "123.456.789-00", "carlos@email.com", "(11) 96666-3300", "Carlos Roberto", "Rua das Flores, 84", "Osasco", "SP", "Cliente residencial."),
    ]
    for row in clients:
        execute(
            """INSERT INTO clients (name, type, document, email, phone, contact_name, address, city, state, notes)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            row,
        )

    technicians = [
        ("Ana Técnica", "ana@suaempresa.com.br", "(11) 99999-0101", "Instalação e manutenção", 1, "#2563eb"),
        ("Bruno Campo", "bruno@suaempresa.com.br", "(11) 99999-0202", "Elétrica e redes", 1, "#16a34a"),
        ("Diego Suporte", "diego@suaempresa.com.br", "(11) 99999-0303", "Preventiva e checklist", 1, "#f97316"),
    ]
    for row in technicians:
        execute(
            "INSERT INTO technicians (name, email, phone, specialty, active, color) VALUES (?, ?, ?, ?, ?, ?)",
            row,
        )

    services = [
        ("Manutenção preventiva", "Visita técnica de prevenção, testes e limpeza.", 280.00, "Verificar integridade visual\nTestar funcionamento\nRegistrar fotos\nOrientar responsável\nColetar assinatura"),
        ("Instalação", "Instalação completa com parametrização e teste final.", 450.00, "Conferir material\nInstalar equipamento\nConfigurar sistema\nExecutar teste final\nTreinar usuário"),
        ("Chamado corretivo", "Atendimento para falha, parada ou reclamação do cliente.", 180.00, "Diagnosticar problema\nExecutar correção\nValidar com cliente\nRegistrar causa provável"),
    ]
    for row in services:
        execute("INSERT INTO services (name, description, base_price, default_checklist) VALUES (?, ?, ?, ?)", row)

    equipment_rows = [
        (1, "EQ-ALPHA-001", "Central de monitoramento", "CMX-300", "SN12345", "Portaria", "Equipamento crítico."),
        (2, "EQ-VIDA-001", "Servidor local", "SRV-Pro", "SN45678", "Sala TI", "Backup semanal."),
        (3, "EQ-CAR-001", "Roteador residencial", "RTX-1200", "SN98765", "Sala", "Garantia até 2027."),
    ]
    for row in equipment_rows:
        execute("""INSERT INTO equipment (client_id, tag, name, model, serial, location, notes)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""", row)

    create_order_seed("OS-20260619-0001", 1, 1, 1, 1, "Preventiva mensal - Portaria", "Realizar vistoria completa na central da portaria.", "Av. Central, 1500", "São Paulo", "SP", "2026-06-20T09:00", "2026-06-20T12:00", "Alta", "Agendada", 280.00)
    create_order_seed("OS-20260619-0002", 2, 2, 3, 2, "Falha no servidor local", "Cliente relatou lentidão e travamentos no sistema interno.", "Rua Saúde, 420", "São Paulo", "SP", "2026-06-19T14:00", "2026-06-19T18:00", "Urgente", "Em andamento", 350.00)
    create_order_seed("OS-20260619-0003", 3, 3, 2, 3, "Instalação roteador novo", "Instalar e configurar roteador com rede para convidados.", "Rua das Flores, 84", "Osasco", "SP", "2026-06-23T10:30", "2026-06-23T12:30", "Média", "Aberta", 450.00)


def create_order_seed(order_number, client_id, technician_id, service_id, equipment_id, title, desc, address, city, state, scheduled_at, due_at, priority, status, estimated_price):
    order_id = execute(
        """INSERT INTO service_orders
        (order_number, client_id, technician_id, service_id, equipment_id, title, description, address, city, state, scheduled_at, due_at, priority, status, estimated_price, contact_name, contact_phone)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?,
                (SELECT contact_name FROM clients WHERE id = ?), (SELECT phone FROM clients WHERE id = ?))""",
        (order_number, client_id, technician_id, service_id, equipment_id, title, desc, address, city, state, scheduled_at, due_at, priority, status, estimated_price, client_id, client_id),
    )
    service = query("SELECT default_checklist FROM services WHERE id = ?", (service_id,), one=True)
    for item in (service["default_checklist"] or "").splitlines():
        if item.strip():
            execute("INSERT INTO checklist_items (order_id, label, done) VALUES (?, ?, ?)", (order_id, item.strip(), 1 if status == "Finalizada" else 0))
    execute("INSERT INTO comments (order_id, author, body) VALUES (?, ?, ?)", (order_id, "Sistema", "Ordem de serviço criada automaticamente como exemplo."))


def next_order_number() -> str:
    prefix = datetime.now().strftime("OS-%Y%m%d")
    row = query("SELECT COUNT(*) AS total FROM service_orders WHERE order_number LIKE ?", (f"{prefix}%",), one=True)
    return f"{prefix}-{int(row['total']) + 1:04d}"


def dashboard_stats():
    total_open = query("SELECT COUNT(*) AS total FROM service_orders WHERE status NOT IN ('Finalizada', 'Cancelada')", one=True)["total"]
    due_today = query("SELECT COUNT(*) AS total FROM service_orders WHERE date(due_at) = date('now') AND status NOT IN ('Finalizada', 'Cancelada')", one=True)["total"]
    urgent = query("SELECT COUNT(*) AS total FROM service_orders WHERE priority = 'Urgente' AND status NOT IN ('Finalizada', 'Cancelada')", one=True)["total"]
    revenue_month = query("SELECT COALESCE(SUM(CASE WHEN final_price > 0 THEN final_price ELSE estimated_price END), 0) AS total FROM service_orders WHERE strftime('%Y-%m', created_at) = strftime('%Y-%m', 'now')", one=True)["total"]
    clients_count = query("SELECT COUNT(*) AS total FROM clients", one=True)["total"]
    technicians_count = query("SELECT COUNT(*) AS total FROM technicians WHERE active = 1", one=True)["total"]
    return {
        "open": total_open,
        "due_today": due_today,
        "urgent": urgent,
        "revenue_month": revenue_month,
        "clients": clients_count,
        "technicians": technicians_count,
    }


def parse_float(value: str | None) -> float:
    if not value:
        return 0.0
    return float(str(value).replace(".", "").replace(",", ".")) if "," in str(value) else float(value)


@app.route("/login", methods=["GET", "POST"])
def login():
    init_db()
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        user = query("SELECT * FROM users WHERE username = ?", (username,), one=True)
        if user and check_password_hash(user["password_hash"], password):
            session.clear()
            session["user_id"] = user["id"]
            session["user_name"] = user["name"]
            return redirect(request.args.get("next") or url_for("dashboard"))
        flash("Usuário ou senha inválidos.", "error")
    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.route("/operacional")
@login_required
def operacional():
    return redirect(url_for("dashboard"))


@app.route("/")
@login_required
def dashboard():
    init_db()
    status_counts = query("SELECT status, COUNT(*) AS total FROM service_orders GROUP BY status")
    priority_counts = query("SELECT priority, COUNT(*) AS total FROM service_orders GROUP BY priority")
    upcoming = query(
        """SELECT o.*, c.name AS client_name, t.name AS technician_name
           FROM service_orders o
           JOIN clients c ON c.id = o.client_id
           LEFT JOIN technicians t ON t.id = o.technician_id
           WHERE o.status NOT IN ('Finalizada', 'Cancelada')
           ORDER BY datetime(o.scheduled_at) ASC, o.priority DESC
           LIMIT 8"""
    )
    recent = query(
        """SELECT o.*, c.name AS client_name, t.name AS technician_name
           FROM service_orders o
           JOIN clients c ON c.id = o.client_id
           LEFT JOIN technicians t ON t.id = o.technician_id
           ORDER BY datetime(o.created_at) DESC
           LIMIT 8"""
    )
    technician_load = query(
        """SELECT t.name, t.color, COUNT(o.id) AS total
           FROM technicians t
           LEFT JOIN service_orders o ON o.technician_id = t.id AND o.status NOT IN ('Finalizada', 'Cancelada')
           WHERE t.active = 1
           GROUP BY t.id
           ORDER BY total DESC"""
    )
    return render_template(
        "dashboard.html",
        stats=dashboard_stats(),
        status_counts=status_counts,
        priority_counts=priority_counts,
        upcoming=upcoming,
        recent=recent,
        technician_load=technician_load,
    )


@app.route("/orders")
@login_required
def orders():
    init_db()
    status = request.args.get("status", "")
    priority = request.args.get("priority", "")
    q = request.args.get("q", "").strip()
    technician_id = request.args.get("technician_id", "")
    clauses = []
    params: list = []
    if status:
        clauses.append("o.status = ?")
        params.append(status)
    if priority:
        clauses.append("o.priority = ?")
        params.append(priority)
    if technician_id:
        clauses.append("o.technician_id = ?")
        params.append(technician_id)
    if q:
        clauses.append("(o.order_number LIKE ? OR o.title LIKE ? OR c.name LIKE ? OR o.description LIKE ?)")
        params.extend([f"%{q}%"] * 4)
    where = "WHERE " + " AND ".join(clauses) if clauses else ""
    rows = query(
        f"""SELECT o.*, c.name AS client_name, t.name AS technician_name, s.name AS service_name
             FROM service_orders o
             JOIN clients c ON c.id = o.client_id
             LEFT JOIN technicians t ON t.id = o.technician_id
             LEFT JOIN services s ON s.id = o.service_id
             {where}
             ORDER BY CASE o.priority WHEN 'Urgente' THEN 1 WHEN 'Alta' THEN 2 WHEN 'Média' THEN 3 ELSE 4 END,
                      datetime(o.scheduled_at) ASC""",
        tuple(params),
    )
    technicians = query("SELECT * FROM technicians WHERE active = 1 ORDER BY name")
    return render_template("orders.html", orders=rows, technicians=technicians, filters=request.args)


@app.route("/orders/new", methods=["GET", "POST"])
@login_required
def order_new():
    init_db()
    clients = query("SELECT * FROM clients ORDER BY name")
    technicians = query("SELECT * FROM technicians WHERE active = 1 ORDER BY name")
    services = query("SELECT * FROM services ORDER BY name")
    equipment = query("SELECT e.*, c.name AS client_name FROM equipment e JOIN clients c ON c.id = e.client_id ORDER BY c.name, e.name")

    if request.method == "POST":
        service_id = request.form.get("service_id") or None
        service = query("SELECT * FROM services WHERE id = ?", (service_id,), one=True) if service_id else None
        checklist_text = request.form.get("checklist", "").strip()
        if not checklist_text and service:
            checklist_text = service["default_checklist"] or ""
        status = request.form.get("status") or "Aberta"
        completed_at = datetime.now().isoformat(timespec="minutes") if status == "Finalizada" else None
        order_id = execute(
            """INSERT INTO service_orders
               (order_number, client_id, technician_id, service_id, equipment_id, title, description, address, city, state,
                scheduled_at, due_at, priority, status, source, contact_name, contact_phone, estimated_price, final_price, internal_notes, completed_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                next_order_number(),
                request.form.get("client_id"),
                request.form.get("technician_id") or None,
                service_id,
                request.form.get("equipment_id") or None,
                request.form.get("title"),
                request.form.get("description"),
                request.form.get("address"),
                request.form.get("city"),
                request.form.get("state"),
                request.form.get("scheduled_at") or None,
                request.form.get("due_at") or None,
                request.form.get("priority") or "Média",
                status,
                request.form.get("source") or "Interno",
                request.form.get("contact_name"),
                request.form.get("contact_phone"),
                parse_float(request.form.get("estimated_price")),
                parse_float(request.form.get("final_price")),
                request.form.get("internal_notes"),
                completed_at,
            ),
        )
        for line in checklist_text.splitlines():
            label = line.strip()
            if label:
                execute("INSERT INTO checklist_items (order_id, label) VALUES (?, ?)", (order_id, label))
        execute("INSERT INTO history (order_id, field, old_value, new_value) VALUES (?, ?, ?, ?)", (order_id, "Criação", "", "OS criada"))
        flash("Ordem de serviço criada com sucesso.", "success")
        return redirect(url_for("order_detail", order_id=order_id))

    return render_template("order_form.html", order=None, clients=clients, technicians=technicians, services=services, equipment=equipment)


@app.route("/orders/<int:order_id>", methods=["GET", "POST"])
@login_required
def order_detail(order_id: int):
    init_db()
    order = get_order(order_id)
    if not order:
        flash("Ordem de serviço não encontrada.", "error")
        return redirect(url_for("orders"))

    if request.method == "POST":
        action = request.form.get("action")
        if action == "status":
            new_status = request.form.get("status")
            old_status = order["status"]
            completed_at = datetime.now().isoformat(timespec="minutes") if new_status == "Finalizada" else None
            execute("UPDATE service_orders SET status = ?, completed_at = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?", (new_status, completed_at, order_id))
            execute("INSERT INTO history (order_id, field, old_value, new_value) VALUES (?, ?, ?, ?)", (order_id, "Status", old_status, new_status))
            flash("Status atualizado.", "success")
        elif action == "checklist":
            checked_ids = set(request.form.getlist("done"))
            items = query("SELECT id FROM checklist_items WHERE order_id = ?", (order_id,))
            for item in items:
                execute("UPDATE checklist_items SET done = ? WHERE id = ?", (1 if str(item["id"]) in checked_ids else 0, item["id"]))
            flash("Checklist atualizado.", "success")
        elif action == "comment":
            body = request.form.get("body", "").strip()
            if body:
                execute("INSERT INTO comments (order_id, author, body) VALUES (?, ?, ?)", (order_id, session.get("user_name", "Admin"), body))
                flash("Comentário adicionado.", "success")
        elif action == "add_checklist_item":
            label = request.form.get("label", "").strip()
            if label:
                execute("INSERT INTO checklist_items (order_id, label) VALUES (?, ?)", (order_id, label))
                flash("Item adicionado ao checklist.", "success")
        return redirect(url_for("order_detail", order_id=order_id))

    checklist = query("SELECT * FROM checklist_items WHERE order_id = ? ORDER BY id", (order_id,))
    comments = query("SELECT * FROM comments WHERE order_id = ? ORDER BY datetime(created_at) DESC", (order_id,))
    history = query("SELECT * FROM history WHERE order_id = ? ORDER BY datetime(created_at) DESC", (order_id,))
    return render_template("order_detail.html", order=order, checklist=checklist, comments=comments, history=history)


def get_order(order_id: int):
    return query(
        """SELECT o.*, c.name AS client_name, c.document AS client_document, c.email AS client_email, c.phone AS client_phone,
                  t.name AS technician_name, t.email AS technician_email, t.phone AS technician_phone, t.color AS technician_color,
                  s.name AS service_name, s.description AS service_description,
                  e.tag AS equipment_tag, e.name AS equipment_name, e.model AS equipment_model, e.serial AS equipment_serial, e.location AS equipment_location
           FROM service_orders o
           JOIN clients c ON c.id = o.client_id
           LEFT JOIN technicians t ON t.id = o.technician_id
           LEFT JOIN services s ON s.id = o.service_id
           LEFT JOIN equipment e ON e.id = o.equipment_id
           WHERE o.id = ?""",
        (order_id,),
        one=True,
    )


@app.route("/orders/<int:order_id>/edit", methods=["GET", "POST"])
@login_required
def order_edit(order_id: int):
    init_db()
    order = get_order(order_id)
    if not order:
        flash("Ordem de serviço não encontrada.", "error")
        return redirect(url_for("orders"))
    clients = query("SELECT * FROM clients ORDER BY name")
    technicians = query("SELECT * FROM technicians WHERE active = 1 ORDER BY name")
    services = query("SELECT * FROM services ORDER BY name")
    equipment = query("SELECT e.*, c.name AS client_name FROM equipment e JOIN clients c ON c.id = e.client_id ORDER BY c.name, e.name")
    if request.method == "POST":
        old_status = order["status"]
        new_status = request.form.get("status") or old_status
        completed_at = order["completed_at"]
        if new_status == "Finalizada" and not completed_at:
            completed_at = datetime.now().isoformat(timespec="minutes")
        elif new_status != "Finalizada":
            completed_at = None
        execute(
            """UPDATE service_orders SET
               client_id = ?, technician_id = ?, service_id = ?, equipment_id = ?, title = ?, description = ?, address = ?, city = ?, state = ?,
               scheduled_at = ?, due_at = ?, priority = ?, status = ?, source = ?, contact_name = ?, contact_phone = ?,
               estimated_price = ?, final_price = ?, internal_notes = ?, completed_at = ?, updated_at = CURRENT_TIMESTAMP
               WHERE id = ?""",
            (
                request.form.get("client_id"),
                request.form.get("technician_id") or None,
                request.form.get("service_id") or None,
                request.form.get("equipment_id") or None,
                request.form.get("title"),
                request.form.get("description"),
                request.form.get("address"),
                request.form.get("city"),
                request.form.get("state"),
                request.form.get("scheduled_at") or None,
                request.form.get("due_at") or None,
                request.form.get("priority") or "Média",
                new_status,
                request.form.get("source") or "Interno",
                request.form.get("contact_name"),
                request.form.get("contact_phone"),
                parse_float(request.form.get("estimated_price")),
                parse_float(request.form.get("final_price")),
                request.form.get("internal_notes"),
                completed_at,
                order_id,
            ),
        )
        if old_status != new_status:
            execute("INSERT INTO history (order_id, field, old_value, new_value) VALUES (?, ?, ?, ?)", (order_id, "Status", old_status, new_status))
        flash("Ordem de serviço atualizada.", "success")
        return redirect(url_for("order_detail", order_id=order_id))
    return render_template("order_form.html", order=order, clients=clients, technicians=technicians, services=services, equipment=equipment)


@app.route("/orders/<int:order_id>/print")
@login_required
def order_print(order_id: int):
    init_db()
    order = get_order(order_id)
    checklist = query("SELECT * FROM checklist_items WHERE order_id = ? ORDER BY id", (order_id,))
    return render_template("order_print.html", order=order, checklist=checklist)


@app.route("/clients", methods=["GET", "POST"])
@login_required
def clients():
    init_db()
    if request.method == "POST":
        execute(
            """INSERT INTO clients (name, type, document, email, phone, contact_name, address, city, state, notes)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                request.form.get("name"),
                request.form.get("type") or "Empresa",
                request.form.get("document"),
                request.form.get("email"),
                request.form.get("phone"),
                request.form.get("contact_name"),
                request.form.get("address"),
                request.form.get("city"),
                request.form.get("state"),
                request.form.get("notes"),
            ),
        )
        flash("Cliente cadastrado.", "success")
        return redirect(url_for("clients"))
    q = request.args.get("q", "").strip()
    if q:
        rows = query("SELECT * FROM clients WHERE name LIKE ? OR document LIKE ? OR contact_name LIKE ? ORDER BY name", (f"%{q}%", f"%{q}%", f"%{q}%"))
    else:
        rows = query("SELECT * FROM clients ORDER BY name")
    return render_template("clients.html", clients=rows)


@app.route("/clients/<int:client_id>", methods=["GET", "POST"])
@login_required
def client_detail(client_id: int):
    init_db()
    client = query("SELECT * FROM clients WHERE id = ?", (client_id,), one=True)
    if not client:
        flash("Cliente não encontrado.", "error")
        return redirect(url_for("clients"))
    if request.method == "POST":
        if request.form.get("action") == "equipment":
            execute(
                "INSERT INTO equipment (client_id, tag, name, model, serial, location, notes) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (client_id, request.form.get("tag"), request.form.get("name"), request.form.get("model"), request.form.get("serial"), request.form.get("location"), request.form.get("notes")),
            )
            flash("Equipamento cadastrado.", "success")
        else:
            execute(
                """UPDATE clients SET name=?, type=?, document=?, email=?, phone=?, contact_name=?, address=?, city=?, state=?, notes=? WHERE id=?""",
                (request.form.get("name"), request.form.get("type"), request.form.get("document"), request.form.get("email"), request.form.get("phone"), request.form.get("contact_name"), request.form.get("address"), request.form.get("city"), request.form.get("state"), request.form.get("notes"), client_id),
            )
            flash("Cliente atualizado.", "success")
        return redirect(url_for("client_detail", client_id=client_id))
    equipment_rows = query("SELECT * FROM equipment WHERE client_id = ? ORDER BY name", (client_id,))
    orders_rows = query("SELECT * FROM service_orders WHERE client_id = ? ORDER BY datetime(created_at) DESC", (client_id,))
    return render_template("client_detail.html", client=client, equipment=equipment_rows, orders=orders_rows)


@app.route("/technicians", methods=["GET", "POST"])
@login_required
def technicians():
    init_db()
    if request.method == "POST":
        execute(
            "INSERT INTO technicians (name, email, phone, specialty, active, color) VALUES (?, ?, ?, ?, ?, ?)",
            (request.form.get("name"), request.form.get("email"), request.form.get("phone"), request.form.get("specialty"), 1 if request.form.get("active") else 0, request.form.get("color") or "#2563eb"),
        )
        flash("Técnico cadastrado.", "success")
        return redirect(url_for("technicians"))
    rows = query(
        """SELECT t.*, COUNT(o.id) AS active_orders
           FROM technicians t
           LEFT JOIN service_orders o ON o.technician_id = t.id AND o.status NOT IN ('Finalizada', 'Cancelada')
           GROUP BY t.id
           ORDER BY t.active DESC, t.name"""
    )
    return render_template("technicians.html", technicians=rows)


@app.route("/technicians/<int:technician_id>/toggle", methods=["POST"])
@login_required
def technician_toggle(technician_id: int):
    init_db()
    tech = query("SELECT active FROM technicians WHERE id = ?", (technician_id,), one=True)
    if tech:
        execute("UPDATE technicians SET active = ? WHERE id = ?", (0 if tech["active"] else 1, technician_id))
        flash("Status do técnico atualizado.", "success")
    return redirect(url_for("technicians"))


@app.route("/services", methods=["GET", "POST"])
@login_required
def services():
    init_db()
    if request.method == "POST":
        execute(
            "INSERT INTO services (name, description, base_price, default_checklist) VALUES (?, ?, ?, ?)",
            (request.form.get("name"), request.form.get("description"), parse_float(request.form.get("base_price")), request.form.get("default_checklist")),
        )
        flash("Serviço cadastrado.", "success")
        return redirect(url_for("services"))
    rows = query("SELECT * FROM services ORDER BY name")
    return render_template("services.html", services=rows)



@app.route("/admin")
@login_required
def admin_dashboard():
    init_db()
    summary = {
        "clients": query("SELECT COUNT(*) AS total FROM clients", one=True)["total"],
        "technicians": query("SELECT COUNT(*) AS total FROM technicians", one=True)["total"],
        "services": query("SELECT COUNT(*) AS total FROM services", one=True)["total"],
        "equipment": query("SELECT COUNT(*) AS total FROM equipment", one=True)["total"],
    }
    latest_clients = query("SELECT * FROM clients ORDER BY datetime(created_at) DESC LIMIT 6")
    latest_services = query("SELECT * FROM services ORDER BY datetime(created_at) DESC LIMIT 6")
    return render_template("admin_dashboard.html", summary=summary, latest_clients=latest_clients, latest_services=latest_services)


@app.route("/financeiro")
@login_required
def finance():
    init_db()
    cards = {
        "month_total": query("""SELECT COALESCE(SUM(CASE WHEN final_price > 0 THEN final_price ELSE estimated_price END), 0) AS total
                              FROM service_orders WHERE strftime('%Y-%m', created_at) = strftime('%Y-%m', 'now')""", one=True)["total"],
        "finalized_month": query("""SELECT COALESCE(SUM(CASE WHEN final_price > 0 THEN final_price ELSE estimated_price END), 0) AS total
                                  FROM service_orders WHERE status = 'Finalizada' AND strftime('%Y-%m', completed_at) = strftime('%Y-%m', 'now')""", one=True)["total"],
        "pending_value": query("""SELECT COALESCE(SUM(CASE WHEN final_price > 0 THEN final_price ELSE estimated_price END), 0) AS total
                                FROM service_orders WHERE status NOT IN ('Finalizada','Cancelada')""", one=True)["total"],
        "average_ticket": query("""SELECT COALESCE(AVG(CASE WHEN final_price > 0 THEN final_price ELSE estimated_price END), 0) AS total
                                  FROM service_orders WHERE status != 'Cancelada'""", one=True)["total"],
    }
    monthly = query("""SELECT strftime('%Y-%m', created_at) AS month, COUNT(*) AS total_os,
                             COALESCE(SUM(CASE WHEN final_price > 0 THEN final_price ELSE estimated_price END),0) AS revenue
                      FROM service_orders
                      GROUP BY strftime('%Y-%m', created_at)
                      ORDER BY month DESC LIMIT 12""")
    by_client = query("""SELECT c.name AS client, COUNT(o.id) AS total_os,
                               COALESCE(SUM(CASE WHEN o.final_price > 0 THEN o.final_price ELSE o.estimated_price END),0) AS revenue
                        FROM service_orders o JOIN clients c ON c.id = o.client_id
                        WHERE o.status != 'Cancelada'
                        GROUP BY c.id ORDER BY revenue DESC LIMIT 10""")
    receivables = query("""SELECT o.*, c.name AS client_name, t.name AS technician_name
                           FROM service_orders o
                           JOIN clients c ON c.id = o.client_id
                           LEFT JOIN technicians t ON t.id = o.technician_id
                           WHERE o.status NOT IN ('Finalizada','Cancelada')
                           ORDER BY datetime(o.due_at) ASC LIMIT 12""")
    return render_template("finance.html", cards=cards, monthly=monthly, by_client=by_client, receivables=receivables)


@app.route("/agenda")
@login_required
def agenda():
    init_db()
    view = request.args.get("view", "calendario")
    if view not in {"calendario", "diario", "lista"}:
        view = "calendario"
    today = date.today()
    selected_date_raw = request.args.get("date") or today.isoformat()
    try:
        selected_date = datetime.fromisoformat(selected_date_raw[:10]).date()
    except Exception:
        selected_date = today
    month_raw = request.args.get("month") or selected_date.strftime("%Y-%m")
    try:
        year, month = map(int, month_raw.split("-"))
    except Exception:
        year, month = today.year, today.month
    month_start = date(year, month, 1)
    _, days_in_month = calendar.monthrange(year, month)
    month_end = date(year, month, days_in_month)
    prev_month = (month_start - timedelta(days=1)).strftime("%Y-%m")
    next_month = (month_end + timedelta(days=1)).strftime("%Y-%m")

    start_weekday = month_start.weekday()  # 0 = segunda
    days = []
    for _ in range(start_weekday):
        days.append(None)
    for day_num in range(1, days_in_month + 1):
        d = date(year, month, day_num)
        days.append({"date": d, "orders": []})
    while len(days) % 7 != 0:
        days.append(None)

    month_orders = query("""SELECT o.*, c.name AS client_name, t.name AS technician_name, t.color AS technician_color
                            FROM service_orders o
                            JOIN clients c ON c.id = o.client_id
                            LEFT JOIN technicians t ON t.id = o.technician_id
                            WHERE date(COALESCE(o.scheduled_at, o.due_at, o.created_at)) BETWEEN ? AND ?
                            ORDER BY datetime(COALESCE(o.scheduled_at, o.due_at, o.created_at)) ASC""",
                         (month_start.isoformat(), month_end.isoformat()))
    orders_by_day = {}
    for o in month_orders:
        key = str(o["scheduled_at"] or o["due_at"] or o["created_at"])[:10]
        orders_by_day.setdefault(key, []).append(o)
    for item in days:
        if item:
            item["orders"] = orders_by_day.get(item["date"].isoformat(), [])

    day_orders = query("""SELECT o.*, c.name AS client_name, t.name AS technician_name, t.color AS technician_color, s.name AS service_name
                          FROM service_orders o
                          JOIN clients c ON c.id = o.client_id
                          LEFT JOIN technicians t ON t.id = o.technician_id
                          LEFT JOIN services s ON s.id = o.service_id
                          WHERE date(COALESCE(o.scheduled_at, o.due_at, o.created_at)) = ?
                          ORDER BY datetime(COALESCE(o.scheduled_at, o.due_at, o.created_at)) ASC""",
                       (selected_date.isoformat(),))
    list_orders = query("""SELECT o.*, c.name AS client_name, t.name AS technician_name, t.color AS technician_color, s.name AS service_name
                           FROM service_orders o
                           JOIN clients c ON c.id = o.client_id
                           LEFT JOIN technicians t ON t.id = o.technician_id
                           LEFT JOIN services s ON s.id = o.service_id
                           WHERE o.status NOT IN ('Finalizada','Cancelada')
                           ORDER BY datetime(COALESCE(o.scheduled_at, o.due_at, o.created_at)) ASC LIMIT 80""")
    technicians = query("SELECT * FROM technicians WHERE active = 1 ORDER BY name")
    return render_template(
        "agenda.html",
        view=view,
        selected_date=selected_date,
        month_start=month_start,
        prev_month=prev_month,
        next_month=next_month,
        days=days,
        day_orders=day_orders,
        list_orders=list_orders,
        technicians=technicians,
    )


@app.route("/reports")
@login_required
def reports():
    init_db()
    monthly = query(
        """SELECT strftime('%Y-%m', created_at) AS month, COUNT(*) AS total,
                  COALESCE(SUM(CASE WHEN final_price > 0 THEN final_price ELSE estimated_price END),0) AS revenue
           FROM service_orders
           GROUP BY strftime('%Y-%m', created_at)
           ORDER BY month DESC
           LIMIT 12"""
    )
    by_status = query("SELECT status, COUNT(*) AS total FROM service_orders GROUP BY status ORDER BY total DESC")
    by_technician = query(
        """SELECT COALESCE(t.name, 'Sem técnico') AS technician, COUNT(o.id) AS total,
                  SUM(CASE WHEN o.status = 'Finalizada' THEN 1 ELSE 0 END) AS done
           FROM service_orders o
           LEFT JOIN technicians t ON t.id = o.technician_id
           GROUP BY COALESCE(t.name, 'Sem técnico')
           ORDER BY total DESC"""
    )
    by_client = query(
        """SELECT c.name AS client, COUNT(o.id) AS total,
                  COALESCE(SUM(CASE WHEN o.final_price > 0 THEN o.final_price ELSE o.estimated_price END),0) AS revenue
           FROM service_orders o
           JOIN clients c ON c.id = o.client_id
           GROUP BY c.id
           ORDER BY revenue DESC
           LIMIT 10"""
    )
    return render_template("reports.html", monthly=monthly, by_status=by_status, by_technician=by_technician, by_client=by_client, stats=dashboard_stats())


@app.route("/reports/orders.csv")
@login_required
def export_orders_csv():
    init_db()
    rows = query(
        """SELECT o.order_number, o.title, o.status, o.priority, c.name AS client, t.name AS technician,
                  o.scheduled_at, o.due_at, o.estimated_price, o.final_price, o.created_at
           FROM service_orders o
           JOIN clients c ON c.id = o.client_id
           LEFT JOIN technicians t ON t.id = o.technician_id
           ORDER BY datetime(o.created_at) DESC"""
    )
    output = io.StringIO()
    writer = csv.writer(output, delimiter=";")
    writer.writerow(["OS", "Título", "Status", "Prioridade", "Cliente", "Técnico", "Agendamento", "Prazo", "Valor estimado", "Valor final", "Criada em"])
    for r in rows:
        writer.writerow([r["order_number"], r["title"], r["status"], r["priority"], r["client"], r["technician"] or "", r["scheduled_at"] or "", r["due_at"] or "", r["estimated_price"], r["final_price"], r["created_at"]])
    return Response(output.getvalue(), mimetype="text/csv; charset=utf-8", headers={"Content-Disposition": "attachment; filename=ordens_servico.csv"})


@app.route("/settings", methods=["GET", "POST"])
@login_required
def settings():
    init_db()
    if request.method == "POST":
        execute(
            """UPDATE company_settings SET name=?, document=?, email=?, phone=?, address=?, city=?, state=?, logo_url=? WHERE id = 1""",
            (request.form.get("name"), request.form.get("document"), request.form.get("email"), request.form.get("phone"), request.form.get("address"), request.form.get("city"), request.form.get("state"), request.form.get("logo_url")),
        )
        flash("Configurações salvas.", "success")
        return redirect(url_for("settings"))
    company = query("SELECT * FROM company_settings WHERE id = 1", one=True)
    return render_template("settings.html", company=company)


@app.cli.command("init-db")
def init_db_command():
    init_db()
    print(f"Banco inicializado em: {DB_PATH}")


if __name__ == "__main__":
    with app.app_context():
        init_db()

    host = os.environ.get("OS_APP_HOST", "127.0.0.1")
    port = int(os.environ.get("PORT") or os.environ.get("OS_APP_PORT", "5000"))
    debug = os.environ.get("OS_APP_DEBUG", "0") == "1"
    app.run(host=host, port=port, debug=debug)
