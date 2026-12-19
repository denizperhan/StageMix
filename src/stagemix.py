from __future__ import annotations

import re
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

APP_VERSION = "0.3.1"


class SceneDocument:
    """Lossless line-oriented X32 scene reader; unknown commands stay untouched."""

    def __init__(self, data: bytes, path: str = ""):
        self.data = data
        self.path = path
        try:
            self.text = data.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise ValueError("SCN dosyası UTF-8 olarak okunamadı.") from exc
        self.lines = self.text.splitlines(keepends=True)
        self.header = self.lines[0].rstrip("\r\n") if self.lines else ""
        if not self.header.startswith("#"):
            raise ValueError("X32 Scene başlığı bulunamadı.")
        self._rebuild_index()

    def _rebuild_index(self):
        self._index = {}
        for index, line in enumerate(self.lines):
            stripped = line.lstrip()
            if not stripped or stripped.startswith("#"):
                continue
            address = stripped.split(None, 1)[0]
            self._index.setdefault(address, []).append(index)

    def raw(self, address: str):
        indexes = self._index.get(address, [])
        return self.lines[indexes[0]].rstrip("\r\n") if indexes else None

    @staticmethod
    def tokens(line: str):
        return re.findall(r'"(?:\\.|[^"\\])*"|[^\s]+', line)

    @staticmethod
    def unquote(token: str):
        return token[1:-1] if len(token) >= 2 and token[0] == token[-1] == '"' else token

    def channel(self, number: int):
        if not 1 <= number <= 32:
            raise ValueError("Kanal numarası 1–32 arasında olmalı.")
        prefix = f"/ch/{number:02d}"
        config = self.raw(prefix + "/config")
        if not config:
            return None
        tokens = self.tokens(config)
        name = self.unquote(tokens[1]) if len(tokens) > 1 else ""
        return {
            "number": number,
            "name": name,
            "config": config,
            "preamp": self.raw(prefix + "/preamp"),
            "gate": self.raw(prefix + "/gate"),
            "dyn": self.raw(prefix + "/dyn"),
            "eq": self.raw(prefix + "/eq"),
            "eq_bands": [
                self.raw(prefix + f"/eq/{band}")
                for band in range(1, 7)
                if self.raw(prefix + f"/eq/{band}")
            ],
            "mix": self.raw(prefix + "/mix"),
            "sends": [
                self.raw(prefix + f"/mix/{bus:02d}")
                for bus in range(1, 17)
                if self.raw(prefix + f"/mix/{bus:02d}")
            ],
        }

    def channels(self):
        return [channel for number in range(1, 33)
                if (channel := self.channel(number)) is not None]

    def rename(self, number: int, name: str):
        if any(character in name for character in '\r\n"'):
            raise ValueError('Kanal adı tırnak veya satır sonu içeremez.')
        address = f"/ch/{number:02d}/config"
        indexes = self._index.get(address, [])
        if not indexes:
            raise ValueError(f"{address} bulunamadı.")
        index = indexes[0]
        line = self.lines[index]
        match = re.match(
            r'^(\s*' + re.escape(address) + r'\s+)"(?:\\.|[^"\\])*"',
            line
        )
        if not match:
            raise ValueError("Kanal config satırı beklenen biçimde değil; değiştirilmedi.")
        self.lines[index] = (
            match.group(1) + '"' + name + '"' + line[match.end():]
        )
        self.text = "".join(self.lines)
        self.data = self.text.encode("utf-8")
        self._rebuild_index()

    def validate(self):
        issues = []
        if not self.text.endswith("\n"):
            issues.append("Dosya satır sonu LF ile bitmiyor.")
        if "\r" in self.text:
            issues.append("Dosyada CR satır sonu karakterleri bulundu.")
        duplicates = [address for address, indexes in self._index.items()
                      if len(indexes) > 1]
        if duplicates:
            issues.append("Tekrarlanan adresler: " + ", ".join(duplicates[:8]))
        channel_count = len(self.channels())
        if channel_count != 32:
            issues.append(f"32 kanal yerine {channel_count} kanal adresi bulundu.")
        return issues

    def save_verified(self, path: str):
        payload = self.data
        target = Path(path)
        target.write_bytes(payload)
        reread = target.read_bytes()
        if reread != payload:
            raise IOError("Kaydedilen dosya yeniden okunduğunda byte düzeyinde eşleşmedi.")
        SceneDocument(reread, str(target))
        return len(reread)


class StageMixApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(f"StageMix Offline Editor {APP_VERSION}")
        self.geometry("1180x760")
        self.minsize(900, 600)
        self.configure(bg="#171b21")
        self.doc = None
        self.selected = 1
        self.dirty = False
        self._style()
        self._build()
        self._set_status(
            "Çevrimdışı hazır · Bir X32 .scn dosyası açın. "
            "Gerçek mikserde doğrulanmamıştır."
        )

    def _style(self):
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure(
            ".", background="#20262e", foreground="#e8edf2",
            fieldbackground="#11161c", bordercolor="#3b4652"
        )
        style.configure("TFrame", background="#171b21")
        style.configure("Panel.TFrame", background="#20262e")
        style.configure(
            "TLabel", background="#171b21", foreground="#e8edf2",
            font=("Segoe UI", 10)
        )
        style.configure("Muted.TLabel", foreground="#9eabb8")
        style.configure(
            "Title.TLabel", font=("Segoe UI Semibold", 17),
            foreground="#ffffff"
        )
        style.configure(
            "TButton", padding=(10, 6), background="#344252",
            foreground="white"
        )
        style.map("TButton", background=[("active", "#47617b")])
        style.configure(
            "Treeview", background="#20262e", fieldbackground="#20262e",
            foreground="#e8edf2", rowheight=28
        )
        style.map("Treeview", background=[("selected", "#276b70")])
        style.configure(
            "Treeview.Heading", background="#303b47", foreground="white"
        )

    def _build(self):
        top = ttk.Frame(self, padding=(14, 10))
        top.pack(fill="x")
        ttk.Label(top, text="StageMix", style="Title.TLabel").pack(side="left")
        ttk.Label(
            top, text="  X32 OFFLINE SCENE EDITOR  ·  LOCAL FILES ONLY",
            style="Muted.TLabel"
        ).pack(side="left", pady=(5, 0))
        for label, command in [
            ("SCN Aç", self.open_file),
            ("Farklı Kaydet", self.save_as),
            ("USB Klasörüne Aktar", self.export_usb),
        ]:
            ttk.Button(top, text=label, command=command).pack(
                side="right", padx=4
            )

        self.status = ttk.Label(
            self, text="", padding=(14, 8),
            background="#26333d", foreground="#c8e7e8"
        )
        self.status.pack(fill="x")

        body = ttk.Panedwindow(self, orient="horizontal")
        body.pack(fill="both", expand=True, padx=12, pady=12)
        left = ttk.Frame(body, style="Panel.TFrame", padding=10)
        right = ttk.Frame(body, style="Panel.TFrame", padding=14)
        body.add(left, weight=1)
        body.add(right, weight=3)

        ttk.Label(
            left, text="KANALLAR  ·  1–32",
            font=("Segoe UI Semibold", 11), background="#20262e"
        ).pack(anchor="w", pady=(0, 8))

        columns = ("name", "eq", "bus")
        self.tree = ttk.Treeview(
            left, columns=columns, show="headings", selectmode="browse"
        )
        self.tree.heading("name", text="Kanal")
        self.tree.heading("eq", text="EQ")
        self.tree.heading("bus", text="Bus")
        self.tree.column("name", width=145)
        self.tree.column("eq", width=48, anchor="center")
        self.tree.column("bus", width=48, anchor="center")
        self.tree.pack(fill="both", expand=True)
        self.tree.bind("<<TreeviewSelect>>", self._on_select)
        self.detail = right
        self._show_empty()

    def _set_status(self, message):
        self.status.configure(text=message)

    def _show_empty(self):
        for widget in self.detail.winfo_children():
            widget.destroy()
        ttk.Label(
            self.detail, text="Offline show hazırlığı",
            style="Title.TLabel", background="#20262e"
        ).pack(anchor="w", pady=(8, 10))
        ttk.Label(
            self.detail,
            text=("Bir X32 Scene (.scn) dosyası açın. Program, kanal adı "
                  "dışındaki satırları değiştirmeden korur."),
            wraplength=650, background="#20262e"
        ).pack(anchor="w")

    def open_file(self):
        path = filedialog.askopenfilename(
            title="X32 Scene aç",
            filetypes=[("X32 Scene", "*.scn"), ("Tüm dosyalar", "*.*")]
        )
        if not path:
            return
        try:
            document = SceneDocument(Path(path).read_bytes(), path)
            channels = document.channels()
            if not channels:
                raise ValueError("Dosyada X32 kanal adresleri bulunamadı.")
            self.doc = document
            self.selected = 1
            self.dirty = False
            self.tree.delete(*self.tree.get_children())
            for channel in channels:
                self.tree.insert(
                    "", "end", iid=str(channel["number"]),
                    values=(
                        f"CH {channel['number']:02d}  "
                        f"{channel['name'] or '(İsimsiz)'}",
                        len(channel["eq_bands"]),
                        len(channel["sends"]),
                    )
                )
            first = str(channels[0]["number"])
            self.tree.selection_set(first)
            self._render_channel(int(first))
            issues = document.validate()
            message = (
                f"{Path(path).name} · {len(channels)} kanal · "
                f"{len(document.lines)} satır"
            )
            message += f" · Uyarı: {issues[0]}" if issues else " · Yapısal kontrol OK"
            self._set_status(message + " · Mikser uyumluluğu doğrulanmadı")
        except Exception as error:
            messagebox.showerror("Dosya açılamadı", str(error))

    def _on_select(self, _event=None):
        selection = self.tree.selection()
        if selection:
            self.selected = int(selection[0])
            self._render_channel(self.selected)

    def _render_channel(self, number):
        channel = self.doc.channel(number)
        for widget in self.detail.winfo_children():
            widget.destroy()

        header = ttk.Frame(self.detail, style="Panel.TFrame")
        header.pack(fill="x")
        ttk.Label(
            header,
            text=f"CH {number:02d}  ·  {channel['name'] or '(İsimsiz)'}",
            style="Title.TLabel", background="#20262e"
        ).pack(side="left")
        ttk.Button(
            header, text="Kanal adını düzenle",
            command=lambda: self.rename(number)
        ).pack(side="right")

        ttk.Label(
            self.detail,
            text="Ham parametre görünümü · Değerler mühendislik birimlerine çevrilmez.",
            style="Muted.TLabel", background="#20262e"
        ).pack(anchor="w", pady=(8, 12))

        grid = ttk.Frame(self.detail, style="Panel.TFrame")
        grid.pack(fill="x")
        fields = [
            ("Preamp / Gain", channel["preamp"]),
            ("Gate", channel["gate"]),
            ("Compressor / Dynamics", channel["dyn"]),
            ("EQ enable", channel["eq"]),
            ("Main mix", channel["mix"]),
        ]
        for index, (label, value) in enumerate(fields):
            box = ttk.LabelFrame(grid, text=label, padding=8)
            box.grid(
                row=index // 2, column=index % 2,
                sticky="nsew", padx=5, pady=5
            )
            ttk.Label(
                box, text=value or "Dosyada bulunamadı",
                wraplength=390, font=("Consolas", 9),
                background="#20262e"
            ).pack(anchor="w")
        grid.columnconfigure(0, weight=1)
        grid.columnconfigure(1, weight=1)

        ttk.Label(
            self.detail, text=f"EQ BANTLARI ({len(channel['eq_bands'])})",
            font=("Segoe UI Semibold", 11), background="#20262e"
        ).pack(anchor="w", pady=(15, 5))
        for line in channel["eq_bands"]:
            ttk.Label(
                self.detail, text=line, font=("Consolas", 9),
                background="#20262e"
            ).pack(anchor="w", pady=1)

        ttk.Label(
            self.detail, text=f"BUS GÖNDERİMLERİ ({len(channel['sends'])})",
            font=("Segoe UI Semibold", 11), background="#20262e"
        ).pack(anchor="w", pady=(15, 5))
        sends = ttk.Frame(self.detail, style="Panel.TFrame")
        sends.pack(fill="x")
        for index, line in enumerate(channel["sends"]):
            ttk.Label(
                sends, text=line, font=("Consolas", 8),
                background="#20262e"
            ).grid(
                row=index // 2, column=index % 2,
                sticky="w", padx=4, pady=2
            )

    def rename(self, number):
        channel = self.doc.channel(number)
        window = tk.Toplevel(self)
        window.title(f"CH {number:02d} adını değiştir")
        window.configure(bg="#20262e")
        window.transient(self)
        window.grab_set()

        ttk.Label(
            window,
            text="Kanal adı (X32 sınırlarına uygun kısa isim önerilir):"
        ).pack(padx=14, pady=(14, 5))
        value = tk.StringVar(value=channel["name"])
        entry = ttk.Entry(window, textvariable=value, width=32)
        entry.pack(padx=14, pady=5)
        entry.focus_set()

        def apply():
            try:
                self.doc.rename(number, value.get())
                self.dirty = True
                updated = self.doc.channel(number)
                self.tree.item(
                    str(number),
                    values=(
                        f"CH {number:02d}  {value.get() or '(İsimsiz)'}",
                        len(updated["eq_bands"]),
                        len(updated["sends"]),
                    )
                )
                window.destroy()
                self._render_channel(number)
                self._set_status(
                    f"CH {number:02d} adı değiştirildi · Henüz kaydedilmedi"
                )
            except Exception as error:
                messagebox.showerror(
                    "Değişiklik yapılamadı", str(error), parent=window
                )

        row = ttk.Frame(window)
        row.pack(pady=12)
        ttk.Button(row, text="İptal", command=window.destroy).pack(
            side="left", padx=4
        )
        ttk.Button(row, text="Uygula", command=apply).pack(
            side="left", padx=4
        )
        entry.bind("<Return>", lambda _event: apply())

    def save_as(self):
        if not self.doc:
            return
        path = filedialog.asksaveasfilename(
            title="SCN dosyasını farklı kaydet",
            defaultextension=".scn",
            initialfile=Path(self.doc.path or "show.scn").stem + "_edited.scn",
            filetypes=[("X32 Scene", "*.scn")]
        )
        if not path:
            return
        try:
            issues = self.doc.validate()
            if issues and not messagebox.askyesno(
                "Yapısal uyarı",
                "\n".join(issues) + "\n\nYine de kaydedilsin mi?"
            ):
                return
            size = self.doc.save_verified(path)
            self.doc.path = path
            self.dirty = False
            self._set_status(
                f"Kaydedildi ve yeniden okundu · {size:,} byte · {path}"
            )
            messagebox.showinfo(
                "Doğrulama başarılı",
                f"Dosya kaydedildi ve yeniden okundu.\n"
                f"Boyut: {size:,} byte\n\n"
                "Bu kontrol dosya bütünlüğünü doğrular; mikser firmware "
                "uyumluluğunu garanti etmez."
            )
        except Exception as error:
            messagebox.showerror("Kaydetme hatası", str(error))

    def export_usb(self):
        if not self.doc:
            return
        folder = filedialog.askdirectory(
            title="USB bellekte hedef klasörü seçin"
        )
        if not folder:
            return
        base = Path(self.doc.path or "STAGEMIX.scn").stem
        safe = re.sub(r"[^A-Za-z0-9_-]", "_", base).strip("_")[:16] or "STAGEMIX"
        path = str(Path(folder) / (safe + "_01.scn"))
        try:
            size = self.doc.save_verified(path)
            self._set_status(
                f"USB klasörüne aktarıldı ve doğrulandı · {size:,} byte"
            )
            messagebox.showinfo(
                "USB aktarımı",
                f"Dosya yazıldı ve yeniden okundu:\n{path}\n\n"
                "Not: X32 USB show klasör yapısı ve gerçek konsol import "
                "akışı henüz doğrulanmadı."
            )
        except Exception as error:
            messagebox.showerror("USB aktarım hatası", str(error))


if __name__ == "__main__":
    try:
        StageMixApp().mainloop()
    except Exception as error:
        messagebox.showerror("StageMix başlatılamadı", str(error))
        raise
