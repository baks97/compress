import sys
import subprocess
import importlib

def ensure_package(pkg, pip_name=None):
    try:
        importlib.import_module(pkg)
    except ImportError:
        subprocess.check_call([
            sys.executable, "-m", "pip", "install", pip_name or pkg
        ])

# обязательные зависимости
ensure_package("PIL", "pillow")
ensure_package("pikepdf")
ensure_package("PyQt6")

import sys
import subprocess
import threading
from pathlib import Path
from PIL import Image, ExifTags
from PyQt6 import QtWidgets, QtGui, QtCore

# Расширения
IMAGE_EXT = [".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tiff"]
VIDEO_EXT = [".mp4", ".mkv", ".avi", ".mov", ".flv", ".wmv"]
PDF_EXT = [".pdf"]

# Путь к ffmpeg
FFMPEG_PATH = Path(r"C:\ffmpeg\bin\ffmpeg.exe")


class NumericTableItem(QtWidgets.QTableWidgetItem):
    def __init__(self, value, text=None):
        super().__init__(text if text else str(value))
        self.value = value

    def __lt__(self, other):
        if isinstance(other, NumericTableItem):
            return self.value < other.value
        return super().__lt__(other)
        

class SmartCompressor(QtWidgets.QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Smart Фото и Видео Сжатие")
        self.resize(1000, 600)

        self.folder = None
        self.all_files = []
        self.filtered_files = []
        self.current_mode = "Фото"

        self._setup_ui()
        self._apply_dark_theme()
        self.stats = []


    def _setup_ui(self):
        central = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(central)
        self.setCentralWidget(central)

        # Верхняя панель
        top_layout = QtWidgets.QHBoxLayout()
        layout.addLayout(top_layout)

        self.btn_select = QtWidgets.QPushButton("Выбрать папку")
        self.btn_select.clicked.connect(self.select_folder)
        top_layout.addWidget(self.btn_select)

        self.lbl_folder = QtWidgets.QLabel("Папка не выбрана")
        top_layout.addWidget(self.lbl_folder)

        # Кнопки выбора формата
        self.btn_photo = QtWidgets.QPushButton("Фото")
        self.btn_photo.setCheckable(True)
        self.btn_photo.setChecked(True)
        self.btn_photo.clicked.connect(self.select_photo_mode)
        top_layout.addWidget(self.btn_photo)

        self.btn_video = QtWidgets.QPushButton("Видео")
        self.btn_video.setCheckable(True)
        self.btn_video.clicked.connect(self.select_video_mode)
        top_layout.addWidget(self.btn_video)
        
        self.cb_images = QtWidgets.QCheckBox("Фото")
        self.cb_images.setChecked(True)

        self.cb_videos = QtWidgets.QCheckBox("Видео")
        self.cb_videos.setChecked(True)

        self.cb_pdfs = QtWidgets.QCheckBox("PDF")
        self.cb_pdfs.setChecked(True)

        top_layout.addWidget(self.cb_images)
        top_layout.addWidget(self.cb_videos)
        top_layout.addWidget(self.cb_pdfs)

        self.cb_images.stateChanged.connect(self.filter_files)
        self.cb_videos.stateChanged.connect(self.filter_files)
        self.cb_pdfs.stateChanged.connect(self.filter_files)


        self.cb_delete_originals = QtWidgets.QCheckBox("Удалять оригиналы после сжатия")
        self.cb_delete_originals.setChecked(False)
        top_layout.addWidget(self.cb_delete_originals)

        
        
        # В _setup_ui после кнопок Фото/Видео:

        speed_layout = QtWidgets.QVBoxLayout()  # создаём layout для слайдера
        top_layout.addLayout(speed_layout)       # добавляем в верхний layout


        self.slider_label = QtWidgets.QLabel("Качество сжатия")
        self.slider_label.setAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)
        self.slider_label.setFixedWidth(150)  # компактнее
        speed_layout.addWidget(self.slider_label)

        self.slider_speed = QtWidgets.QSlider(QtCore.Qt.Orientation.Horizontal)
        self.slider_speed.setMinimum(0)
        self.slider_speed.setMaximum(2)
        self.slider_speed.setTickPosition(QtWidgets.QSlider.TickPosition.TicksBelow)
        self.slider_speed.setTickInterval(1)
        self.slider_speed.setToolTip("0: Быстро, 1: Оптимально, 2: Медленно")
        self.slider_speed.setValue(1)
        self.slider_speed.setFixedWidth(150)  # компактнее
        self.slider_speed.valueChanged.connect(self.slider_changed)
        speed_layout.addWidget(self.slider_speed)


        
        
        self.file_table = QtWidgets.QTableWidget()
        self.file_table.setColumnCount(5)
        self.file_table.setHorizontalHeaderLabels(["Имя файла", "Формат", "Размер", "Дата изменения", "Дата съемки"])
        self.file_table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectionBehavior.SelectRows)
        self.file_table.setSelectionMode(QtWidgets.QAbstractItemView.SelectionMode.ExtendedSelection)
        self.file_table.horizontalHeader().setStretchLastSection(True)
        layout.addWidget(self.file_table)

        # Горизонтальный заголовок
        hh = self.file_table.horizontalHeader()
        hh.setSortIndicatorShown(True)
        hh.setSectionsClickable(True)
        hh.setStyleSheet("""
            QHeaderView::section {
                background-color: #333333;
                color: #FFFFFF;
                padding: 4px;
                border: 1px solid #555555;
            }
        """)

        # Вертикальный заголовок (номера строк)
        vh = self.file_table.verticalHeader()
        vh.setStyleSheet("""
            QHeaderView::section {
                background-color: #333333;
                color: #FFFFFF;
                padding: 4px;
                border: 1px solid #555555;
            }
        """)


        # Сортировка и стиль заголовков
        self.file_table.setSortingEnabled(True)
        header = self.file_table.horizontalHeader()
        header.setSortIndicatorShown(True)
        header.setSectionsClickable(True)
        header.setStyleSheet("""
            QHeaderView::section {
                background-color: #333333;
                color: #FFFFFF;
                padding: 4px;
                border: 1px solid #555555;
            }
        """)


        # Чекбокс WebP
        self.checkbox_webp = QtWidgets.QCheckBox("Конвертировать фото в WebP")
        self.checkbox_webp.setChecked(True)
        top_layout.addWidget(self.checkbox_webp)

        # Кнопка старт
        self.btn_start = QtWidgets.QPushButton("Сжать выбранные файлы")
        self.btn_start.clicked.connect(self.start_process)
        self.btn_start.setEnabled(False)
        layout.addWidget(self.btn_start)

        # Прогресс бар
        self.progress = QtWidgets.QProgressBar()
        self.progress.setValue(0)
        layout.addWidget(self.progress)

        # Лог
        self.log = QtWidgets.QTextEdit()
        self.log.setReadOnly(True)
        self.log.setFixedHeight(200)
        layout.addWidget(self.log)

    def _apply_dark_theme(self):
        self.setStyleSheet("""
            QWidget { background-color: #232323; color: #EEEEEE; font-size: 14px; }
            QPushButton { background-color: #444; border-radius: 6px; padding: 6px; }
            QPushButton:hover { background-color: #555; }
            QPushButton:checked { background-color: #666; }
            QTextEdit { background-color: #111; border: 1px solid #555; }
            QTableWidget { background-color: #111; border: 1px solid #555; }
            QProgressBar { background-color: #111; border: 1px solid #555; text-align: center; }
            QCheckBox { padding: 2px; }
        """)
        
    def slider_changed(self, value):
        if self.current_mode == "Фото":
            descriptions = ["Минимальное сжатие", "Среднее", "Максимальное"]  # можно WebP quality тут
            self.slider_label.setText(f"WebP: {descriptions[value]}")
        else:
            descriptions = [
                "Быстрое: scale 1280, CRF 30",
                "Оптимальное: CRF 28",
                "Медленное: CRF 24, slow, без изменения размера"
            ]
            self.slider_label.setText(descriptions[value])
        self.log_write(f"[Инфо] Выбран режим: {self.slider_label.text()}")


    # ====================== Методы выбора формата ======================

    def select_photo_mode(self):
        self.current_mode = "Фото"
        self.btn_photo.setChecked(True)
        self.btn_video.setChecked(False)
        self.checkbox_webp.setEnabled(True)
        self.slider_speed.setEnabled(False)  # ползунок выключен для фото
        self.slider_label.setText("WebP качество")
        self.filter_files()

    def select_video_mode(self):
        self.current_mode = "Видео"
        self.btn_photo.setChecked(False)
        self.btn_video.setChecked(True)
        self.checkbox_webp.setEnabled(False)
        self.slider_speed.setEnabled(True)  # включаем для видео
        self.slider_changed(self.slider_speed.value())  # обновляем подпись
        self.filter_files()


    # ====================== Лог и прогресс ======================
    def log_write(self, text):
        QtCore.QMetaObject.invokeMethod(
            self.log,
            "append",
            QtCore.Qt.ConnectionType.QueuedConnection,
            QtCore.Q_ARG(str, text)
        )
        QtCore.QMetaObject.invokeMethod(
            self.log.verticalScrollBar(),
            "setValue",
            QtCore.Qt.ConnectionType.QueuedConnection,
            QtCore.Q_ARG(int, self.log.verticalScrollBar().maximum())
        )

    def update_progress(self, value):
        QtCore.QMetaObject.invokeMethod(
            self.progress,
            "setValue",
            QtCore.Qt.ConnectionType.QueuedConnection,
            QtCore.Q_ARG(int, value)
        )

    # ====================== Выбор папки ======================
    def select_folder(self):
        folder = QtWidgets.QFileDialog.getExistingDirectory(self, "Выберите папку")
        if not folder:
            return
        self.folder = Path(folder)
        self.lbl_folder.setText(str(self.folder))
        self.all_files = [
            f for f in self.folder.iterdir()
            if f.is_file() and f.suffix.lower() in IMAGE_EXT + VIDEO_EXT + PDF_EXT
        ]

        self.filter_files()
        self.btn_start.setEnabled(len(self.filtered_files) > 0)
        self.log_write(f"Папка выбрана: {self.folder} | Файлов всего: {len(self.all_files)}")

    # ====================== Фильтр файлов ======================
    def filter_files(self):
        self.file_table.setRowCount(0)
        if not self.folder:
            return

        exts = []
        if self.cb_images.isChecked():
            exts += IMAGE_EXT
        if self.cb_videos.isChecked():
            exts += VIDEO_EXT
        if self.cb_pdfs.isChecked():
            exts += PDF_EXT

        self.filtered_files = [
            f for f in self.all_files if f.suffix.lower() in exts
        ]

        for row, f in enumerate(self.filtered_files):
            self.file_table.insertRow(row)
            self.file_table.setItem(row, 0, QtWidgets.QTableWidgetItem(f.name))
            self.file_table.setItem(row, 1, QtWidgets.QTableWidgetItem(f.suffix[1:].upper()))

            size_bytes = f.stat().st_size
            self.file_table.setItem(
                row, 2,
                NumericTableItem(size_bytes, f"{size_bytes/1024:.1f} KB")
            )

            mod_time = QtCore.QDateTime.fromSecsSinceEpoch(int(f.stat().st_mtime))
            self.file_table.setItem(row, 3, QtWidgets.QTableWidgetItem(
                mod_time.toString("yyyy-MM-dd HH:mm:ss")
            ))

            self.file_table.setItem(row, 4, QtWidgets.QTableWidgetItem("-"))

        self.btn_start.setEnabled(bool(self.filtered_files))


    # ====================== Фото ======================
    def compress_image(self, path: Path, out_dir: Path):
        try:
            size_before = path.stat().st_size
            img = Image.open(path)
            if self.checkbox_webp.isChecked():
                out_path = out_dir / f"{path.stem}.webp"
                img.save(out_path, "WEBP", quality=90, method=6)
            else:
                out_path = out_dir / path.name
                ext = path.suffix.lower()
                if ext in [".jpg", ".jpeg"]:
                    img.save(out_path, optimize=True, quality=90)
                elif ext == ".png":
                    img.save(out_path, optimize=True)
                elif ext == ".webp":
                    img.save(out_path, "WEBP", quality=90)
                else:
                    img.save(out_path)
            size_after = out_path.stat().st_size
            self.log_write(f"[Фото] {path.name}: {size_before//1024} KB → {size_after//1024} KB")
        except Exception as e:
            self.log_write(f"[Ошибка фото] {path.name}: {e}")
        return size_before, size_after

    # ====================== Видео ======================
    def compress_video(self, path: Path, out_dir: Path):
        mode = self.slider_speed.value()  # 0, 1, 2
        out_path = out_dir / f"{path.stem}_h265.mp4"
        size_before = path.stat().st_size

        if mode == 2:  # Медленно
            cmd = [
                str(FFMPEG_PATH), "-y", "-i", str(path),
                "-c:v", "libx265", "-crf", "24", "-preset", "slow",
                "-c:a", "aac", "-b:a", "160k",
                str(out_path)
            ]
        elif mode == 0:  # Быстро
            cmd = [
                str(FFMPEG_PATH), "-y", "-i", str(path),
                "-c:v", "libx265", "-crf", "30", "-preset", "superfast",
                "-vf", "scale=1280:-2",
                "-c:a", "aac", "-b:a", "128k",
                str(out_path)
            ]
        else:  # Оптимально
            cmd = [
                str(FFMPEG_PATH), "-y", "-i", str(path),
                "-c:v", "libx265", "-crf", "28", "-preset", "medium",
                "-c:a", "aac", "-b:a", "160k",
                str(out_path)
            ]

        try:
            subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            size_after = out_path.stat().st_size
            self.log_write(f"[Видео] {path.name}: {size_before//1024} KB → {size_after//1024} KB")
        except Exception as e:
            self.log_write(f"[Ошибка видео] {path.name}: {e}")
        return size_before, size_after


    def compress_pdf(self, path: Path, out_dir: Path):
        size_before = path.stat().st_size
        out_path = out_dir / path.name

        # 1️⃣ Пытаемся через pikepdf (без падений)
        try:
            import pikepdf
            with pikepdf.open(path) as pdf:
                pdf.save(out_path, optimize_streams=True)
            size_after = out_path.stat().st_size
            return size_before, size_after
        except Exception:
            pass

        # 2️⃣ FALLBACK — Ghostscript
        try:
            cmd = [
                str(GS_PATH),
                "-sDEVICE=pdfwrite",
                "-dCompatibilityLevel=1.4",
                "-dPDFSETTINGS=/ebook",  # /screen ещё сильнее
                "-dNOPAUSE",
                "-dQUIET",
                "-dBATCH",
                f"-sOutputFile={out_path}",
                str(path)
            ]
            subprocess.run(cmd, check=True)
            size_after = out_path.stat().st_size
            return size_before, size_after

        except Exception as e:
            self.log_write(f"[Ошибка PDF] {path.name}: {e}")
            return None, None




    # ====================== Поток обработки ======================
    def process_files(self):
        selected_files = [
            self.filtered_files[item.row()]
            for item in self.file_table.selectionModel().selectedRows()
        ]

        if not selected_files:
            self.log_write("Нет выбранных файлов!")
            return

        out_dir = self.folder / "compressed"
        out_dir.mkdir(exist_ok=True)

        self.stats.clear()
        total = len(selected_files)

        for i, f in enumerate(selected_files, start=1):
            before = after = None

            if f.suffix.lower() in IMAGE_EXT:
                before, after = self.compress_image(f, out_dir)
            elif f.suffix.lower() in VIDEO_EXT:
                before, after = self.compress_video(f, out_dir)
            elif f.suffix.lower() in PDF_EXT:
                before, after = self.compress_pdf(f, out_dir)

            if before and after:
                self.stats.append((f.name, before, after))


            # ---------- удаление оригиналов ----------
            if self.cb_delete_originals.isChecked() and after is not None:
                output_exists = False

                if f.suffix.lower() in IMAGE_EXT:
                    output_exists = (
                        (out_dir / f.name).exists() or
                        (out_dir / f"{f.stem}.webp").exists()
                    )
                elif f.suffix.lower() in VIDEO_EXT:
                    output_exists = (out_dir / f"{f.stem}_h265.mp4").exists()
                elif f.suffix.lower() in PDF_EXT:
                    output_exists = (out_dir / f.name).exists()

                if output_exists:
                    try:
                        f.unlink()
                        self.log_write(f"[Удалено] {f.name}")
                    except Exception as e:
                        self.log_write(f"[Ошибка удаления] {f.name}: {e}")




                try:
                    f.unlink()
                    self.log_write(f"[Удалено] {f.name}")
                except Exception as e:
                    self.log_write(f"[Ошибка удаления] {f.name}: {e}")

            self.update_progress(int(i / total * 100))

        self.log_write("\n=== Итоги сжатия ===\n")

        header = f"{'Имя файла':30} | {'Было KB':>9} | {'Стало KB':>9} | {'Δ %':>6}"
        self.log_write(header)
        self.log_write("-" * len(header))

        total_before = total_after = 0

        for name, b, a in self.stats:
            total_before += b
            total_after += a
            saved = 0 if b == 0 else 100 - int(a * 100 / b)

            self.log_write(
                f"{name[:30]:30} | {b//1024:9} | {a//1024:9} | -{saved:>4}%"
            )

        self.log_write("-" * len(header))

        if total_before:
            total_saved = 100 - int(total_after * 100 / total_before)
            self.log_write(
                f"{'ИТОГО':30} | {total_before//1024:9} | {total_after//1024:9} | -{total_saved:>4}%"
            )



    def start_process(self):
        self.progress.setValue(0)
        t = threading.Thread(target=self.process_files, daemon=True)
        t.start()
        self.log_write("Обработка запущена...")


if __name__ == "__main__":
    app = QtWidgets.QApplication(sys.argv)
    win = SmartCompressor()
    win.show()
    sys.exit(app.exec())
