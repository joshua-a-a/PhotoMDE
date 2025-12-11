from __future__ import annotations

import os
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from PIL import Image, ImageTk

from .extraction import MetadataExtractionService


class PhotoMDEApp:
    def __init__(self) -> None:
        self.root = tk.Tk()
        self.root.title("PhotoMDE")
        self.root.geometry("750x950")
        self.root.minsize(740, 600)

        self.root.lift()
        self.root.attributes("-topmost", True)
        self.root.focus_force()
        self.root.after_idle(self.root.attributes, "-topmost", False)

        self.is_dark_mode = self.detect_dark_mode()
        self.setup_colors()

        self.root.configure(bg=self.colors["bg"])

        self.folder_path: str | None = None
        self.process_btn_enabled = False

        self.extractor = MetadataExtractionService()
        self.splash_source = self.load_splash_image()
        self.splash_photo: tk.PhotoImage | None = None
        self.splash_label: tk.Label | None = None

        self.setup_ui()

    def detect_dark_mode(self) -> bool:
        if os.name == "nt":
            platform_key = "win32"
        else:
            platform_key = sys.platform

        if platform_key not in ["darwin", "win32"]:
            return False

        try:
            if platform_key == "darwin":
                import subprocess

                result = subprocess.run(
                    ["defaults", "read", "-g", "AppleInterfaceStyle"],
                    capture_output=True,
                    text=True,
                    timeout=0.3,
                )
                return "Dark" in result.stdout
            if platform_key == "win32":
                import winreg

                key = winreg.OpenKey(
                    winreg.HKEY_CURRENT_USER,
                    r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize",
                )
                value, _ = winreg.QueryValueEx(key, "AppsUseLightTheme")
                return value == 0
        except Exception:
            return False
        return False

    def setup_colors(self) -> None:
        if self.is_dark_mode:
            self.colors = {
                "bg": "#1e1e1e",
                "fg": "#e0e0e0",
                "header_bg": "#0a121e",
                "header_fg": "#ffffff",
                "button_bg": "#007acc",
                "button_fg": "#ffffff",
                "button_process_bg": "#d63031",
                "input_bg": "#3c3c3c",
                "input_fg": "#e0e0e0",
                "text_bg": "#252526",
                "text_fg": "#cccccc",
                "accent": "#1e90ff",
            }
        else:
            self.colors = {
                "bg": "#ffffff",
                "fg": "#000000",
                "header_bg": "#0a121e",
                "header_fg": "#ffffff",
                "button_bg": "#007acc",
                "button_fg": "#ffffff",
                "button_process_bg": "#d63031",
                "input_bg": "#f0f0f0",
                "input_fg": "#000000",
                "text_bg": "#f8f8f8",
                "text_fg": "#000000",
                "accent": "#005a9e",
            }

    def setup_ui(self) -> None:
        header_frame = tk.Frame(self.root, bg=self.colors["header_bg"], height=360)
        header_frame.pack(fill="x", pady=(0, 20))
        header_frame.pack_propagate(False)
        self.header_frame = header_frame

        hero_container = tk.Frame(header_frame, bg=self.colors["header_bg"])
        hero_container.pack(expand=True, fill="both", padx=20, pady=20)
        self.hero_container = hero_container

        if self.splash_source:
            self.splash_label = tk.Label(
                hero_container,
                bg=self.colors["header_bg"],
                borderwidth=0,
            )
            self.splash_label.pack(expand=True, fill="both")
            hero_container.bind("<Configure>", self.on_header_resize, add=True)
            self.root.after(150, self.initial_splash_render)

        main_frame = tk.Frame(self.root, bg=self.colors["bg"])
        main_frame.pack(fill="both", expand=True, padx=30, pady=20)

        folder_frame = tk.Frame(main_frame, bg=self.colors["bg"])
        folder_frame.pack(fill="x", pady=(0, 20))

        tk.Label(
            folder_frame,
            text="1. Select the folder itself containing images:",
            font=("Arial", 14, "bold"),
            bg=self.colors["bg"],
            fg=self.colors["fg"],
        ).pack(anchor="w")

        select_frame = tk.Frame(folder_frame, bg=self.colors["bg"])
        select_frame.pack(fill="x", pady=(10, 0))

        self.folder_label = tk.Label(
            select_frame,
            text="No folder selected",
            bg=self.colors["input_bg"],
            fg=self.colors["input_fg"],
            relief="solid",
            borderwidth=1,
            anchor="w",
            font=("Arial", 11),
            height=2,
            justify="left",
            wraplength=600,
        )
        self.folder_label.pack(side="left", fill="x", expand=True, padx=(0, 15))

        self.browse_btn = tk.Label(
            select_frame,
            text="Browse Folder",
            bg="#007acc",
            fg="#ffffff",
            font=("Arial", 11, "bold"),
            width=15,
            height=2,
            relief="raised",
            bd=2,
            cursor="hand2",
        )
        self.browse_btn.pack(side="right")
        self.browse_btn.bind("<Button-1>", lambda event: self.select_folder())
        self.browse_btn.bind(
            "<Enter>", lambda event: self.browse_btn.config(bg="#1e90ff")
        )
        self.browse_btn.bind(
            "<Leave>", lambda event: self.browse_btn.config(bg="#007acc")
        )

        process_frame = tk.Frame(main_frame, bg=self.colors["bg"])
        process_frame.pack(fill="x", pady=(0, 20))

        tk.Label(
            process_frame,
            text="2. Extract data from selected files:",
            font=("Arial", 14, "bold"),
            bg=self.colors["bg"],
            fg=self.colors["fg"],
        ).pack(anchor="w")

        self.process_btn = tk.Label(
            process_frame,
            text="Start Extraction",
            bg="#888888",
            fg="#cccccc",
            font=("Arial", 14, "bold"),
            height=2,
            relief="raised",
            bd=2,
        )
        self.process_btn.pack(pady=(10, 0), fill="x")

        def enable_process_btn() -> None:
            self.process_btn.config(bg="#d63031", fg="#ffffff", cursor="hand2")
            self.process_btn.bind(
                "<Button-1>",
                lambda event: self.process_images()
                if self.process_btn_enabled
                else None,
            )
            self.process_btn.bind(
                "<Enter>",
                lambda event: self.process_btn.config(bg="#e74c3c")
                if self.process_btn_enabled
                else None,
            )
            self.process_btn.bind(
                "<Leave>",
                lambda event: self.process_btn.config(bg="#d63031")
                if self.process_btn_enabled
                else None,
            )
            self.process_btn_enabled = True

        self.enable_process_btn = enable_process_btn

        style = ttk.Style()
        if self.is_dark_mode:
            style.theme_use("alt")
            style.configure(
                "TProgressbar",
                background=self.colors["accent"],
                troughcolor=self.colors["input_bg"],
                bordercolor=self.colors["bg"],
                lightcolor=self.colors["accent"],
                darkcolor=self.colors["accent"],
            )

        self.progress = ttk.Progressbar(main_frame, mode="indeterminate")
        self.progress.pack(fill="x", pady=(0, 20))

        results_frame = tk.Frame(main_frame, bg=self.colors["bg"])
        results_frame.pack(fill="both", expand=True)

        tk.Label(
            results_frame,
            text="3.  Processing Results:",
            font=("Arial", 14, "bold"),
            bg=self.colors["bg"],
            fg=self.colors["fg"],
        ).pack(anchor="w")

        text_container = tk.Frame(results_frame, bg=self.colors["bg"])
        text_container.pack(fill="both", expand=True, pady=(10, 0))

        self.results_text = tk.Text(
            text_container,
            height=18,
            font=("Consolas", 9),
            bg=self.colors["text_bg"],
            fg=self.colors["text_fg"],
            relief="sunken",
            bd=2,
            insertbackground=self.colors["fg"],
        )
        self.results_text.pack(side="left", fill="both", expand=True)

    def resolve_resource(self, *parts: str) -> Path | None:
        candidate_roots: list[Path] = []

        bundle_root_value = getattr(sys, "_MEIPASS", None)
        if bundle_root_value:
            candidate_roots.append(Path(bundle_root_value))

        executable_path = Path(sys.argv[0]).resolve()
        candidate_roots.append(executable_path.parent)
        candidate_roots.append(executable_path.parent.parent / "Resources")

        module_root = Path(__file__).resolve().parent
        candidate_roots.extend([module_root, module_root.parent, Path.cwd()])

        for root in candidate_roots:
            candidate = root.joinpath(*parts)
            if candidate.exists():
                return candidate
        return None

    @staticmethod
    def hex_to_rgb(value: str) -> tuple[int, int, int]:
        hex_value = value.lstrip("#")
        if len(hex_value) == 6:
            r = int(hex_value[0:2], 16)
            g = int(hex_value[2:4], 16)
            b = int(hex_value[4:6], 16)
            return (r, g, b)
        return (0, 0, 0)

    def load_splash_image(self) -> Image.Image | None:
        image_path = self.resolve_resource("splash.png")
        if not image_path:
            return None
        try:
            return Image.open(image_path).convert("RGBA")
        except Exception:
            return None

    def initial_splash_render(self) -> None:
        if not getattr(self, "hero_container", None) or not self.splash_source:
            return
        width = self.hero_container.winfo_width()
        height = self.hero_container.winfo_height()
        self.refresh_splash_image(width, height)

    def on_header_resize(self, event: tk.Event[tk.Misc]) -> None:  # type: ignore[name-defined]
        if not self.splash_source:
            return
        self.refresh_splash_image(event.width, event.height)

    def refresh_splash_image(self, width: int, height: int) -> None:
        if not self.splash_source or not self.splash_label:
            return
        usable_width = max(100, width)
        usable_height = max(100, height)

        scale = min(
            usable_width / self.splash_source.width,
            usable_height / self.splash_source.height,
        )
        scaled_width = max(1, int(self.splash_source.width * scale))
        scaled_height = max(1, int(self.splash_source.height * scale))

        resized = self.splash_source.resize(
            (scaled_width, scaled_height), Image.LANCZOS
        )

        canvas = Image.new(
            "RGBA",
            (int(usable_width), int(usable_height)),
            self.hex_to_rgb(self.colors["header_bg"]) + (255,),
        )
        offset_x = (canvas.width - scaled_width) // 2
        offset_y = (canvas.height - scaled_height) // 2
        canvas.paste(resized, (offset_x, offset_y), resized)

        self.splash_photo = ImageTk.PhotoImage(canvas)
        self.splash_label.configure(image=self.splash_photo)

    def log(self, message: str) -> None:
        self.results_text.insert(tk.END, message + "\n")
        self.results_text.see(tk.END)
        self.root.update()

    def select_folder(self) -> None:
        folder_path = filedialog.askdirectory(
            title="Select folder containing publisher images"
        )
        if folder_path:
            self.folder_path = folder_path
            folder_name = os.path.basename(folder_path)
            self.folder_label.config(text=f"✅ Selected: {folder_name}\n{folder_path}")
            self.enable_process_btn()
            self.log(f"Publisher folder selected: {folder_name}")

    def process_images_worker(self) -> None:
        try:
            self.progress.start()

            self.extractor.check_libraries()

            folder_path = Path(self.folder_path or "")

            image_files = [
                file_path
                for file_path in folder_path.rglob("*")
                if file_path.is_file()
                and file_path.suffix.lower() in self.extractor.SUPPORTED_EXTENSIONS
            ]

            if not image_files:
                self.log("No supported files found!")
                return

            self.log("=" * 90)
            self.log("METADATA EXTRACTION")
            self.log("=" * 90)
            self.log(f"Found {len(image_files)} files to process with advanced methods")
            self.log("")

            all_metadata = []
            extraction_stats: dict[str, int] = {}

            for index, file_path in enumerate(image_files, 1):
                self.log(f"Processing {index:3d}/{len(image_files)}: {file_path.name}")

                metadata = self.extractor.extract_enhanced_metadata(file_path)
                all_metadata.append(metadata)

                method = metadata.get("_extraction_log", "Unknown")
                extraction_stats[method] = extraction_stats.get(method, 0) + 1

                dpi = metadata.get("Original DPI", "Unknown")
                color = metadata.get("Color Model", "Unknown")
                size = metadata.get("Image Size", "Unknown")

                if method != "Basic file info only":
                    self.log(f"  Size: {size}")
                    self.log(f"     DPI: {dpi}, Color: {color}")
                else:
                    self.log("  Only basic info extracted")

                self.log("")

            self.log("=" * 90)
            self.log("EXTRACTION SUMMARY")
            for method, count in extraction_stats.items():
                self.log(f"• {method}: {count} files")
            self.log("=" * 90)

            self.create_enhanced_excel(all_metadata, extraction_stats)

        except Exception as exc:
            self.log(f"Critical error: {str(exc)}")
        finally:
            self.progress.stop()
            self.enable_process_btn()

    def create_enhanced_excel(
        self, metadata_list: list[dict[str, object]], stats: dict[str, int]
    ) -> None:
        import pandas as pd

        try:
            df = pd.DataFrame(metadata_list)

            final_columns = [col for col in df.columns if not col.startswith("_")]
            final_df = df[final_columns].copy()

            def check_dimensions(dim_str: object) -> bool:
                if pd.isna(dim_str) or dim_str in [
                    "Cannot calculate",
                    "Scalable to any size",
                ]:
                    return False
                try:
                    parts = str(dim_str).split("x")
                    if len(parts) == 2:
                        width = float(parts[0].strip())
                        height = float(parts[1].strip().replace("cm", "").strip())
                        return width < 10 or height < 10
                except Exception:
                    pass
                return False

            final_df["Under_10cm"] = final_df["Dimensions at 300 DPI"].apply(
                check_dimensions
            )

            output_file = filedialog.asksaveasfilename(
                defaultextension=".xlsx",
                filetypes=[("Excel files", "*.xlsx")],
                title="Save as Excel file",
                initialfile="extracted_metadata.xlsx",
            )

            if output_file:
                with pd.ExcelWriter(output_file, engine="openpyxl") as writer:
                    final_df.to_excel(
                        writer, sheet_name="Extracted_Metadata", index=False
                    )

                    worksheet = writer.sheets["Extracted_Metadata"]

                    from openpyxl.styles import Font, PatternFill

                    dim_col_idx = None
                    under_10_col_idx = None
                    for idx, col in enumerate(final_df.columns, start=1):
                        if col == "Dimensions at 300 DPI":
                            dim_col_idx = idx
                        if col == "Under_10cm":
                            under_10_col_idx = idx

                        red_font = Font(color="FF0000", bold=True)
                        yellow_fill = PatternFill(
                            start_color="FFFF00", end_color="FFFF00", fill_type="solid"
                        )

                        for row_idx in range(2, len(final_df) + 2):
                            if under_10_col_idx:
                                cell_value = worksheet.cell(
                                    row=row_idx, column=under_10_col_idx
                                ).value
                                if cell_value:
                                    if dim_col_idx:
                                        worksheet.cell(
                                            row=row_idx, column=dim_col_idx
                                        ).font = red_font
                                        worksheet.cell(
                                            row=row_idx, column=dim_col_idx
                                        ).fill = yellow_fill

                    for column in worksheet.columns:
                        max_length = 0
                        column_letter = column[0].column_letter
                        for cell in column:
                            try:
                                cell_length = len(str(cell.value))
                                if cell_length > max_length:
                                    max_length = cell_length
                            except Exception:
                                pass
                        adjusted_width = min(max_length + 3, 80)
                        worksheet.column_dimensions[
                            column_letter
                        ].width = adjusted_width

                flagged_count = final_df["Under_10cm"].sum()

                self.log("")
                self.log("EXTRACTION COMPLETE!")
                self.log(f"Saved as: {os.path.basename(output_file)}")
                self.log(f"{len(df)} files processed")

                if flagged_count > 0:
                    self.log(
                        f"{flagged_count} images have a smaller than 10cm width and/or height while at 300 DPI"
                    )

                extraction_logs = (
                    df["_extraction_log"].value_counts()
                    if "_extraction_log" in df.columns
                    else {}
                )

                self.log("")
                self.log("EXTRACTION METHODS USED:")
                for method, count in extraction_logs.items():
                    self.log(f"• {method}: {count} files")

                advanced_methods = sum(
                    count
                    for method, count in extraction_logs.items()
                    if "Basic file info only" not in method
                )
                basic_only = extraction_logs.get("Basic file info only", 0)

                self.log("")
                self.log("EXTRACTION SUCCESS RATE:")
                if len(df) > 0:
                    self.log(
                        f"Extracted: {advanced_methods} files ({(advanced_methods / len(df) * 100):.1f}%)"
                    )
                    self.log(
                        f"Basic info only: {basic_only} files ({(basic_only / len(df) * 100):.1f}%)"
                    )
                else:
                    self.log("No files processed")

                dims_calculated = len(
                    [
                        row
                        for row in metadata_list
                        if "Dimensions at 300 DPI" in row
                        and not str(row["Dimensions at 300 DPI"]).startswith("Cannot")
                        and not str(row["Dimensions at 300 DPI"]).startswith("Scalable")
                    ]
                )

                if dims_calculated > 0:
                    self.log(f"Dimensions calculated: {dims_calculated} files")

                success_rate = (advanced_methods / len(df)) * 100 if len(df) else 0
                if success_rate >= 80:
                    message = f"{success_rate:.1f}% success rate with advanced extraction methods!"
                elif success_rate >= 60:
                    message = f"{success_rate:.1f}% success rate. Consider installing additional libraries for better results."
                else:
                    message = f"{success_rate:.1f}% success rate. These files may need specialized tools or have compatibility issues."

                self.log(message)

                messagebox.showinfo(
                    "Extraction Complete!",
                    (
                        f"{len(df)} files processed\n"
                        f"Advanced extraction: {advanced_methods} files ({success_rate:.1f}%)\n"
                        f"Dimensions calculated: {dims_calculated} files\n"
                        f"Basic info only: {basic_only} files\n"
                        f"Images under 10cm (width OR height): {flagged_count}\n\n"
                        f"Excel saved successfully\n"
                        f"{os.path.basename(output_file)}"
                    ),
                )

        except Exception as exc:
            self.log(f"Error saving Excel: {str(exc)}")
            messagebox.showerror("Error", f"Failed to save Excel file: {str(exc)}")

    def process_images(self) -> None:
        if not self.folder_path:
            messagebox.showwarning("No Folder", "Please select a folder first")
            return

        if not self.process_btn_enabled:
            return

        self.extractor.check_libraries()

        self.process_btn.config(bg="#888888", fg="#cccccc", cursor="")
        self.process_btn.unbind("<Button-1>")
        self.process_btn.unbind("<Enter>")
        self.process_btn.unbind("<Leave>")
        self.process_btn_enabled = False

        self.results_text.delete(1.0, tk.END)

        self.log("PhotoMDE Starting...")
        self.log("Available extraction libraries:")
        self.log("  Pillow (PIL) - Standard image processing")
        if self.extractor.has_exifread:
            self.log("  exifread - Advanced EXIF extraction")
        else:
            self.log(
                "  exifread - Not installed (pip install exifread for better JPEG/TIFF support)"
            )
        if self.extractor.has_imageio:
            self.log("  imageio - Alternative image reader")
        else:
            self.log(
                "  imageio - Not installed (pip install imageio for additional format support)"
            )

        if sys.platform == "darwin":
            self.log("  macOS mdls - System metadata extraction")
        else:
            self.log("  macOS mdls - Only available on macOS")

        self.log("")
        self.log("Starting extraction...")
        self.log("")

        thread = threading.Thread(target=self.process_images_worker)
        thread.daemon = True
        thread.start()

    def run(self) -> None:
        self.log("PhotoMDE Ready")
        self.log("Select your image folder to begin...")
        self.log("=" * 80)
        self.root.mainloop()


def run_app() -> None:
    app = PhotoMDEApp()
    app.run()
