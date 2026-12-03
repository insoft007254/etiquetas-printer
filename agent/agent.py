# SPDX-License-Identifier: GPL-3.0-only

import base64
import io
import json
import math
import os
import queue
import threading
import urllib.error
import urllib.request
from pathlib import Path
import tkinter as tk
from tkinter import messagebox, ttk

try:
    import win32con
    import win32print
    import win32ui
    from PIL import Image, ImageWin
except ImportError as error:
    raise SystemExit(
        "Faltan dependencias. Ejecute: py -m pip install -r requirements.txt"
    ) from error


POLL_SECONDS = 3
MAX_LABEL_MM = 200
DEFAULT_LABEL_WIDTH_MM = 50.0
DEFAULT_LABEL_HEIGHT_MM = 25.0
DEFAULT_GAP_MM = 4.0
AIYIN_E41_DPI = 203
CONFIG_PATH = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "EtiquetasPrinters" / "config.json"
MEDIA_MODE_LABELS = {
    "driver": "Controlador de Windows",
    "tspl_gap": "TSPL: etiqueta con espacio",
    "tspl_continuous": "TSPL: papel continuo",
}


def resolve_printer_name(saved_name, printer_names):
    if saved_name in printer_names:
        return saved_name

    normalized_saved = "".join(char.casefold() for char in saved_name if char.isalnum())
    if len(normalized_saved) < 5:
        return ""
    matches = [
        name for name in printer_names
        if normalized_saved in "".join(char.casefold() for char in name if char.isalnum())
    ]
    return matches[0] if len(matches) == 1 else ""


def build_tspl_bitmap_job(png_bytes, copies, width_mm, height_mm, dpi_x, dpi_y, media_mode, gap_mm):
    if not isinstance(copies, int) or copies < 1 or copies > 100:
        raise ValueError("La cantidad de copias debe estar entre 1 y 100.")
    if media_mode not in ("tspl_gap", "tspl_continuous"):
        raise ValueError("El modo de papel TSPL no es válido.")
    if not all(math.isfinite(value) and 10 <= value <= MAX_LABEL_MM for value in (width_mm, height_mm)):
        raise ValueError("El tamaño de etiqueta no es válido.")
    if media_mode == "tspl_gap" and not math.isfinite(gap_mm):
        raise ValueError("El espacio entre etiquetas no es válido.")
    if media_mode == "tspl_gap" and not 0 < gap_mm <= 20:
        raise ValueError("El espacio debe estar entre 0.1 y 20 mm.")

    image = Image.open(io.BytesIO(png_bytes))
    if image.format != "PNG":
        raise ValueError("El trabajo no contiene una imagen PNG.")
    image.load()
    dots_w = round(width_mm * dpi_x / 25.4)
    dots_h = round(height_mm * dpi_y / 25.4)
    if dots_w < 1 or dots_h < 1:
        raise ValueError("La resolución de la impresora no permite ese tamaño.")

    rgba = image.convert("RGBA")
    white_background = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
    image = Image.alpha_composite(white_background, rgba).convert("L")
    image = image.resize((dots_w, dots_h), Image.Resampling.LANCZOS)
    pixels = image.load()
    byte_width = (dots_w + 7) // 8
    bitmap = bytearray(byte_width * dots_h)
    for y in range(dots_h):
        row_offset = y * byte_width
        for x in range(dots_w):
            if pixels[x, y] >= 128:
                bitmap[row_offset + x // 8] |= 1 << (7 - x % 8)

    gap_command = "0 mm" if media_mode == "tspl_continuous" else f"{gap_mm:.2f} mm"
    commands = (
        f"SIZE {width_mm:g} mm,{height_mm:g} mm\r\n"
        f"GAP {gap_command},0 mm\r\n"
        "DIRECTION 0\r\n"
        "CLS\r\n"
        f"BITMAP 0,0,{byte_width},{dots_h},0,"
    ).encode("ascii")
    return commands + bytes(bitmap) + f"\r\nPRINT 1,{copies}\r\n".encode("ascii")


def build_gap_calibration_command(gap_mm):
    if not math.isfinite(gap_mm) or not 0 < gap_mm <= 20:
        raise ValueError("El espacio debe estar entre 0.1 y 20 mm.")
    return f"GAP {gap_mm:.2f} mm,0 mm\r\nGAPDETECT\r\n".encode("ascii")


def send_raw_to_printer(printer_name, payload, document_name):
    try:
        printer = win32print.OpenPrinter(printer_name)
    except Exception as error:
        raise RuntimeError(
            f"No se pudo abrir la cola de impresion de Windows '{printer_name}': {error}"
        ) from error
    job_started = False
    try:
        win32print.StartDocPrinter(printer, 1, (document_name, None, "RAW"))
        job_started = True
        win32print.StartPagePrinter(printer)
        written = win32print.WritePrinter(printer, payload)
        if written != len(payload):
            raise OSError(f"La cola aceptó {written} de {len(payload)} bytes.")
        win32print.EndPagePrinter(printer)
        win32print.EndDocPrinter(printer)
        job_started = False
    except Exception:
        if job_started:
            win32print.AbortPrinter(printer)
        raise
    finally:
        win32print.ClosePrinter(printer)


def get_tspl_printer_resolution(printer_name):
    printer_dc = win32ui.CreateDC()
    try:
        try:
            printer_dc.CreatePrinterDC(printer_name)
        except Exception as error:
            printer = win32print.OpenPrinter(printer_name)
            try:
                driver_name = str(win32print.GetPrinter(printer, 2).get("pDriverName", ""))
            finally:
                win32print.ClosePrinter(printer)

            if "aiyin e41 pro" in driver_name.casefold():
                return AIYIN_E41_DPI, AIYIN_E41_DPI
            raise RuntimeError(
                f"No se pudo abrir la cola grafica de '{printer_name}' "
                f"para consultar los DPI: {error}"
            ) from error

        return (
            printer_dc.GetDeviceCaps(win32con.LOGPIXELSX),
            printer_dc.GetDeviceCaps(win32con.LOGPIXELSY),
        )
    finally:
        printer_dc.DeleteDC()


def print_tspl_label(printer_name, png_bytes, copies, width_mm, height_mm, media_mode, gap_mm):
    dpi_x, dpi_y = get_tspl_printer_resolution(printer_name)
    job = build_tspl_bitmap_job(
        png_bytes, copies, width_mm, height_mm, dpi_x, dpi_y, media_mode, gap_mm
    )
    send_raw_to_printer(printer_name, job, "EtiquetasPrinters TSPL")


def calibrate_gap_sensor(printer_name, gap_mm):
    send_raw_to_printer(
        printer_name,
        build_gap_calibration_command(gap_mm),
        "EtiquetasPrinters calibrar gap",
    )


def local_printers():
    flags = win32print.PRINTER_ENUM_LOCAL | win32print.PRINTER_ENUM_CONNECTIONS
    printers = win32print.EnumPrinters(flags)
    return sorted({printer[2] for printer in printers if len(printer) > 2 and printer[2]})


def request_json(url, token, payload=None):
    body = None if payload is None else json.dumps(payload).encode("utf-8")
    headers = {"Authorization": f"Bearer {token}", "Accept": "application/json"}
    if body is not None:
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(url, data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            data = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"API HTTP {error.code}: {detail[:500]}") from error
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as error:
        raise RuntimeError(f"No se pudo comunicar con la API: {error}") from error
    if not isinstance(data, dict) or data.get("estado") != "ok":
        raise RuntimeError("La API devolvio una respuesta inesperada.")
    return data


def print_label(printer_name, png_bytes, copies, width_mm, height_mm):
    if not isinstance(copies, int) or copies < 1 or copies > 100:
        raise ValueError("La cantidad de copias debe estar entre 1 y 100.")
    if not all(math.isfinite(value) and 10 <= value <= MAX_LABEL_MM for value in (width_mm, height_mm)):
        raise ValueError("El tamano de etiqueta no es valido.")

    image = Image.open(io.BytesIO(png_bytes))
    if image.format != "PNG":
        raise ValueError("El trabajo no contiene una imagen PNG.")
    image.load()
    image = image.convert("RGB")

    printer_dc = win32ui.CreateDC()
    printer_dc.CreatePrinterDC(printer_name)
    document_started = False
    try:
        dpi_x = printer_dc.GetDeviceCaps(win32con.LOGPIXELSX)
        dpi_y = printer_dc.GetDeviceCaps(win32con.LOGPIXELSY)
        page_width_mm = printer_dc.GetDeviceCaps(win32con.PHYSICALWIDTH) * 25.4 / dpi_x
        page_height_mm = printer_dc.GetDeviceCaps(win32con.PHYSICALHEIGHT) * 25.4 / dpi_y
        if abs(page_width_mm - width_mm) > 2 or abs(page_height_mm - height_mm) > 2:
            raise ValueError(
                f"El controlador tiene papel de {page_width_mm:.1f} x {page_height_mm:.1f} mm; "
                f"se requiere {width_mm:g} x {height_mm:g} mm. Configure ese tamano en las "
                "preferencias de la impresora y vuelva a intentar."
            )

        draw_width = round(width_mm * dpi_x / 25.4)
        draw_height = round(height_mm * dpi_y / 25.4)
        offset_x = printer_dc.GetDeviceCaps(win32con.PHYSICALOFFSETX)
        offset_y = printer_dc.GetDeviceCaps(win32con.PHYSICALOFFSETY)
        if draw_width > printer_dc.GetDeviceCaps(win32con.HORZRES) + offset_x:
            raise ValueError("El area imprimible del controlador es menor que el ancho de etiqueta.")
        if draw_height > printer_dc.GetDeviceCaps(win32con.VERTRES) + offset_y:
            raise ValueError("El area imprimible del controlador es menor que el alto de etiqueta.")

        dib = ImageWin.Dib(image)
        printer_dc.StartDoc(f"Etiqueta local - {printer_name}")
        document_started = True
        for _ in range(copies):
            printer_dc.StartPage()
            dib.draw(
                printer_dc.GetHandleOutput(),
                (-offset_x, -offset_y, draw_width - offset_x, draw_height - offset_y),
            )
            printer_dc.EndPage()
        printer_dc.EndDoc()
        document_started = False
    finally:
        if document_started:
            printer_dc.AbortDoc()
        printer_dc.DeleteDC()


class EtiquetasPrintersApp:
    def __init__(self, root):
        self.root = root
        self.root.title("EtiquetasPrinters - Agente local")
        self.root.resizable(False, False)
        self.events = queue.Queue()
        self.stop_event = threading.Event()
        self.print_lock = threading.Lock()
        self.worker = None
        self.media_mode = "driver"
        self.label_width_mm = DEFAULT_LABEL_WIDTH_MM
        self.label_height_mm = DEFAULT_LABEL_HEIGHT_MM
        self.gap_mm = DEFAULT_GAP_MM
        self.needs_media_review = False
        self.pending_settings = {}

        self.api_var = tk.StringVar()
        self.token_var = tk.StringVar()
        self.printer_var = tk.StringVar()
        self.media_mode_var = tk.StringVar(value=MEDIA_MODE_LABELS["driver"])
        self.label_width_mm_var = tk.StringVar(value=f"{DEFAULT_LABEL_WIDTH_MM:g}")
        self.label_height_mm_var = tk.StringVar(value=f"{DEFAULT_LABEL_HEIGHT_MM:g}")
        self.gap_mm_var = tk.StringVar(value=f"{DEFAULT_GAP_MM:g}")
        self.status_var = tk.StringVar(value="Configure la API y la impresora para iniciar.")

        frame = ttk.Frame(root, padding=16)
        frame.grid(sticky="nsew")
        ttk.Label(frame, text="URL base de la API").grid(row=0, column=0, sticky="w")
        ttk.Entry(frame, textvariable=self.api_var, width=58).grid(row=1, column=0, columnspan=2, sticky="ew", pady=(3, 10))
        ttk.Label(frame, text="Token del agente").grid(row=2, column=0, sticky="w")
        ttk.Entry(frame, textvariable=self.token_var, show="*", width=58).grid(row=3, column=0, columnspan=2, sticky="ew", pady=(3, 10))
        ttk.Label(frame, text="Impresora local").grid(row=4, column=0, sticky="w")
        self.printer_box = ttk.Combobox(frame, textvariable=self.printer_var, width=47, state="readonly")
        self.printer_box.grid(row=5, column=0, sticky="ew", pady=(3, 10))
        ttk.Button(frame, text="Actualizar", command=self.refresh_printers).grid(row=5, column=1, padx=(8, 0), sticky="ew")
        media_frame = ttk.LabelFrame(frame, text="Avance del papel", padding=8)
        media_frame.grid(row=6, column=0, columnspan=2, sticky="ew", pady=(0, 10))
        ttk.Label(media_frame, text="Modo").grid(row=0, column=0, sticky="w")
        self.media_mode_box = ttk.Combobox(
            media_frame,
            textvariable=self.media_mode_var,
            values=list(MEDIA_MODE_LABELS.values()),
            state="readonly",
            width=32,
        )
        self.media_mode_box.grid(row=0, column=1, columnspan=3, sticky="ew", padx=(8, 0))
        self.media_mode_box.bind("<<ComboboxSelected>>", self.update_media_controls)
        ttk.Label(media_frame, text="Ancho etiqueta (mm)").grid(row=1, column=0, sticky="w", pady=(6, 0))
        self.label_width_mm_box = ttk.Spinbox(
            media_frame,
            textvariable=self.label_width_mm_var,
            from_=10,
            to=MAX_LABEL_MM,
            increment=0.1,
            width=8,
        )
        self.label_width_mm_box.grid(row=1, column=1, sticky="w", padx=(8, 12), pady=(6, 0))
        ttk.Label(media_frame, text="Alto etiqueta (mm)").grid(row=1, column=2, sticky="w", pady=(6, 0))
        self.label_height_mm_box = ttk.Spinbox(
            media_frame,
            textvariable=self.label_height_mm_var,
            from_=10,
            to=MAX_LABEL_MM,
            increment=0.1,
            width=8,
        )
        self.label_height_mm_box.grid(row=1, column=3, sticky="w", padx=(8, 0), pady=(6, 0))
        ttk.Label(media_frame, text="Separación GAP (mm)").grid(row=2, column=0, sticky="w", pady=(6, 0))
        self.gap_mm_box = ttk.Spinbox(
            media_frame,
            textvariable=self.gap_mm_var,
            from_=0.1,
            to=20.0,
            increment=0.1,
            width=8,
        )
        self.gap_mm_box.grid(row=2, column=1, sticky="w", padx=(8, 0), pady=(6, 0))
        self.calibrate_button = ttk.Button(
            media_frame,
            text="Calibrar sensor GAP",
            command=self.start_gap_calibration,
        )
        self.calibrate_button.grid(row=2, column=2, columnspan=2, sticky="ew", padx=(8, 0), pady=(6, 0))
        ttk.Label(
            media_frame,
            text="Ancho/alto: cara adhesiva. Paso total = alto + GAP. TSPL envía estas medidas directamente.",
            wraplength=420,
        ).grid(row=3, column=0, columnspan=4, sticky="w", pady=(6, 0))
        self.connect_button = ttk.Button(frame, text="Guardar y validar", command=self.save_and_start)
        self.connect_button.grid(row=7, column=0, columnspan=2, sticky="ew")
        ttk.Label(frame, textvariable=self.status_var, wraplength=430).grid(row=8, column=0, columnspan=2, sticky="w", pady=(12, 0))

        self.refresh_printers()
        self.load_config()
        self.update_media_controls()
        self.root.after(200, self.process_events)
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        if (
            self.api_var.get()
            and self.token_var.get()
            and self.printer_var.get() in self.printer_box["values"]
        ):
            if self.needs_media_review:
                self.status_var.set(
                    "Revise el papel: cara 50 x 25 mm y GAP 4 mm; luego pulse Guardar y validar."
                )
            else:
                self.root.after(500, self.start_polling)
        elif self.printer_var.get():
            self.status_var.set("La impresora guardada no esta disponible; seleccione una impresora detectada.")

    def refresh_printers(self):
        try:
            names = local_printers()
        except Exception as error:
            self.status_var.set(f"No se pudieron detectar las impresoras: {error}")
            return
        self.printer_box["values"] = names
        if self.printer_var.get() not in names and names:
            self.printer_var.set(names[0])
        elif not names:
            self.status_var.set("Windows no reporta impresoras instaladas.")

    def load_config(self):
        try:
            config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return
        except (OSError, json.JSONDecodeError) as error:
            self.status_var.set(f"No se pudo leer la configuracion local: {error}")
            return
        self.needs_media_review = not (
            "label_width_mm" in config and "label_height_mm" in config
        )
        self.api_var.set(config.get("api_url", ""))
        self.token_var.set(config.get("token", ""))
        saved_printer = config.get("printer", "")
        printer = resolve_printer_name(saved_printer, list(self.printer_box["values"]))
        self.printer_var.set(printer)
        if saved_printer and not printer:
            self.status_var.set("La impresora guardada ya no existe; seleccione la impresora instalada.")
        self.media_mode = config.get("media_mode", "driver")
        if self.media_mode not in MEDIA_MODE_LABELS:
            self.media_mode = "driver"
        try:
            label_width_mm = float(config.get("label_width_mm", DEFAULT_LABEL_WIDTH_MM))
        except (TypeError, ValueError):
            label_width_mm = DEFAULT_LABEL_WIDTH_MM
        self.label_width_mm = (
            label_width_mm
            if math.isfinite(label_width_mm) and 10 <= label_width_mm <= MAX_LABEL_MM
            else DEFAULT_LABEL_WIDTH_MM
        )
        try:
            label_height_mm = float(config.get("label_height_mm", DEFAULT_LABEL_HEIGHT_MM))
        except (TypeError, ValueError):
            label_height_mm = DEFAULT_LABEL_HEIGHT_MM
        self.label_height_mm = (
            label_height_mm
            if math.isfinite(label_height_mm) and 10 <= label_height_mm <= MAX_LABEL_MM
            else DEFAULT_LABEL_HEIGHT_MM
        )
        try:
            gap_mm = float(config.get("gap_mm", DEFAULT_GAP_MM))
        except (TypeError, ValueError):
            gap_mm = DEFAULT_GAP_MM
        self.gap_mm = gap_mm if math.isfinite(gap_mm) and 0 < gap_mm <= 20 else DEFAULT_GAP_MM
        self.media_mode_var.set(MEDIA_MODE_LABELS[self.media_mode])
        self.label_width_mm_var.set(f"{self.label_width_mm:g}")
        self.label_height_mm_var.set(f"{self.label_height_mm:g}")
        self.gap_mm_var.set(f"{self.gap_mm:g}")

    def update_media_controls(self, _event=None):
        gap_mode = self.media_mode_var.get() == MEDIA_MODE_LABELS["tspl_gap"]
        tspl_mode = self.media_mode_var.get() in (
            MEDIA_MODE_LABELS["tspl_gap"],
            MEDIA_MODE_LABELS["tspl_continuous"],
        )
        self.label_width_mm_box.configure(state="normal" if tspl_mode else "disabled")
        self.label_height_mm_box.configure(state="normal" if tspl_mode else "disabled")
        self.gap_mm_box.configure(state="normal" if gap_mode else "disabled")
        self.calibrate_button.configure(state="normal" if gap_mode else "disabled")

    def save_and_start(self):
        api_url = self.api_var.get().strip().rstrip("/")
        token = self.token_var.get().strip()
        printer = self.printer_var.get().strip()
        selected_mode = self.media_mode_var.get()
        media_mode = next(
            (mode for mode, label in MEDIA_MODE_LABELS.items() if label == selected_mode),
            None,
        )
        if not api_url.startswith("https://"):
            messagebox.showerror("Configuracion", "La URL de la API debe usar HTTPS.")
            return
        if len(token) < 32:
            messagebox.showerror("Configuracion", "El token debe tener al menos 32 caracteres.")
            return
        if printer not in local_printers():
            messagebox.showerror("Configuracion", "Seleccione una impresora instalada en Windows.")
            return
        if media_mode is None:
            messagebox.showerror("Configuracion", "Seleccione un modo de avance de papel.")
            return
        try:
            label_width_mm = float(self.label_width_mm_var.get().replace(",", "."))
            label_height_mm = float(self.label_height_mm_var.get().replace(",", "."))
            gap_mm = float(self.gap_mm_var.get().replace(",", "."))
        except ValueError:
            messagebox.showerror("Configuracion", "Las medidas deben ser numeros en milimetros.")
            return
        if not all(
            math.isfinite(value) and 10 <= value <= MAX_LABEL_MM
            for value in (label_width_mm, label_height_mm)
        ):
            messagebox.showerror("Configuracion", "El ancho y alto deben estar entre 10 y 200 mm.")
            return
        if media_mode == "tspl_gap" and not 0.1 <= gap_mm <= 20:
            messagebox.showerror("Configuracion", "El espacio debe estar entre 0.1 y 20 mm.")
            return
        if media_mode.startswith("tspl_") and not self.printer_supports_tspl(printer):
            messagebox.showerror(
                "Configuracion",
                "El modo TSPL solo se habilita con un controlador AiYin, TSC o Seagull compatible.",
            )
            return
        self.pending_settings = {
            "media_mode": media_mode,
            "label_width_mm": label_width_mm,
            "label_height_mm": label_height_mm,
            "gap_mm": gap_mm,
        }
        self.connect_button.configure(state="disabled")
        self.status_var.set("Verificando token y conexion con la API...")
        threading.Thread(
            target=self.verify_and_save,
            args=(api_url, token, printer, media_mode, label_width_mm, label_height_mm, gap_mm),
            daemon=True,
        ).start()

    @staticmethod
    def printer_supports_tspl(printer_name):
        handle = win32print.OpenPrinter(printer_name)
        try:
            driver = str(win32print.GetPrinter(handle, 2).get("pDriverName", "")).casefold()
        finally:
            win32print.ClosePrinter(handle)
        return any(name in driver for name in ("aiyin", "tsc", "seagull"))

    def verify_and_save(self, api_url, token, printer, media_mode, label_width_mm, label_height_mm, gap_mm):
        try:
            request_json(f"{api_url}/check.php", token, {})
            CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
            CONFIG_PATH.write_text(
                json.dumps(
                    {
                        "api_url": api_url,
                        "token": token,
                        "printer": printer,
                        "media_mode": media_mode,
                        "label_width_mm": label_width_mm,
                        "label_height_mm": label_height_mm,
                        "gap_mm": gap_mm,
                    },
                    indent=2,
                ),
                encoding="utf-8",
            )
        except Exception as error:
            self.events.put(("connection_error", f"No se pudo conectar: {error}"))
            return
        self.events.put(
            ("connection_success", f"Token validado. Iniciando consulta de trabajos para '{printer}'...")
        )

    def start_gap_calibration(self):
        printer = self.printer_var.get().strip()
        if self.media_mode_var.get() != MEDIA_MODE_LABELS["tspl_gap"]:
            messagebox.showerror("Calibracion", "Seleccione primero el modo TSPL con espacio.")
            return
        if not printer:
            messagebox.showerror("Calibracion", "Seleccione una impresora.")
            return
        try:
            gap_mm = float(self.gap_mm_var.get().replace(",", "."))
        except ValueError:
            messagebox.showerror("Calibracion", "El espacio debe ser un numero en milimetros.")
            return
        if not 0.1 <= gap_mm <= 20:
            messagebox.showerror("Calibracion", "El espacio debe estar entre 0.1 y 20 mm.")
            return
        if not self.printer_supports_tspl(printer):
            messagebox.showerror(
                "Calibracion",
                "La impresora seleccionada no tiene un controlador AiYin, TSC o Seagull compatible.",
            )
            return
        if not messagebox.askyesno(
            "Calibrar sensor GAP",
            "La impresora avanzara varias etiquetas para medir el espacio. "
            "Cargue el rollo correcto y confirme que no haya otro trabajo en curso.",
        ):
            return

        self.calibrate_button.configure(state="disabled")
        self.status_var.set("Calibrando el sensor; la impresora avanzara etiquetas...")
        threading.Thread(
            target=self.run_gap_calibration,
            args=(printer, gap_mm),
            daemon=True,
        ).start()

    def run_gap_calibration(self, printer, gap_mm):
        try:
            with self.print_lock:
                calibrate_gap_sensor(printer, gap_mm)
        except Exception as error:
            self.events.put(("calibration_error", f"No se pudo calibrar el sensor GAP: {error}"))
            return
        self.events.put(("calibration_success", "Comando de calibracion enviado a la impresora."))

    def start_polling(self):
        if self.worker and self.worker.is_alive():
            return
        if not self.api_var.get().strip() or not self.token_var.get().strip() or not self.printer_var.get().strip():
            self.status_var.set("Complete la URL, el token y la impresora.")
            return
        self.stop_event.clear()
        self.worker = threading.Thread(target=self.poll_queue, daemon=True)
        self.worker.start()
        self.status_var.set(f"Conectando a la API para {self.printer_var.get()}...")

    def poll_queue(self):
        api_url = self.api_var.get().strip().rstrip("/")
        token = self.token_var.get().strip()
        printer = self.printer_var.get().strip()
        while not self.stop_event.is_set():
            try:
                response = request_json(f"{api_url}/claim.php", token, {})
                job = response.get("trabajo")
                if job:
                    self.events.put(("status", f"Imprimiendo trabajo #{job.get('id')}..."))
                    self.process_job(api_url, token, printer, job)
                elif self.stop_event.wait(POLL_SECONDS):
                    break
            except Exception as error:
                self.events.put(("status", f"Error de conexion/API: {error}"))
                if self.stop_event.wait(POLL_SECONDS):
                    break

    def process_job(self, api_url, token, printer, job):
        job_id = job.get("id")
        try:
            png = base64.b64decode(job["imagen_base64"], validate=True)
            copies = int(job["copias"])
            width_mm = float(job["ancho_mm"])
            height_mm = float(job["alto_mm"])
            with self.print_lock:
                if self.media_mode == "driver":
                    print_label(printer, png, copies, width_mm, height_mm)
                else:
                    print_tspl_label(
                        printer,
                        png,
                        copies,
                        self.label_width_mm,
                        self.label_height_mm,
                        self.media_mode,
                        self.gap_mm,
                    )
        except Exception as error:
            try:
                self.finish_job(api_url, token, job_id, "failed", str(error))
                self.events.put(("status", f"Trabajo #{job_id} rechazado: {error}"))
            except Exception as report_error:
                self.events.put(("status", f"Fallo el trabajo #{job_id} y no se pudo informar a la API: {report_error}"))
            return
        try:
            self.finish_job(api_url, token, job_id, "printed", "")
            self.events.put(("status", f"Trabajo #{job_id}: {copies} etiqueta(s) impresas."))
        except Exception as error:
            self.events.put(("status", f"Trabajo #{job_id} impreso, pero falta confirmar el resultado con la API: {error}"))

    def finish_job(self, api_url, token, job_id, status, message):
        response = request_json(
            f"{api_url}/finish.php",
            token,
            {"trabajo_id": job_id, "estado": status, "mensaje": message[:1000]},
        )
        if response.get("estado") != "ok":
            raise RuntimeError("La API no confirmo la finalizacion del trabajo.")

    def process_events(self):
        while True:
            try:
                event = self.events.get_nowait()
            except queue.Empty:
                break
            kind, message = event[:2]
            if kind == "status":
                self.status_var.set(message)
            elif kind in ("connection_error", "connection_success"):
                try:
                    self.status_var.set(message)
                    if kind == "connection_success":
                        self.media_mode = self.pending_settings.get("media_mode", "driver")
                        self.label_width_mm = self.pending_settings.get(
                            "label_width_mm", DEFAULT_LABEL_WIDTH_MM
                        )
                        self.label_height_mm = self.pending_settings.get(
                            "label_height_mm", DEFAULT_LABEL_HEIGHT_MM
                        )
                        self.gap_mm = self.pending_settings.get("gap_mm", DEFAULT_GAP_MM)
                        self.needs_media_review = False
                        self.api_var.set(self.api_var.get().strip().rstrip("/"))
                        self.start_polling()
                finally:
                    self.connect_button.configure(state="normal")
            elif kind in ("calibration_error", "calibration_success"):
                try:
                    self.status_var.set(message)
                finally:
                    self.update_media_controls()
        self.root.after(200, self.process_events)

    def close(self):
        self.stop_event.set()
        self.root.destroy()


def main():
    root = tk.Tk()
    EtiquetasPrintersApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
