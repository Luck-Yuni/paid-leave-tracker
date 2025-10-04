from flask import Flask, render_template, request, redirect, url_for, session, flash, send_from_directory
import os
import csv
import pandas as pd
import smtplib
from email.mime.text import MIMEText
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.secret_key = "my_secret_key"

UPLOAD_FOLDER = "uploads"
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

COMMENTS_FILE = os.path.join(UPLOAD_FOLDER, "comments.csv")
ALLOWED_EXTENSIONS = {"csv", "xls", "xlsx"}

# 固定登录账号
users = {
    "alice": {"password": "alice123", "role": "employee", "department": "Engineering"},
    "bob": {"password": "bob123", "role": "manager", "department": "Sales"},
    "eve": {"password": "eve123", "role": "hr", "department": "HR"},
    "head": {"password": "head123", "role": "head", "department": "Executive"}
}

def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS

def load_comments():
    comments = []
    if os.path.exists(COMMENTS_FILE):
        with open(COMMENTS_FILE, newline="", encoding="utf-8") as f:
            reader = csv.reader(f)
            for row in reader:
                comments.append(row)
    return comments

def load_leave_data():
    """读取上传的 CSV 或 Excel 文件，多 sheet 支持"""
    file_path = os.path.join(UPLOAD_FOLDER, "leave_data.xlsx")
    data = {}
    if os.path.exists(file_path):
        ext = file_path.rsplit(".",1)[1].lower()
        try:
            if ext == "csv":
                df = pd.read_csv(file_path)
                data["Paid Leave"] = df.values.tolist()
            else:
                xls = pd.ExcelFile(file_path)
                for sheet in xls.sheet_names:
                    df = pd.read_excel(xls, sheet_name=sheet)
                    data[sheet] = df.values.tolist()
        except Exception as e:
            flash(f"解析文件失败: {e}")
    return data

@app.route("/", methods=["GET"])
def index():
    if "username" not in session:
        return redirect(url_for("login"))
    username = session["username"]
    role = users[username]["role"]
    department = users[username]["department"]

    leave_data = load_leave_data()
    comments = load_comments()

    # 权限控制
    if role in ["hr", "head"]:
        filtered_leave_data = leave_data
    elif role == "manager":
        # manager 只看自己部门的员工
        filtered_leave_data = {}
        for sheet, rows in leave_data.items():
            filtered_rows = [row for row in rows if len(row)>2 and row[2]==department]
            filtered_leave_data[sheet] = filtered_rows
    else:
        # employee 只看自己
        filtered_leave_data = {}
        for sheet, rows in leave_data.items():
            filtered_rows = [row for row in rows if len(row)>0 and str(row[0]).lower()==username.lower()]
            filtered_leave_data[sheet] = filtered_rows

    return render_template("index.html", username=username, role=role, leave_data=filtered_leave_data, comments=comments)

@app.route("/login", methods=["GET", "POST"])
def login():
    error = None
    if request.method == "POST":
        username = request.form["username"].lower()
        password = request.form["password"]
        if username in users and users[username]["password"] == password:
            session["username"] = username
            return redirect(url_for("index"))
        else:
            error = "Invalid username or password"
    return render_template("login.html", error=error)

@app.route("/logout")
def logout():
    session.pop("username", None)
    return redirect(url_for("login"))

@app.route("/upload", methods=["POST"])
def upload():
    if "username" not in session:
        return redirect(url_for("login"))
    username = session["username"]
    role = users[username]["role"]
    if role not in ["hr", "head", "manager"]:
        flash("You do not have permission to upload.")
        return redirect(url_for("index"))

    file = request.files.get("file")
    if file and allowed_file(file.filename):
        filename = secure_filename("leave_data.xlsx" if file.filename.rsplit(".",1)[1].lower()!="csv" else "leave_data.csv")
        file_path = os.path.join(UPLOAD_FOLDER, filename)
        file.save(file_path)
        flash("文件上传成功！")
    else:
        flash("文件类型不允许")
    return redirect(url_for("index"))

@app.route("/download")
def download():
    if os.path.exists(os.path.join(UPLOAD_FOLDER,"leave_data.xlsx")):
        return send_from_directory(UPLOAD_FOLDER,"leave_data.xlsx",as_attachment=True)
    elif os.path.exists(os.path.join(UPLOAD_FOLDER,"leave_data.csv")):
        return send_from_directory(UPLOAD_FOLDER,"leave_data.csv",as_attachment=True)
    else:
        flash("没有文件可下载")
        return redirect(url_for("index"))

@app.route("/comment", methods=["POST"])
def comment():
    if "username" not in session:
        return redirect(url_for("login"))
    username = session["username"]
    target_email = request.form.get("target_email")
    cell_value = request.form.get("cell_value")
    comment_text = request.form.get("comment")

    # 保存评论
    with open(COMMENTS_FILE,"a",newline="",encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow([username, target_email, cell_value, comment_text])

    # 邮件通知
    try:
        msg = MIMEText(f"You got a comment from {username}:\n\n{comment_text}\n\n(cell: {cell_value})")
        msg["Subject"] = "New Comment Notification"
        msg["From"] = "system@example.com"
        msg["To"] = target_email
        with smtplib.SMTP("localhost") as server:
            server.send_message(msg)
    except Exception as e:
        print("邮件发送失败:", e)

    flash("评论已添加并通知对方！")
    return redirect(url_for("index"))

if __name__ == "__main__":
    app.run(debug=True)
