from flask import Flask, render_template, request, redirect, url_for, session, flash, send_from_directory
import csv
import os
import smtplib
from email.mime.text import MIMEText

app = Flask(__name__)
app.secret_key = "my_secret_key"

# 文件存储目录
UPLOAD_FOLDER = "uploads"
if not os.path.exists(UPLOAD_FOLDER):
    os.makedirs(UPLOAD_FOLDER)

COMMENTS_FILE = os.path.join(UPLOAD_FOLDER, "comments.csv")

# 固定登录账号
users = {
    "alice": {"password": "alice123", "role": "employee", "department": "Engineering"},
    "bob": {"password": "bob123", "role": "manager", "department": "Sales"},
    "eve": {"password": "eve123", "role": "hr", "department": "HR"},
    "head": {"password": "head123", "role": "head", "department": "Executive"}
}

# 加载休假数据
def load_leave_data():
    filepath = os.path.join(UPLOAD_FOLDER, "paid_leave_data.csv")
    leave_data = []
    if os.path.exists(filepath):
        with open(filepath, newline="", encoding="utf-8") as csvfile:
            reader = csv.DictReader(csvfile)
            for row in reader:
                leave_data.append(row)
    return leave_data

# 加载评论
def load_comments():
    comments = []
    if os.path.exists(COMMENTS_FILE):
        with open(COMMENTS_FILE, newline="", encoding="utf-8") as csvfile:
            reader = csv.reader(csvfile)
            for row in reader:
                comments.append(row)
    return comments

@app.route("/", methods=["GET"])
def index():
    if "username" not in session:
        return redirect(url_for("login"))
    username = session["username"]
    role = users[username]["role"]
    department = users[username]["department"]

    all_leave_data = load_leave_data()

    # 权限控制
    if role in ["hr", "head"]:
        leave_data = all_leave_data
    elif role == "manager":
        leave_data = [emp for emp in all_leave_data if emp.get("Department") == department]
    else:
        leave_data = [emp for emp in all_leave_data if emp["username"].lower() == username.lower()]

    comments = load_comments()

    return render_template("index.html",
                           username=username,
                           role=role,
                           leave_data=leave_data,
                           comments=comments)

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

    file = request.files["file"]
    if file:
        filename = "paid_leave_data.csv"
        filepath = os.path.join(UPLOAD_FOLDER, filename)
        file.save(filepath)
        flash("CSV uploaded successfully!")
    return redirect(url_for("index"))

@app.route("/download")
def download():
    return send_from_directory(UPLOAD_FOLDER, "paid_leave_data.csv", as_attachment=True)

@app.route("/comment", methods=["POST"])
def comment():
    if "username" not in session:
        return redirect(url_for("login"))
    username = session["username"]
    target_email = request.form.get("target_email")
    comment_text = request.form.get("comment")
    cell_value = request.form.get("cell_value")

    # 保存到 comments.csv
    with open(COMMENTS_FILE, "a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow([username, target_email, cell_value, comment_text])

    # 发邮件通知
    try:
        msg = MIMEText(f"Hi, you got a comment from {username}:\n\n{comment_text}\n\n(related to value: {cell_value})")
        msg["Subject"] = "New Comment Notification"
        msg["From"] = "system@example.com"
        msg["To"] = target_email

        with smtplib.SMTP("localhost") as server:  # 如果没有本地SMTP，可以改成真实邮箱服务器
            server.send_message(msg)
    except Exception as e:
        print("Mail sending failed:", e)

    flash("Comment added and notification sent!")
    return redirect(url_for("index"))

if __name__ == "__main__":
    app.run(debug=True)
