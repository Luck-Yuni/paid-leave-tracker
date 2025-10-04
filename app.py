from flask import Flask, render_template, request, redirect, url_for, session, flash, send_from_directory, jsonify
import os
import pandas as pd
import csv
import smtplib
from email.mime.text import MIMEText

app = Flask(__name__)
app.secret_key = "my_secret_key"

UPLOAD_FOLDER = "uploads"
if not os.path.exists(UPLOAD_FOLDER):
    os.makedirs(UPLOAD_FOLDER)

COMMENTS_FILE = os.path.join(UPLOAD_FOLDER, "comments.csv")
EXCEL_FILE = os.path.join(UPLOAD_FOLDER, "leave_data.xlsx")

# 固定登录账号
users = {
    "alice": {"password": "alice123", "role": "employee", "department": "Engineering"},
    "bob": {"password": "bob123", "role": "manager", "department": "Sales"},
    "eve": {"password": "eve123", "role": "hr", "department": "HR"},
    "head": {"password": "head123", "role": "head", "department": "Executive"}
}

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

    # 读取 Excel 三个 tab
    try:
        annual_data = pd.read_excel(EXCEL_FILE, sheet_name="annual").to_dict(orient="records")
        ref_data = pd.read_excel(EXCEL_FILE, sheet_name="ref").to_dict(orient="records")
        sick_data = pd.read_excel(EXCEL_FILE, sheet_name="sick").to_dict(orient="records")
    except:
        annual_data, ref_data, sick_data = [], [], []

    comments = load_comments()

    return render_template(
        "index.html",
        username=username,
        role=role,
        annual_data=annual_data,
        ref_data=ref_data,
        sick_data=sick_data,
        comments=comments
    )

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
        file.save(EXCEL_FILE)
        flash("Excel uploaded successfully!")
    return redirect(url_for("index"))

@app.route("/download")
def download():
    if os.path.exists(EXCEL_FILE):
        return send_from_directory(UPLOAD_FOLDER, "leave_data.xlsx", as_attachment=True)
    else:
        flash("Excel file not found!")
        return redirect(url_for("index"))

@app.route("/comment", methods=["POST"])
def comment():
    if "username" not in session:
        return jsonify({"status": "fail"})
    username = session["username"]
    target_email = request.form.get("target_email")
    comment_text = request.form.get("comment")
    cell_value = request.form.get("cell_value")

    # 保存到 comments.csv
    with open(COMMENTS_FILE, "a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow([username, target_email, cell_value, comment_text])

    # 邮件通知 (可选，若没有本地 SMTP 服务器，可注释)
    try:
        msg = MIMEText(f"Hi, you got a comment from {username}:\n\n{comment_text}\n\n(related to value: {cell_value})")
        msg["Subject"] = "New Comment Notification"
        msg["From"] = "system@example.com"
        msg["To"] = target_email

        with smtplib.SMTP("localhost") as server:
            server.send_message(msg)
    except Exception as e:
        print("Mail sending failed:", e)

    return jsonify({"status": "success"})

if __name__ == "__main__":
    app.run(debug=True)

