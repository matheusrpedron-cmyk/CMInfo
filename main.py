import customtkinter as ctk
import psutil
import platform
import cpuinfo
import socket
import getpass
import subprocess
import time
import hashlib
import concurrent.futures
from datetime import datetime
from functools import lru_cache

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")


def get_size(bytes_value: float) -> str:
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if bytes_value < 1024:
            return f"{bytes_value:.2f} {unit}"
        bytes_value /= 1024
    return f"{bytes_value:.2f} PB"


@lru_cache(maxsize=1)
def get_static_system_info() -> dict:
    uname = platform.uname()
    boot_time = datetime.fromtimestamp(psutil.boot_time())
    try:
        brand = cpuinfo.get_cpu_info().get("brand_raw", "N/A")
    except Exception:
        brand = uname.processor or "N/A"

    return {
        "system": f"{uname.system} {uname.release}",
        "version": uname.version,
        "arch": uname.machine,
        "hostname": uname.node,
        "processor": brand,
        "user": getpass.getuser(),
        "python": platform.python_version(),
        "boot": boot_time,
        "physical_cores": psutil.cpu_count(logical=False) or 1,
        "logical_cores": psutil.cpu_count(logical=True) or 1,
    }


@lru_cache(maxsize=1)
def get_gpu_info() -> tuple:
    gpus = []

    try:
        r = subprocess.run(
            ["nvidia-smi",
             "--query-gpu=name,memory.total,memory.used,memory.free,temperature.gpu,utilization.gpu",
             "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=4
        )
        if r.returncode == 0 and r.stdout.strip():
            for line in r.stdout.strip().splitlines():
                p = [x.strip() for x in line.split(",")]
                if len(p) >= 6:
                    gpus.append({
                        "name": p[0],
                        "memory_total": f"{p[1]} MB",
                        "memory_used": f"{p[2]} MB",
                        "memory_free": f"{p[3]} MB",
                        "temperature": f"{p[4]} °C",
                        "load": f"{p[5]}%",
                    })
            if gpus:
                return tuple(gpus)
    except Exception:
        pass

    if platform.system() == "Windows":
        try:
            r = subprocess.run(
                ["powershell", "-NoProfile", "-Command",
                 "Get-CimInstance Win32_VideoController | Select-Object Name, AdapterRAM | ConvertTo-Json"],
                capture_output=True, text=True, timeout=5
            )
            if r.returncode == 0 and r.stdout.strip():
                import json
                data = json.loads(r.stdout)
                if isinstance(data, dict):
                    data = [data]
                for item in data:
                    name = item.get("Name", "Desconhecida")
                    ram = item.get("AdapterRAM") or 0
                    gpus.append({
                        "name": name,
                        "memory_total": get_size(ram) if ram > 0 else "N/A",
                        "memory_used": "N/A",
                        "memory_free": "N/A",
                        "temperature": "N/A",
                        "load": "N/A",
                    })
                if gpus:
                    return tuple(gpus)
        except Exception:
            pass

    if platform.system() == "Linux":
        try:
            r = subprocess.run(["lspci"], capture_output=True, text=True, timeout=3)
            if r.returncode == 0:
                for line in r.stdout.splitlines():
                    if any(x in line for x in ("VGA", "3D", "Display")):
                        name = line.split(":", 2)[-1].strip()
                        gpus.append({
                            "name": name,
                            "memory_total": "N/A",
                            "memory_used": "N/A",
                            "memory_free": "N/A",
                            "temperature": "N/A",
                            "load": "N/A",
                        })
                if gpus:
                    return tuple(gpus)
        except Exception:
            pass

    return tuple()


# ========================= BENCHMARK =========================

def _cpu_work(iterations: int = 120_000) -> int:
    """Carga de CPU pura (hash + matemática) — retorna um valor para evitar otimização."""
    acc = 0
    data = b"CMInfo-benchmark-payload-2026"
    for i in range(iterations):
        h = hashlib.sha256(data + i.to_bytes(4, "little")).digest()
        acc += h[0] + (i * i) % 97
    return acc


def run_single_core_benchmark() -> dict:
    """Benchmark single-thread. Score = operações por segundo (maior = melhor)."""
    iterations = 180_000
    start = time.perf_counter()
    result = _cpu_work(iterations)
    elapsed = time.perf_counter() - start

    # Score normalizado (base aproximada em um Ryzen 5 / i5 moderno)
    ops_per_sec = iterations / elapsed if elapsed > 0 else 0
    score = int(ops_per_sec / 45)  # escala amigável

    return {
        "type": "Single-Core",
        "score": score,
        "time": elapsed,
        "ops": ops_per_sec,
        "result": result,
    }


def run_multi_core_benchmark() -> dict:
    """Benchmark multi-thread usando todos os núcleos lógicos."""
    workers = psutil.cpu_count(logical=True) or 4
    iterations_per_worker = 90_000

    start = time.perf_counter()
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as executor:
        futures = [executor.submit(_cpu_work, iterations_per_worker) for _ in range(workers)]
        results = [f.result() for f in concurrent.futures.as_completed(futures)]
    elapsed = time.perf_counter() - start

    total_ops = workers * iterations_per_worker
    ops_per_sec = total_ops / elapsed if elapsed > 0 else 0
    score = int(ops_per_sec / 45)

    return {
        "type": "Multi-Core",
        "score": score,
        "time": elapsed,
        "ops": ops_per_sec,
        "workers": workers,
        "result": sum(results),
    }


# ========================= APP =========================

class CMInfoApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("CMInfo")
        self.geometry("980x700")
        self.minsize(880, 620)

        # Ícone da janela
        try:
            import os
            icon_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "icon.ico")
            if os.path.exists(icon_path):
                self.iconbitmap(icon_path)
        except Exception:
            pass

        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        self.current_section = "system"
        self._cards = {}
        self._progress_bars = {}
        self._benchmark_running = False
        self._last_benchmark = {"single": None, "multi": None}

        self._build_sidebar()
        self._build_main_area()

        self.after(40, get_static_system_info)
        self.after(80, get_gpu_info)

        self.show_system()
        self.after(2200, self._auto_refresh)

    # ------------------------------------------------------------------
    def _build_sidebar(self):
        self.sidebar = ctk.CTkFrame(self, width=210, corner_radius=0)
        self.sidebar.grid(row=0, column=0, sticky="nsew")
        self.sidebar.grid_propagate(False)
        self.sidebar.grid_rowconfigure(9, weight=1)

        ctk.CTkLabel(
            self.sidebar, text="CMInfo",
            font=ctk.CTkFont(size=24, weight="bold")
        ).grid(row=0, column=0, padx=20, pady=(28, 16))

        buttons = [
            ("Sistema", self.show_system),
            ("Processador", self.show_cpu),
            ("Memória RAM", self.show_memory),
            ("Discos", self.show_disk),
            ("Placa de Vídeo", self.show_gpu),
            ("Rede", self.show_network),
            ("Bateria", self.show_battery),
            ("Benchmark CPU", self.show_benchmark),
        ]
        for i, (text, cmd) in enumerate(buttons, start=1):
            btn = ctk.CTkButton(
                self.sidebar, text=text, anchor="w", height=36,
                font=ctk.CTkFont(size=13),
                fg_color="transparent",
                text_color=("gray10", "gray90"),
                hover_color=("gray70", "gray30"),
                command=cmd
            )
            btn.grid(row=i, column=0, padx=14, pady=2, sticky="ew")

        ctk.CTkOptionMenu(
            self.sidebar, values=["Dark", "Light", "System"],
            command=lambda m: ctk.set_appearance_mode(m.lower())
        ).grid(row=10, column=0, padx=18, pady=8)

        ctk.CTkButton(
            self.sidebar, text="Atualizar", height=34,
            command=self.refresh_current
        ).grid(row=11, column=0, padx=18, pady=(4, 20))

    def _build_main_area(self):
        self.main_frame = ctk.CTkFrame(self, corner_radius=12)
        self.main_frame.grid(row=0, column=1, sticky="nsew", padx=14, pady=14)
        self.main_frame.grid_columnconfigure(0, weight=1)
        self.main_frame.grid_rowconfigure(1, weight=1)

        self.title_label = ctk.CTkLabel(
            self.main_frame, text="Sistema",
            font=ctk.CTkFont(size=24, weight="bold")
        )
        self.title_label.grid(row=0, column=0, padx=22, pady=(18, 8), sticky="w")

        self.content = ctk.CTkScrollableFrame(self.main_frame, corner_radius=10)
        self.content.grid(row=1, column=0, sticky="nsew", padx=12, pady=(0, 12))
        self.content.grid_columnconfigure(0, weight=1)

    # ------------------------------------------------------------------
    def clear_content(self):
        for w in self.content.winfo_children():
            w.destroy()
        self._cards.clear()
        self._progress_bars.clear()

    def add_card(self, key: str, title: str, value: str, row: int):
        card = ctk.CTkFrame(self.content, corner_radius=8)
        card.grid(row=row, column=0, sticky="ew", padx=8, pady=4)
        card.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(
            card, text=title, font=ctk.CTkFont(size=12),
            text_color=("gray40", "gray60")
        ).grid(row=0, column=0, padx=14, pady=10, sticky="w")

        val_label = ctk.CTkLabel(
            card, text=str(value),
            font=ctk.CTkFont(size=13, weight="bold"), anchor="e"
        )
        val_label.grid(row=0, column=1, padx=14, pady=10, sticky="e")
        self._cards[key] = val_label
        return val_label

    def add_section(self, text: str, row: int):
        ctk.CTkLabel(
            self.content, text=text,
            font=ctk.CTkFont(size=15, weight="bold")
        ).grid(row=row, column=0, padx=8, pady=(14, 4), sticky="w")

    def add_progress(self, key: str, row: int, value: float = 0.0, height: int = 16):
        frame = ctk.CTkFrame(self.content, corner_radius=8)
        frame.grid(row=row, column=0, sticky="ew", padx=8, pady=6)
        frame.grid_columnconfigure(0, weight=1)
        bar = ctk.CTkProgressBar(frame, height=height)
        bar.grid(row=0, column=0, padx=14, pady=12, sticky="ew")
        bar.set(max(0.0, min(1.0, value)))
        self._progress_bars[key] = bar
        return bar

    def update_card(self, key: str, value: str):
        if key in self._cards:
            self._cards[key].configure(text=str(value))

    def update_progress(self, key: str, value: float):
        if key in self._progress_bars:
            self._progress_bars[key].set(max(0.0, min(1.0, value)))

    # ------------------------------------------------------------------
    # Seções normais
    # ------------------------------------------------------------------
    def show_system(self):
        self.current_section = "system"
        self.title_label.configure(text="Sistema")
        self.clear_content()

        info = get_static_system_info()
        uptime = datetime.now() - info["boot"]

        data = [
            ("os", "Sistema Operacional", info["system"]),
            ("ver", "Versão", info["version"]),
            ("arch", "Arquitetura", info["arch"]),
            ("host", "Hostname", info["hostname"]),
            ("cpu", "Processador", info["processor"]),
            ("user", "Usuário", info["user"]),
            ("py", "Python", info["python"]),
            ("boot", "Boot em", info["boot"].strftime("%d/%m/%Y %H:%M:%S")),
            ("up", "Tempo ligado", str(uptime).split(".")[0]),
        ]
        for i, (key, title, val) in enumerate(data):
            self.add_card(key, title, val, i)

    def show_cpu(self):
        self.current_section = "cpu"
        self.title_label.configure(text="Processador")
        self.clear_content()

        info = get_static_system_info()
        freq = psutil.cpu_freq()
        total = psutil.cpu_percent(interval=0.12)
        per_core = psutil.cpu_percent(interval=0.05, percpu=True)

        data = [
            ("name", "Nome", info["processor"]),
            ("phys", "Núcleos físicos", info["physical_cores"]),
            ("log", "Núcleos lógicos", info["logical_cores"]),
            ("freq", "Frequência atual", f"{freq.current:.0f} MHz" if freq else "N/A"),
            ("fmax", "Frequência máx.", f"{freq.max:.0f} MHz" if freq and freq.max else "N/A"),
            ("usage", "Uso total", f"{total}%"),
        ]
        for i, (key, title, val) in enumerate(data):
            self.add_card(key, title, val, i)

        self.add_section("Uso por núcleo", len(data))
        base = len(data) + 1

        for i, pct in enumerate(per_core):
            card = ctk.CTkFrame(self.content, corner_radius=8)
            card.grid(row=base + i, column=0, sticky="ew", padx=8, pady=3)
            card.grid_columnconfigure(1, weight=1)

            ctk.CTkLabel(card, text=f"Núcleo {i}", font=ctk.CTkFont(size=12)).grid(
                row=0, column=0, padx=14, pady=8, sticky="w"
            )
            bar = ctk.CTkProgressBar(card, width=180)
            bar.grid(row=0, column=1, padx=8, pady=8, sticky="e")
            bar.set(pct / 100)
            self._progress_bars[f"core_{i}"] = bar

            lbl = ctk.CTkLabel(card, text=f"{pct}%", width=48)
            lbl.grid(row=0, column=2, padx=8, pady=8)
            self._cards[f"core_{i}"] = lbl

    def show_memory(self):
        self.current_section = "memory"
        self.title_label.configure(text="Memória RAM")
        self.clear_content()

        mem = psutil.virtual_memory()
        swap = psutil.swap_memory()

        data = [
            ("total", "Total", get_size(mem.total)),
            ("avail", "Disponível", get_size(mem.available)),
            ("used", "Usada", get_size(mem.used)),
            ("pct", "Percentual", f"{mem.percent}%"),
            ("stotal", "Swap Total", get_size(swap.total)),
            ("sused", "Swap Usado", get_size(swap.used)),
            ("spct", "Swap Percentual", f"{swap.percent}%"),
        ]
        for i, (key, title, val) in enumerate(data):
            self.add_card(key, title, val, i)

        self.add_progress("mem_bar", len(data), mem.percent / 100, height=18)

    def show_disk(self):
        self.current_section = "disk"
        self.title_label.configure(text="Discos")
        self.clear_content()

        row = 0
        for part in psutil.disk_partitions(all=False):
            try:
                usage = psutil.disk_usage(part.mountpoint)
            except (PermissionError, OSError):
                continue

            self.add_section(f"{part.device}  →  {part.mountpoint}", row)
            row += 1

            for title, val in (
                ("Sistema de arquivos", part.fstype),
                ("Total", get_size(usage.total)),
                ("Usado", get_size(usage.used)),
                ("Livre", get_size(usage.free)),
                ("Percentual", f"{usage.percent}%"),
            ):
                self.add_card(f"d{row}_{title}", title, val, row)
                row += 1

            self.add_progress(f"disk_{part.mountpoint}", row, usage.percent / 100)
            row += 1

    def show_gpu(self):
        self.current_section = "gpu"
        self.title_label.configure(text="Placa de Vídeo")
        self.clear_content()

        gpus = get_gpu_info()
        if not gpus:
            self.add_card("none", "Status", "Nenhuma GPU detectada", 0)
            self.add_card("tip", "Dica", "Drivers NVIDIA + nvidia-smi dão mais detalhes", 1)
            return

        row = 0
        for i, gpu in enumerate(gpus):
            self.add_section(f"GPU {i}", row)
            row += 1
            for key, title in (
                ("name", "Nome"),
                ("memory_total", "Memória total"),
                ("memory_used", "Memória usada"),
                ("memory_free", "Memória livre"),
                ("temperature", "Temperatura"),
                ("load", "Uso"),
            ):
                self.add_card(f"g{i}_{key}", title, gpu[key], row)
                row += 1

    def show_network(self):
        self.current_section = "network"
        self.title_label.configure(text="Rede")
        self.clear_content()

        info = get_static_system_info()
        try:
            local_ip = socket.gethostbyname(info["hostname"])
        except Exception:
            local_ip = "N/A"

        self.add_card("host", "Hostname", info["hostname"], 0)
        self.add_card("ip", "IP Local", local_ip, 1)

        row = 2
        for iface, addrs in psutil.net_if_addrs().items():
            self.add_section(f"Interface: {iface}", row)
            row += 1
            for addr in addrs:
                if addr.family == socket.AF_INET:
                    self.add_card(f"{iface}_v4", "IPv4", addr.address, row)
                    row += 1
                    if addr.netmask:
                        self.add_card(f"{iface}_mask", "Máscara", addr.netmask, row)
                        row += 1
                elif addr.family == socket.AF_INET6:
                    self.add_card(f"{iface}_v6", "IPv6", addr.address, row)
                    row += 1
                elif getattr(psutil, "AF_LINK", None) and addr.family == psutil.AF_LINK:
                    self.add_card(f"{iface}_mac", "MAC", addr.address, row)
                    row += 1

    def show_battery(self):
        self.current_section = "battery"
        self.title_label.configure(text="Bateria")
        self.clear_content()

        bat = psutil.sensors_battery()
        if bat is None:
            self.add_card("none", "Status", "Nenhuma bateria detectada", 0)
            return

        if bat.secsleft == psutil.POWER_TIME_UNLIMITED:
            time_left = "Carregando / Ilimitado"
        elif bat.secsleft == psutil.POWER_TIME_UNKNOWN:
            time_left = "Desconhecido"
        else:
            h, m = divmod(bat.secsleft // 60, 60)
            time_left = f"{h}h {m}min"

        self.add_card("pct", "Nível", f"{bat.percent}%", 0)
        self.add_card("plug", "Carregando", "Sim" if bat.power_plugged else "Não", 1)
        self.add_card("time", "Tempo restante", time_left, 2)
        self.add_progress("bat_bar", 3, bat.percent / 100, height=18)

    # ------------------------------------------------------------------
    # BENCHMARK
    # ------------------------------------------------------------------
    def show_benchmark(self):
        self.current_section = "benchmark"
        self.title_label.configure(text="Benchmark CPU")
        self.clear_content()

        info = get_static_system_info()

        # Info do processador
        self.add_section("Processador", 0)
        self.add_card("b_cpu", "CPU", info["processor"], 1)
        self.add_card("b_cores", "Núcleos", f"{info['physical_cores']} físicos / {info['logical_cores']} lógicos", 2)

        # Controles
        self.add_section("Testes", 3)

        controls = ctk.CTkFrame(self.content, corner_radius=8)
        controls.grid(row=4, column=0, sticky="ew", padx=8, pady=8)
        controls.grid_columnconfigure((0, 1), weight=1)

        self.btn_single = ctk.CTkButton(
            controls, text="▶  Single-Core", height=40,
            command=lambda: self._start_benchmark("single")
        )
        self.btn_single.grid(row=0, column=0, padx=10, pady=12, sticky="ew")

        self.btn_multi = ctk.CTkButton(
            controls, text="▶  Multi-Core", height=40,
            command=lambda: self._start_benchmark("multi")
        )
        self.btn_multi.grid(row=0, column=1, padx=10, pady=12, sticky="ew")

        # Status
        self.bench_status = ctk.CTkLabel(
            self.content, text="Pronto para testar",
            font=ctk.CTkFont(size=13),
            text_color=("gray40", "gray60")
        )
        self.bench_status.grid(row=5, column=0, padx=12, pady=(4, 2), sticky="w")

        self.bench_progress = ctk.CTkProgressBar(self.content, height=14)
        self.bench_progress.grid(row=6, column=0, sticky="ew", padx=12, pady=(0, 12))
        self.bench_progress.set(0)

        # Resultados
        self.add_section("Últimos resultados", 7)

        single = self._last_benchmark["single"]
        multi = self._last_benchmark["multi"]

        if single:
            self.add_card("s_score", "Single-Core Score", f"{single['score']}", 8)
            self.add_card("s_time", "Single-Core Tempo", f"{single['time']:.2f}s", 9)
            self.add_card("s_ops", "Single-Core Ops/s", f"{single['ops']:,.0f}", 10)
        else:
            self.add_card("s_score", "Single-Core Score", "—", 8)
            self.add_card("s_time", "Single-Core Tempo", "—", 9)
            self.add_card("s_ops", "Single-Core Ops/s", "—", 10)

        if multi:
            self.add_card("m_score", "Multi-Core Score", f"{multi['score']}", 11)
            self.add_card("m_time", "Multi-Core Tempo", f"{multi['time']:.2f}s", 12)
            self.add_card("m_ops", "Multi-Core Ops/s", f"{multi['ops']:,.0f}", 13)
            self.add_card("m_workers", "Threads usadas", str(multi.get("workers", "—")), 14)
        else:
            self.add_card("m_score", "Multi-Core Score", "—", 11)
            self.add_card("m_time", "Multi-Core Tempo", "—", 12)
            self.add_card("m_ops", "Multi-Core Ops/s", "—", 13)

        # Dica
        tip = ctk.CTkLabel(
            self.content,
            text="Quanto maior o Score, melhor o desempenho.\nFeche outros programas pesados para resultados mais precisos.",
            font=ctk.CTkFont(size=12),
            text_color=("gray45", "gray55"),
            justify="left"
        )
        tip.grid(row=15, column=0, padx=12, pady=(16, 8), sticky="w")

    def _start_benchmark(self, mode: str):
        if self._benchmark_running:
            return

        self._benchmark_running = True
        self.btn_single.configure(state="disabled")
        self.btn_multi.configure(state="disabled")
        self.bench_status.configure(text="Executando benchmark... aguarde")
        self.bench_progress.set(0.15)
        self.bench_progress.start()

        # Roda em thread para não travar a UI
        import threading

        def worker():
            try:
                if mode == "single":
                    result = run_single_core_benchmark()
                    self._last_benchmark["single"] = result
                else:
                    result = run_multi_core_benchmark()
                    self._last_benchmark["multi"] = result
            except Exception as e:
                result = {"error": str(e)}
            finally:
                self.after(0, lambda: self._benchmark_finished(mode, result))

        threading.Thread(target=worker, daemon=True).start()

    def _benchmark_finished(self, mode: str, result: dict):
        self.bench_progress.stop()
        self.bench_progress.set(1.0)
        self._benchmark_running = False
        self.btn_single.configure(state="normal")
        self.btn_multi.configure(state="normal")

        if "error" in result:
            self.bench_status.configure(text=f"Erro: {result['error']}")
            return

        self.bench_status.configure(
            text=f"{result['type']} finalizado — Score: {result['score']}"
        )

        # Atualiza os cards de resultado sem recriar a tela inteira
        if mode == "single":
            self.update_card("s_score", f"{result['score']}")
            self.update_card("s_time", f"{result['time']:.2f}s")
            self.update_card("s_ops", f"{result['ops']:,.0f}")
        else:
            self.update_card("m_score", f"{result['score']}")
            self.update_card("m_time", f"{result['time']:.2f}s")
            self.update_card("m_ops", f"{result['ops']:,.0f}")
            self.update_card("m_workers", str(result.get("workers", "—")))

    # ------------------------------------------------------------------
    def refresh_current(self):
        {
            "system": self.show_system,
            "cpu": self.show_cpu,
            "memory": self.show_memory,
            "disk": self.show_disk,
            "gpu": self.show_gpu,
            "network": self.show_network,
            "battery": self.show_battery,
            "benchmark": self.show_benchmark,
        }.get(self.current_section, lambda: None)()

    def _light_refresh(self):
        sec = self.current_section
        if sec == "system":
            info = get_static_system_info()
            uptime = datetime.now() - info["boot"]
            self.update_card("up", str(uptime).split(".")[0])
        elif sec == "cpu":
            total = psutil.cpu_percent(interval=0)
            per_core = psutil.cpu_percent(interval=0, percpu=True)
            freq = psutil.cpu_freq()
            self.update_card("usage", f"{total}%")
            if freq:
                self.update_card("freq", f"{freq.current:.0f} MHz")
            for i, pct in enumerate(per_core):
                self.update_card(f"core_{i}", f"{pct}%")
                self.update_progress(f"core_{i}", pct / 100)
        elif sec == "memory":
            mem = psutil.virtual_memory()
            swap = psutil.swap_memory()
            self.update_card("avail", get_size(mem.available))
            self.update_card("used", get_size(mem.used))
            self.update_card("pct", f"{mem.percent}%")
            self.update_card("sused", get_size(swap.used))
            self.update_card("spct", f"{swap.percent}%")
            self.update_progress("mem_bar", mem.percent / 100)
        elif sec == "battery":
            bat = psutil.sensors_battery()
            if bat:
                self.update_card("pct", f"{bat.percent}%")
                self.update_card("plug", "Sim" if bat.power_plugged else "Não")
                self.update_progress("bat_bar", bat.percent / 100)

    def _auto_refresh(self):
        try:
            if not self._benchmark_running:
                self._light_refresh()
        except Exception:
            pass
        self.after(2000, self._auto_refresh)


if __name__ == "__main__":
    app = CMInfoApp()
    app.mainloop()
