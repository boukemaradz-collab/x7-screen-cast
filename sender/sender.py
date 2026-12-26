import socket, struct, io, threading, time, tkinter as tk
from tkinter import messagebox
import mss
from PIL import Image

PORT = 5000
running = False

def stream(ip, fps, quality, scale, status):
    global running
    try:
        s = socket.create_connection((ip, PORT), timeout=5)
        s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        s.settimeout(None)
        status.set("متصل - جاري البث")
        with mss.mss() as sct:
            mon = sct.monitors[1]
            while running:
                t = time.time()
                shot = sct.grab(mon)
                img = Image.frombytes("RGB", shot.size, shot.bgra, "raw", "BGRX")
                if scale != 1:
                    img = img.resize((int(img.width*scale), int(img.height*scale)), Image.BILINEAR)
                buf = io.BytesIO()
                img.save(buf, "JPEG", quality=quality)
                data = buf.getvalue()
                s.sendall(struct.pack(">I", len(data)) + data)
                time.sleep(max(0, 1.0/fps - (time.time()-t)))
        s.close()
    except Exception as e:
        status.set("خطأ: %s" % e)
    running = False
    if not status.get().startswith("خطأ"):
        status.set("متوقف")

def discover():
    found = []
    u = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    u.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
    u.settimeout(0.5)
    end = time.time() + 3
    while time.time() < end:
        try: u.sendto(b"X7DISCOVER", ("255.255.255.255", 5001))
        except Exception: pass
        try:
            while True:
                d, a = u.recvfrom(128)
                if d.startswith(b"X7RECEIVER") and a[0] not in found: found.append(a[0])
        except socket.timeout: pass
    u.close()
    return found

def main():
    global running
    r = tk.Tk(); r.title("X7 Screen Sender"); r.geometry("340x300")
    ip = tk.StringVar(); status = tk.StringVar(value="جاهز")
    tk.Label(r, text="IP البروجكتور (يظهر على شاشته):").pack(pady=6)
    tk.Entry(r, textvariable=ip, justify="center", font=("Arial", 16)).pack()
    def search():
        status.set("جاري البحث...")
        def work():
            f = discover()
            if f: ip.set(f[0]); status.set("تم العثور على: " + ", ".join(f))
            else: status.set("لم يُعثر على جهاز، أدخل IP يدويًا")
        threading.Thread(target=work, daemon=True).start()
    tk.Button(r, text="بحث تلقائي", command=search).pack(pady=3)
    search()
    q = tk.Scale(r, from_=30, to=95, orient="horizontal", label="الجودة"); q.set(60); q.pack(fill="x", padx=20)
    sc = tk.Scale(r, from_=30, to=100, orient="horizontal", label="الدقة %"); sc.set(70); sc.pack(fill="x", padx=20)
    def toggle():
        global running
        if running: running = False; return
        if not ip.get().strip(): messagebox.showwarning("", "أدخل IP"); return
        running = True; status.set("جاري الاتصال...")
        threading.Thread(target=stream, args=(ip.get().strip(), 15, q.get(), sc.get()/100, status), daemon=True).start()
    b = tk.Button(r, text="ابدأ / أوقف", command=toggle, font=("Arial", 14)); b.pack(pady=6)
    tk.Label(r, textvariable=status).pack()
    r.mainloop(); running = False

main()
