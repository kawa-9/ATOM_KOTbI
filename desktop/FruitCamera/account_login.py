import json
import ssl
from pathlib import Path
import re
import tkinter as tk
from tkinter import ttk
from urllib.request import HTTPSHandler, Request, build_opener, ProxyHandler, HTTPRedirectHandler
from urllib.error import HTTPError

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None

def sign_in(root):
    result = []
    root.title("FruitCamera · Вход")
    panel = ttk.Frame(root, padding=28)
    panel.pack()
    ttk.Label(panel, text="Аккаунт FruitCamera", font=("Segoe UI", 17)).pack(pady=10)
    ttk.Label(panel, text="Логин · латинские буквы, цифры и _").pack(anchor="w")
    login = ttk.Entry(panel, width=38)
    login.pack(fill="x", pady=6)
    ttk.Label(panel, text="Пароль · от 8 символов").pack(anchor="w")
    password = ttk.Entry(panel, show="*", width=38)
    password.pack(fill="x", pady=6)
    status = ttk.Label(panel, text="", wraplength=315)
    status.pack(pady=8)

    def submit(route):
        name = login.get().strip()
        secret = password.get()
        if not re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_]{2,31}",name):
            status.config(text="Логин от 3 до 32 символов, первая буква латинская.")
            return
        if not 8 <= len(secret) <= 128:
            status.config(text="Пароль от 8 до 128 символов.")
            return
        request = Request("https://192.168.31.121:8788/auth/"+route,
            data=json.dumps(dict(login=name,password=secret)).encode(),
            headers={"Content-Type":"application/json"})
        try:
            context = ssl.create_default_context(cafile=str(Path(__file__).with_name("mac.pem")))
            with build_opener(ProxyHandler({}),NoRedirect(),HTTPSHandler(context=context)).open(request,timeout=6) as response:
                user = json.load(response)
            result.append(user["login"])
            root.quit()
        except HTTPError as exc:
            status.config(text={401:"Неверный логин или пароль.",409:"Логин уже занят."}.get(exc.code,"Проверьте версию сервера."))
        except (OSError,ValueError,KeyError):
            status.config(text="Проверьте Wi-Fi и запуск WiFi.command на Mac.")

    ttk.Button(panel,text="Войти",command=lambda: submit("login")).pack(fill="x",pady=4)
    ttk.Button(panel,text="Зарегистрироваться",command=lambda: submit("register")).pack(fill="x")
    password.bind("<Return>",lambda event: submit("login"))
    login.focus_set()
    root.protocol("WM_DELETE_WINDOW",root.quit)
    root.mainloop()
    panel.destroy()
    return result[0] if result else None
