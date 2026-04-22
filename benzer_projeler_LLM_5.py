# main.py - Panelist Öneri Sistemi + GÖMÜLÜ Lisans Sistemi
import os
import sys
import uuid
import hashlib
import base64
import json
import platform
import tkinter as tk
from tkinter import ttk, messagebox
from pathlib import Path
from datetime import datetime
from typing import Optional
from cryptography.fernet import Fernet, InvalidToken
import pandas as pd
import warnings
import threading
import requests
import psutil

from tabulate import tabulate
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

warnings.filterwarnings("ignore")

# ============================================================================
# 🔐 LİSANS SİSTEMİ - GÖMÜLÜ MODÜLLER
# ============================================================================

# ⚠️ BU ANAHTARI license_gen.py İLE AYNI YAPIN VE ASLA PAYLAŞMAYIN!
# Yeni key üretmek için: print(Fernet.generate_key())
SECRET_KEY = b'DG16OOyWX_kM6a4kR73eqwEvJYBieZqDQ-05ZDmPx7A='

def get_machine_id():
    """Bilgisayarın benzersiz donanım kimliğini oluşturur (GÖMÜLÜ)."""
    identifiers = []
    
    # MAC Adresi
    for name, addrs in psutil.net_if_addrs().items():
        for addr in addrs:
            if addr.family == psutil.AF_LINK and addr.address != '00:00:00:00:00:00':
                identifiers.append(addr.address)
                break
    
    # CPU ID
    if platform.system() == "Windows":
        try:
            import wmi
            c = wmi.WMI()
            for processor in c.Win32_Processor():
                identifiers.append(processor.ProcessorId.strip())
                break
        except:
            identifiers.append(platform.processor())
    else:
        identifiers.append(platform.processor())
    
    # Disk Serial
    try:
        if platform.system() == "Windows":
            import wmi
            c = wmi.WMI()
            for disk in c.Win32_DiskDrive():
                identifiers.append(disk.SerialNumber.strip())
                break
        else:
            identifiers.append(str(uuid.getnode()))
    except:
        pass

    raw_id = "|".join(sorted(identifiers)).encode('utf-8')
    return hashlib.sha256(raw_id).hexdigest()

def get_license_path():
    """Lisans dosyası yolunu döner (Exe/Source uyumlu)."""
    if getattr(sys, 'frozen', False):
        return os.path.join(os.getenv('APPDATA') or str(Path.home()), "panelist.lic")
    else:
        return "panelist.lic"

def validate_license(license_key: str, machine_id: str) -> tuple:
    """Lisans anahtarını doğrular."""
    try:
        f = Fernet(SECRET_KEY)
        decoded = base64.urlsafe_b64decode(license_key.encode())
        decrypted = f.decrypt(decoded).decode()
        
        if "|" not in decrypted:
            return False, "Geçersiz lisans formatı."
        data_part, sig_part = decrypted.rsplit("|", 1)
        
        expected_sig = hashlib.sha256((data_part + SECRET_KEY.decode()).encode()).hexdigest()
        if expected_sig != sig_part:
            return False, "Lisans bütünlüğü bozuk."
        
        payload = json.loads(data_part)
        
        if payload.get("mid") != machine_id:
            return False, "Bu lisans başka bir bilgisayar için alınmış."
        
        if payload.get("exp"):
            if datetime.now().strftime("%Y-%m-%d") > payload["exp"]:
                return False, f"Lisans süresi dolmuş ({payload['exp']})."
                
        return True, f"Hoşgeldiniz, {payload.get('user')}"
        
    except InvalidToken:
        return False, "Lisans anahtarı geçersiz."
    except Exception as e:
        return False, f"Doğrulama hatası: {str(e)}"

def check_license_ui(machine_id: str) -> bool:
    """Lisans girişi için modal pencere açar."""
    root = tk.Tk()
    root.title("Lisans Doğrulama")
    root.geometry("480x320")
    root.resizable(False, False)
    root.attributes("-topmost", True)
    
    style = ttk.Style()
    style.theme_use('clam')
    style.configure('Primary.TButton', foreground='white', background='#4CAF50', 
                   font=('Segoe UI', 9, 'bold'), padding=8)
    
    main_frame = ttk.Frame(root, padding=20)
    main_frame.pack(fill=tk.BOTH, expand=True)
    
    ttk.Label(main_frame, text="Lisans Gerekiyor", font=("Segoe UI", 11, "bold")).pack(pady=(0, 10))
    ttk.Label(main_frame, text="Bu uygulama lisans anahtarı gerektirir.", font=("Segoe UI", 9)).pack(pady=(0, 15))
    
    ttk.Label(main_frame, text="Lisans anahtarı için:", font=("Segoe UI", 9, "bold"), 
             foreground="#1976D2").pack(pady=(5, 0))
    ttk.Label(main_frame, text="egemen.taskin@tubitak.gov.tr", font=("Consolas", 9), 
             foreground="#4CAF50").pack()

    
    # Makine ID Alanı
    id_frame = ttk.LabelFrame(main_frame, text="Makine Kimliğiniz", padding=5)

    # Makine ID
    id_frame = ttk.LabelFrame(main_frame, text="Makine Kimliğiniz", padding=5)
    id_frame.pack(fill=tk.X, pady=(0, 10))
    
    id_entry = ttk.Entry(id_frame, font=("Consolas", 9), state='readonly')
    id_entry.pack(fill=tk.X, padx=5, pady=5)
    id_entry.config(state=tk.NORMAL)
    id_entry.insert(0, machine_id)
    id_entry.config(state='readonly')
    id_entry.select_range(0, tk.END)  # Açılır açılmaz metin seçili gelsin
    id_entry.focus()                  # Klavye kısayolları aktif olsun
    
    # Lisans girişi
    ttk.Label(main_frame, text="Lisans Anahtarı:", font=("Segoe UI", 9, "bold")).pack(anchor='w')
    entry = ttk.Entry(main_frame, width=60)
    entry.pack(pady=(3, 10))
    
    lic_path = get_license_path()
    if os.path.exists(lic_path):
        with open(lic_path, "r", encoding="utf-8") as f:
            entry.insert(0, f.read().strip())
    
    msg_var = tk.StringVar()
    result = {"success": False}
    
    def on_submit():
        key = entry.get().strip()
        if not key:
            msg_var.set("Lütfen lisans anahtarı girin.")
            return
        is_valid, msg = validate_license(key, machine_id)
        if is_valid:
            os.makedirs(os.path.dirname(lic_path) if os.path.dirname(lic_path) else ".", exist_ok=True)
            with open(lic_path, "w", encoding="utf-8") as f:
                f.write(key)
            result["success"] = True
            root.destroy()
        else:
            msg_var.set(f"❌ {msg}")
            messagebox.showerror("Lisans Hatası", msg)
    
    def on_copy_id():
        root.clipboard_clear()
        root.clipboard_append(machine_id)
        root.update()
        msg_var.set("Makine ID panoya kopyalandı!")
        root.after(2000, lambda: msg_var.set(""))
    
    btn_frame = ttk.Frame(main_frame)
    btn_frame.pack(pady=5)
    ttk.Button(btn_frame, text="Giriş Yap", command=on_submit, style='Primary.TButton').pack(side=tk.LEFT, padx=5)
    ttk.Button(btn_frame, text="Çıkış", command=root.quit).pack(side=tk.LEFT, padx=5)
    
    ttk.Button(main_frame, text="Makine ID'mi Kopyala", command=on_copy_id).pack(pady=10)
    ttk.Label(main_frame, textvariable=msg_var, foreground="red", font=("Segoe UI", 8)).pack()
    
    root.protocol("WM_DELETE_WINDOW", root.quit)
    root.mainloop()
    return result["success"]

# ============================================================================
# 🌐 AYARLAR & GÜVENLİK
# ============================================================================
API_URL = "https://ai2-api.tubitak.gov.tr/vllm/gptoss-120b/v1/chat/completions"
API_KEY = os.environ.get("API_KEY", "deneme")

DEFAULT_PARAMS = {
    "model": "GPTOSS-120B",
    "temperature": 0.2,
    "max_tokens": 100000,
    "stream": False
}

# ============================================================================
# 🎨 GLOBAL STİL & FONT AYARLARI
# ============================================================================
FONT_DEFAULT = ('Segoe UI', 9)
FONT_MONO = ('Consolas', 9)
FONT_BOLD = ('Segoe UI', 9, 'bold')
FONT_TITLE = ('Segoe UI', 11, 'bold')

COLOR_PRIMARY = '#1976D2'
COLOR_SUCCESS = '#4CAF50'
COLOR_WARNING = '#FF9800'
COLOR_ERROR = '#F44336'
COLOR_BG_LIGHT = '#f5f5f5'

# ============================================================================
# 🤖 LLM API FONKSİYONU
# ============================================================================
def call_llm(prompt: str, api_key: Optional[str] = None):
    try:
        response = requests.post(
            API_URL,
            headers={
                "Authorization": f"Bearer {api_key or API_KEY}",
                "Content-Type": "application/json"
            },
            json={
                **DEFAULT_PARAMS,
                "messages": [{"role": "user", "content": prompt}]
            },
            timeout=120
        )
        response.raise_for_status()
        return response.json()["choices"][0]["message"]["content"]
    except requests.exceptions.Timeout:
        return "[ZAMAN AŞIMI] LLM yanıt vermedi."
    except requests.exceptions.ConnectionError:
        return "[BAĞLANTI HATASI] İnternet erişimini kontrol edin."
    except Exception as e:
        print(f"LLM hata: {e}")
        return f"[HATA] {str(e)}"

# ============================================================================
# 📊 VERİ YÜKLEME & HAZIRLIK
# ============================================================================
def load_data():
    try:
        df = pd.read_csv('./sentences_4.csv', sep=';')
        df_panelist = pd.read_csv('./panelist_list.csv', sep=';')
        return df, df_panelist
    except FileNotFoundError as e:
        messagebox.showerror("Dosya Hatası", f"Veri dosyası bulunamadı:\n{e}")
        return None, None
    except Exception as e:
        messagebox.showerror("Veri Hatası", f"Veriler yüklenirken hata:\n{e}")
        return None, None

df = None
df_panelist = None
vectorizer = None
tfidf_matrix = None
sentences_ozet = []
sentences = []
project_numbers = []
selected_columns = ['tckn', 'name', 'surname', 'university', 'ppf']

def initialize_data():
    global df, df_panelist, vectorizer, tfidf_matrix, sentences_ozet, sentences, project_numbers
    
    df, df_panelist = load_data()
    if df is None:
        return False
    
    df['sentence_ozet'] = df['sentence_ozet'].astype(str)
    sentences_ozet = df['sentence_ozet'].tolist()
    sentences = df['sentence'].astype(str).tolist()
    project_numbers = df['project_no'].tolist()
    
    if 'ppf' in df_panelist.columns:
        df_panelist['ppf'] = pd.to_numeric(df_panelist['ppf'], errors='coerce')
    
    vectorizer = TfidfVectorizer()
    tfidf_matrix = vectorizer.fit_transform(sentences_ozet)
    return True

# ============================================================================
# 🔍 BENZERLİK ANALİZİ
# ============================================================================
def find_similar_sentences(input_sentence, n=5):
    if vectorizer is None:
        return [], [], []
    
    input_vec = vectorizer.transform([input_sentence])
    scores = cosine_similarity(input_vec, tfidf_matrix)[0]
    idx = scores.argsort()[-n:][::-1]
    
    return (
        [sentences[i] for i in idx],
        [project_numbers[i] for i in idx],
        [scores[i] for i in idx]
    )

# ============================================================================
# 🛠️ YARDIMCI FONKSİYONLAR
# ============================================================================
def create_scrollable_text(parent, height=6, state=tk.NORMAL, font_family=FONT_MONO):
    container = ttk.Frame(parent)
    text = tk.Text(container, height=height, state=state, wrap=tk.WORD, 
                   font=font_family, spacing1=2, spacing3=2)
    scrollbar = ttk.Scrollbar(container, orient=tk.VERTICAL, command=text.yview)
    text.configure(yscrollcommand=scrollbar.set)
    text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
    scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
    return container, text

def create_tooltip(widget, text):
    tooltip_window = None
    def on_enter(event):
        nonlocal tooltip_window
        tooltip_window = tk.Toplevel(widget)
        tooltip_window.wm_overrideredirect(True)
        x = widget.winfo_rootx() + 10
        y = widget.winfo_rooty() + widget.winfo_height() + 5
        tooltip_window.geometry(f"+{x}+{y}")
        label = ttk.Label(tooltip_window, text=text, background='#ffffe0', 
                         relief='solid', borderwidth=1, padding=5, font=FONT_DEFAULT)
        label.pack()
    def on_leave(event):
        nonlocal tooltip_window
        if tooltip_window:
            tooltip_window.destroy()
            tooltip_window = None
    widget.bind('<Enter>', on_enter)
    widget.bind('<Leave>', on_leave)

# ============================================================================
# 🖥️ ANA UYGULAMA SINIFI
# ============================================================================
class PanelistApp:
    def __init__(self, root):
        self.root = root
        self.setup_window()
        self.setup_styles()
        self.setup_ui()
        self.setup_bindings()
        self.add_text_context_menus()
        
        if not initialize_data():
            self.status_var.set("[HATA] Veriler yüklenemedi")
        else:
            self.status_var.set(f"[HAZIR] {len(df)} proje, {len(df_panelist)} panelist yüklendi")
    
    def setup_window(self):
        self.root.title("Panelist Öneri Sistemi")
        self.root.geometry("1000x800")
        self.root.minsize(800, 600)
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        self.root.rowconfigure(1, weight=0)
        self.root.rowconfigure(2, weight=0)
        try:
            from ctypes import windll
            windll.shcore.SetProcessDpiAwareness(1)
        except:
            pass
    
    def setup_styles(self):
        style = ttk.Style()
        style.theme_use('clam')
        style.configure('Primary.TButton', foreground='white', background=COLOR_SUCCESS, 
                       font=('Segoe UI', 9, 'bold'), padding=8)
        style.map('Primary.TButton', background=[('active', '#45a049'), ('disabled', '#aaa')])
        style.configure('Header.TLabel', font=FONT_TITLE, foreground=COLOR_PRIMARY)
        style.configure('Status.TLabel', font=FONT_DEFAULT)
        style.configure('Success.TLabel', foreground=COLOR_SUCCESS)
        style.configure('Error.TLabel', foreground=COLOR_ERROR)
    
    def setup_ui(self):
        main_frame = ttk.Frame(self.root, padding=10)
        main_frame.grid(row=0, column=0, sticky='nsew')
        main_frame.columnconfigure(0, weight=1)
        
        input_frame = ttk.LabelFrame(main_frame, text="[PROJE METNİ]", padding=10)
        input_frame.pack(fill=tk.X, pady=(0, 10))
        ttk.Label(input_frame, text="Analiz edilecek proje açıklamasını giriniz:", font=FONT_BOLD).pack(anchor='w', pady=(0, 5))
        entry_container, self.entry = create_scrollable_text(input_frame, height=5)
        entry_container.pack(fill=tk.X)
        
        controls_frame = ttk.LabelFrame(main_frame, text="[PARAMETRELER]", padding=10)
        controls_frame.pack(fill=tk.X, pady=(0, 10))
        
        param_frame = ttk.Frame(controls_frame)
        param_frame.pack(side=tk.LEFT, fill=tk.X, expand=True)
        
        spin_specs = [
            ("Benzer proje sayısı", "spin_similar", 1, 20, 5, "Kaç benzer proje gösterilsin?"),
            ("Asil panelist sayısı", "spin_asil", 1, 10, 2, "LLM'nin seçeceği asil sayısı"),
            ("Yedek panelist sayısı", "spin_yedek", 1, 10, 2, "LLM'nin seçeceği yedek sayısı")
        ]
        self.spins = {}
        for i, (label, attr, from_, to, default, tooltip) in enumerate(spin_specs):
            f = ttk.Frame(param_frame)
            f.grid(row=0, column=i, padx=10, sticky='w')
            ttk.Label(f, text=label, font=FONT_DEFAULT).pack(anchor='w')
            spin = ttk.Spinbox(f, from_=from_, to=to, width=5, font=FONT_DEFAULT)
            spin.pack(pady=(3, 0))
            spin.delete(0, tk.END)
            spin.insert(0, str(default))
            self.spins[attr] = spin
            create_tooltip(spin, tooltip)
        
        f_ppf = ttk.Frame(param_frame)
        f_ppf.grid(row=0, column=3, padx=10, sticky='w')
        ttk.Label(f_ppf, text="Min. PPF Değeri", font=FONT_DEFAULT).pack(anchor='w')
        self.entry_ppf = ttk.Entry(f_ppf, width=6, font=FONT_DEFAULT)
        self.entry_ppf.pack(pady=(3, 0))
        self.entry_ppf.insert(0, "4.0")
        create_tooltip(self.entry_ppf, "Panelist seçimi için minimum PPF değeri")
        
        btn_frame = ttk.Frame(controls_frame)
        btn_frame.pack(side=tk.RIGHT)
        self.btn_search = ttk.Button(btn_frame, text="ARA", command=self.submit, style='Primary.TButton')
        self.btn_search.pack(side=tk.LEFT, padx=5)
        create_tooltip(self.btn_search, "Ctrl+Enter ile de çalıştırabilirsiniz")
        ttk.Button(btn_frame, text="TEMİZLE", command=self.clear_all).pack(side=tk.LEFT, padx=5)
        ttk.Button(btn_frame, text="TÜMÜNÜ KOPYALA", command=self.copy_results).pack(side=tk.LEFT, padx=5)
        
        output_frame = ttk.LabelFrame(main_frame, text="[SONUÇLAR]", padding=10)
        output_frame.pack(fill=tk.BOTH, expand=True)
        output_frame.columnconfigure(0, weight=1)
        output_frame.rowconfigure(1, weight=2)
        
        ttk.Label(output_frame, text=">> PANEL GURU'sunun Önerileri", style='Header.TLabel').pack(anchor='w', pady=(0, 5))
        llm_container, self.llm_text = create_scrollable_text(output_frame, height=8)
        llm_container.pack(fill=tk.X, pady=(0, 10))
        self.llm_text.configure(bg=COLOR_BG_LIGHT)
        
        ttk.Label(output_frame, text=">> Benzer Projeler & Panelistler", style='Header.TLabel').pack(anchor='w', pady=(0, 5))
        output_container, self.output_text = create_scrollable_text(output_frame, height=12)
        output_container.pack(fill=tk.BOTH, expand=True)
        
        self.status_var = tk.StringVar(value="[YÜKLENİYOR] Veriler hazırlanıyor...")
        self.status_bar = ttk.Label(self.root, textvariable=self.status_var, 
                                   style='Status.TLabel', relief=tk.SUNKEN, anchor=tk.W)
        self.status_bar.grid(row=1, column=0, sticky='ew')
        self.progress = ttk.Progressbar(self.root, mode='indeterminate')
        self.progress.grid(row=2, column=0, sticky='ew')
        self.progress.grid_remove()
    
    def add_text_context_menus(self):
        for txt in [self.entry, self.output_text, self.llm_text]:
            menu = tk.Menu(txt, tearoff=0)
            menu.add_command(label="Kopyala", command=lambda t=txt: t.event_generate('<<Copy>>'))
            menu.add_command(label="Yapıştır", command=lambda t=txt: t.event_generate('<<Paste>>'))
            menu.add_command(label="Kes", command=lambda t=txt: t.event_generate('<<Cut>>'))
            menu.add_separator()
            menu.add_command(label="Tümünü Seç", command=lambda t=txt: t.tag_add(tk.SEL, '1.0', tk.END))
            
            def show_menu(event, w=txt, m=menu):
                if str(w.cget('state')) == 'disabled':
                    for i in range(2, 4): menu.entryconfig(i, state='disabled')
                else:
                    for i in range(2, 4): menu.entryconfig(i, state='normal')
                m.tk_popup(event.x_root, event.y_root)
            txt.bind("<Button-3>", show_menu)
    
    def setup_bindings(self):
        self.entry.bind('<Control-Return>', lambda e: self.submit() or "break")
        self.entry.bind('<Control-KP_Enter>', lambda e: self.submit() or "break")
        self.root.bind('<Escape>', lambda e: self.clear_all() or "break")
        for widget in [self.entry, self.output_text, self.llm_text]:
            widget.bind('<Control-a>', lambda e: e.widget.tag_add(tk.SEL, '1.0', tk.END) or "break")
    
    def submit(self):
        text = self.entry.get("1.0", tk.END).strip()
        if not text:
            messagebox.showwarning("Uyarı", "Lütfen bir proje metni girin.")
            self.entry.focus()
            return
        if df is None:
            messagebox.showerror("Hata", "Veriler yüklenemedi. Uygulamayı yeniden başlatın.")
            return
        
        self.clear_outputs()
        self.status_var.set("[İŞLENİYOR] Benzer projeler taranıyor...")
        self.status_bar.configure(style='Status.TLabel')
        self.progress.grid(row=2, column=0, sticky='ew')
        self.progress.start(10)
        self.btn_search.configure(state='disabled')
        
        try:
            n = int(self.spins['spin_similar'].get())
            asil_n = int(self.spins['spin_asil'].get())
            yedek_n = int(self.spins['spin_yedek'].get())
            ppf_threshold = float(self.entry_ppf.get())
        except ValueError:
            self._on_complete(False, "[HATA] Parametreler geçerli sayı olmalı.")
            return
        
        sents, proj_nos, scores = find_similar_sentences(text, n)
        if not sents:
            self._on_complete(False, "[UYARI] Benzer proje bulunamadı.")
            return
        
        result, panelists = self._format_results(sents, proj_nos, scores, text, ppf_threshold)
        
        self.output_text.config(state=tk.NORMAL)
        self.output_text.insert(tk.END, result)
        self.output_text.config(state=tk.DISABLED)
        
        if not panelists:
            self._on_complete(True, "[HAZIR] Benzer projeler bulundu, ancak panelist yok.")
            return
        
        threading.Thread(target=self._llm_worker, args=(text, panelists, asil_n, yedek_n), daemon=True).start()
    
    def _format_results(self, sents, proj_nos, scores, original_text, ppf_threshold):
        result = ""
        panelists = []
        for i in range(len(sents)):
            head = f"\n{'='*60}\n[PROJE NO: {proj_nos[i]}] (Benzerlik: {scores[i]:.3f})\n{'='*60}\n{sents[i]}\n"
            result += head
            
            df_temp = df_panelist[
                (df_panelist["project_no"] == proj_nos[i]) & 
                (df_panelist["ppf"] >= ppf_threshold)
            ]
            
            if not df_temp.empty:
                table = tabulate(df_temp[selected_columns], headers='keys', tablefmt='fancy_grid', showindex=False)
                result += f"\n[Uygun Panelistler - PPF >= {ppf_threshold}]:\n{table}\n"
                for _, row in df_temp.iterrows():
                    panelists.append(f"{row['name']} {row['surname']} - {row['university']} - PPF:{row['ppf']}")
            else:
                result += f"[UYARI] Bu proje için PPF >= {ppf_threshold} koşulunu sağlayan panelist bulunamadı.\n"
        return result, panelists
    
    def _llm_worker(self, text, panelists, asil_n, yedek_n):
        ppf_val = self.entry_ppf.get()
        prompt = f"""
KULLANICININ PROJE METNİ:
{text}

Aşağıda, benzer projelerde görev almış VE PPF >= {ppf_val} koşulunu sağlayan panelistler bulunmaktadır.

Bu panelistler arasından, yukarıdaki proje metnine EN UYGUN olacak şekilde 
{asil_n} ASIL ve {yedek_n} YEDEK panelist seç.

Seçim Kriterleri:
- Proje konusu ile panelistin uzmanlık alanı uyumu
- Seçilenlerin, proje metnindeki tüm ana alanları kapsaması
- Aynı kişiyi tekrar seçmeme
- Dengeli ve mantıklı dağılım
- PPF değeri en az {ppf_val} olanlar zaten filtrelendi

Panelist Listesi:
{chr(10).join(panelists)}

CEVAP FORMATI (kesinlikle bu formatta):
ASIL PANELİSTLER:
1. Ad Soyad - Üniversite/Fakülte/Bölüm - PPF:XX
2. ...

YEDEK PANELİSTLER:
1. Ad Soyad - Üniversite/Fakülte/Bölüm - PPF:XX
2. ...
"""
        try:
            Path("logs").mkdir(exist_ok=True)
            with open(f"logs/prompt_{pd.Timestamp.now().strftime('%Y%m%d_%H%M%S')}.txt", "w", encoding="utf-8") as f:
                f.write(prompt)
        except:
            pass
        
        resp = call_llm(prompt)
        self.root.after(0, lambda: self._update_llm_output(resp))
    
    def _update_llm_output(self, resp):
        self.llm_text.config(state=tk.NORMAL)
        self.llm_text.delete(1.0, tk.END)
        if resp and "hata" not in resp.lower() and "error" not in resp.lower():
            self.llm_text.insert(tk.END, resp)
            self._on_complete(True, "[HAZIR] LLM önerileri hazır!")
            self.status_bar.configure(style='Success.TLabel')
        else:
            self.llm_text.insert(tk.END, f"[UYARI] LLM Yanıtı:\n{resp or 'Boş yanıt'}")
            self._on_complete(False, "[UYARI] LLM yanıtında sorun oluştu")
            self.status_bar.configure(style='Error.TLabel')
        self.llm_text.config(state=tk.DISABLED)
        self.llm_text.see(tk.END)
    
    def _on_complete(self, success, message):
        self.progress.stop()
        self.progress.grid_remove()
        self.btn_search.configure(state='normal')
        self.status_var.set(message)
    
    def clear_all(self):
        self.entry.delete(1.0, tk.END)
        self.clear_outputs()
        self.status_var.set("[HAZIR] Temizlendi")
        self.entry.focus()
    
    def clear_outputs(self):
        for txt in [self.output_text, self.llm_text]:
            txt.config(state=tk.NORMAL)
            txt.delete(1.0, tk.END)
            txt.config(state=tk.DISABLED)
    
    def copy_results(self):
        output = self.output_text.get("1.0", tk.END).strip()
        llm = self.llm_text.get("1.0", tk.END).strip()
        if not output and not llm:
            messagebox.showinfo("Bilgi", "Kopyalanacak içerik yok.")
            return
        combined = f"[BENZER PROJELER]:\n{output}\n\n[LLM ÖNERİLERİ]:\n{llm}"
        self.root.clipboard_clear()
        self.root.clipboard_append(combined)
        self.root.update()
        self.status_var.set("[KOPYALANDI] Sonuçlar panoya kopyalandı!")
        self.root.after(2500, lambda: self.status_var.set("[HAZIR]"))

# ============================================================================
# 🚀 ANA ÇALIŞTIRICI
# ============================================================================
def main():
    # =========== LİSANS KONTROLÜ (GÖMÜLÜ) ===========
    current_hw_id = get_machine_id()
    lic_path = get_license_path()
    
    if not os.path.exists(lic_path):
        if not check_license_ui(current_hw_id):
            sys.exit(0)
    else:
        try:
            with open(lic_path, "r", encoding="utf-8") as f:
                stored_key = f.read().strip()
            is_valid, msg = validate_license(stored_key, current_hw_id)
            if not is_valid:
                if not check_license_ui(current_hw_id):
                    sys.exit(0)
        except:
            if not check_license_ui(current_hw_id):
                sys.exit(0)
    # =========== LİSANS KONTROLÜ BİTTİ ===========
    
    root = tk.Tk()
    app = PanelistApp(root)
    root.mainloop()

if __name__ == "__main__":
    main()