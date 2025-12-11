from __future__ import annotations

import os
import subprocess
import sys
import warnings
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Dict, List, Optional
import numbers


class MetadataExtractionService:
    RAW_EXTENSIONS = {
        ".cr2",
        ".nef",
        ".arw",
        ".dng",
        ".raf",
        ".rw2",
        ".orf",
    }

    VECTOR_EXTENSIONS = {".eps", ".ai", ".svg"}
    PDF_EXTENSIONS = {".pdf"}

    SUPPORTED_EXTENSIONS = {
        ".jpg",
        ".jpeg",
        ".png",
        ".tiff",
        ".tif",
        ".bmp",
        ".gif",
        ".webp",
        ".psd",
        *VECTOR_EXTENSIONS,
        *RAW_EXTENSIONS,
        *PDF_EXTENSIONS,
    }

    def __init__(self) -> None:
        self._libs_checked = False
        self.has_exifread = False
        self.has_imageio = False
        self.has_rawpy = False
        self.has_pypdf = False

    def check_libraries(self) -> None:
        if self._libs_checked:
            return

        try:
            import exifread  # noqa: F401

            self.has_exifread = True
        except ImportError:
            self.has_exifread = False

        try:
            import imageio  # noqa: F401

            self.has_imageio = True
        except ImportError:
            self.has_imageio = False

        try:
            import rawpy  # noqa: F401

            self.has_rawpy = True
        except ImportError:
            self.has_rawpy = False

        try:
            from pypdf import PdfReader  # noqa: F401

            self.has_pypdf = True
        except ImportError:
            self.has_pypdf = False

        self._libs_checked = True

    def extract_enhanced_metadata(self, image_path: Path) -> Dict[str, object]:
        filename = os.path.basename(image_path)
        file_ext = os.path.splitext(filename)[1].lower()
        file_size_bytes = os.path.getsize(image_path)
        file_size_mb = file_size_bytes / (1024 * 1024)

        if file_ext in self.VECTOR_EXTENSIONS:
            if file_ext == ".svg":
                return self.handle_svg_file(image_path, filename, file_size_mb)
            return self.handle_vector_file(image_path, filename, file_size_mb)

        if file_ext == ".psd":
            return self.handle_psd_file(image_path, filename, file_size_mb)

        if file_ext in self.PDF_EXTENSIONS:
            return self.handle_pdf_file(image_path, filename, file_size_mb)

        if file_ext in self.RAW_EXTENSIONS:
            return self.handle_raw_file(image_path, filename, file_size_mb)

        result: Dict[str, object] = {
            "File Name": filename,
            "Document Type": f"{file_ext.upper().replace('.', '')} image",
            "File Size": f"{file_size_mb:.1f} MB",
            "Image Size": "Unknown",
            "Original DPI": "Unknown",
            "Color Model": "Unknown",
            "Dimensions at 300 DPI": "Cannot calculate",
            "_extraction_log": "Failed",
        }

        exif_data = self.try_exifread_extraction(image_path)
        imageio_data = self.try_imageio_extraction(image_path)
        pillow_data = self.try_enhanced_pillow(image_path)
        system_data = self.try_system_extraction(image_path)

        self.combine_metadata(result, exif_data, imageio_data, pillow_data, system_data)

        return result

    @staticmethod
    def _coerce_number(value: object) -> Optional[float]:
        try:
            if value is None:
                return None
            if isinstance(value, numbers.Number):
                return float(value)
            # Some libraries return their own numeric wrappers (e.g., IFDRational)
            return float(value)  # type: ignore[arg-type]
        except Exception:
            return None

    def try_exifread_extraction(self, image_path: Path) -> Dict[str, object]:
        if not self.has_exifread:
            return {}

        import exifread

        try:
            with open(image_path, "rb") as file_obj:
                tags = exifread.process_file(file_obj, details=True)

            metadata: Dict[str, object] = {}

            x_res = tags.get("Image XResolution")
            y_res = tags.get("Image YResolution")
            res_unit = tags.get("Image ResolutionUnit")

            if x_res and y_res:
                try:
                    x_dpi = float(x_res.values[0])
                    y_dpi = float(y_res.values[0])

                    unit = "pixels/inch"
                    if res_unit and str(res_unit.values[0]) == "3":
                        x_dpi *= 2.54
                        y_dpi *= 2.54
                        unit = "pixels/inch (converted from cm)"

                    metadata["dpi_x"] = x_dpi
                    metadata["dpi_y"] = y_dpi
                    metadata["dpi_source"] = f"EXIF - {unit}"
                except Exception:
                    pass

            return metadata

        except Exception as exc:
            return {"exif_error": str(exc)}

    def try_imageio_extraction(self, image_path: Path) -> Dict[str, object]:
        if not self.has_imageio:
            return {}

        import imageio

        try:
            img_array = imageio.imread(image_path)

            if len(img_array.shape) == 3:
                height, width, channels = img_array.shape
                if channels == 3:
                    color_model = "RGB"
                elif channels == 4:
                    color_model = "RGBA"
                else:
                    color_model = f"{channels}-channel"
            elif len(img_array.shape) == 2:
                height, width = img_array.shape
                color_model = "Grayscale"
            else:
                return {"imageio_error": "Unusual image structure"}

            return {
                "width": width,
                "height": height,
                "color_model": color_model,
                "source": "imageio",
            }

        except Exception as exc:
            return {"imageio_error": str(exc)}

    def try_enhanced_pillow(self, image_path: Path) -> Dict[str, object]:
        from PIL import Image

        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")

                with Image.open(image_path) as img:
                    if img.mode in ["I", "I;16", "F"]:
                        img = img.convert("RGB")
                    elif img.mode == "P":
                        img = img.convert("RGB")

                    img.load()

                    data: Dict[str, object] = {
                        "width": img.size[0],
                        "height": img.size[1],
                        "mode": img.mode,
                        "format": img.format,
                    }

                    if "dpi" in img.info:
                        dpi_info = img.info["dpi"]
                        if isinstance(dpi_info, tuple):
                            data["dpi_x"], data["dpi_y"] = dpi_info
                        else:
                            data["dpi_x"] = data["dpi_y"] = dpi_info
                        data["dpi_source"] = "PIL metadata"

                    return data

        except Exception as exc:
            return {"pillow_error": str(exc)}

    def try_system_extraction(self, image_path: Path) -> Dict[str, object]:
        try:
            if sys.platform == "darwin":
                result = subprocess.run(
                    [
                        "mdls",
                        "-name",
                        "kMDItemPixelWidth",
                        "-name",
                        "kMDItemPixelHeight",
                        "-name",
                        "kMDItemResolutionWidthDPI",
                        "-name",
                        "kMDItemResolutionHeightDPI",
                        "-name",
                        "kMDItemColorSpace",
                        "-name",
                        "kMDItemBitsPerSample",
                        str(image_path),
                    ],
                    capture_output=True,
                    text=True,
                    timeout=15,
                )

                if result.returncode == 0:
                    lines = result.stdout.strip().split("\n")
                    data: Dict[str, object] = {"source": "macOS mdls"}

                    for line in lines:
                        if "kMDItemPixelWidth" in line and "=" in line:
                            try:
                                data["width"] = int(float(line.split("=")[1].strip()))
                            except Exception:
                                pass
                        elif "kMDItemPixelHeight" in line and "=" in line:
                            try:
                                data["height"] = int(float(line.split("=")[1].strip()))
                            except Exception:
                                pass
                        elif "kMDItemResolutionWidthDPI" in line and "=" in line:
                            dpi_str = line.split("=")[1].strip()
                            if dpi_str not in {"(null)", "0"}:
                                try:
                                    data["dpi_x"] = float(dpi_str)
                                except Exception:
                                    pass
                        elif "kMDItemResolutionHeightDPI" in line and "=" in line:
                            dpi_str = line.split("=")[1].strip()
                            if dpi_str not in {"(null)", "0"}:
                                try:
                                    data["dpi_y"] = float(dpi_str)
                                except Exception:
                                    pass
                        elif "kMDItemColorSpace" in line and "=" in line:
                            color_space = line.split("=")[1].strip().replace('"', "")
                            if color_space != "(null)":
                                data["color_space"] = color_space
                        elif "kMDItemBitsPerSample" in line and "=" in line:
                            bits_str = line.split("=")[1].strip()
                            if bits_str != "(null)" and "(" in bits_str:
                                try:
                                    bits_str = bits_str.replace("(", "").replace(
                                        ")", ""
                                    )
                                    bits = [int(x.strip()) for x in bits_str.split(",")]
                                    if len(bits) == 3 and all(b == 8 for b in bits):
                                        data["color_model"] = "RGB"
                                    elif len(bits) == 1 and bits[0] == 8:
                                        data["color_model"] = "Grayscale"
                                    elif len(bits) == 4:
                                        data["color_model"] = "RGBA"
                                except Exception:
                                    pass

                    return data

        except Exception:
            pass

        return {}

    def read_psd_resolution(self, image_path: Path) -> List[Optional[float]]:
        try:
            with open(image_path, "rb") as file_obj:
                signature = file_obj.read(4)
                if signature != b"8BPS":
                    return [None, None]

                _version = int.from_bytes(file_obj.read(2), "big")
                file_obj.read(6)

                _channels = int.from_bytes(file_obj.read(2), "big")
                _height = int.from_bytes(file_obj.read(4), "big")
                _width = int.from_bytes(file_obj.read(4), "big")
                _depth = int.from_bytes(file_obj.read(2), "big")
                _color_mode = int.from_bytes(file_obj.read(2), "big")

                color_mode_length = int.from_bytes(file_obj.read(4), "big")
                file_obj.read(color_mode_length)

                resources_length = int.from_bytes(file_obj.read(4), "big")
                resources_start = file_obj.tell()
                resources_end = resources_start + resources_length

                h_res = v_res = None

                while file_obj.tell() < resources_end:
                    sig = file_obj.read(4)
                    if sig != b"8BIM":
                        break

                    resource_id = int.from_bytes(file_obj.read(2), "big")

                    name_length = int.from_bytes(file_obj.read(1), "big")
                    if name_length > 0:
                        file_obj.read(name_length)
                    if (name_length + 1) % 2 != 0:
                        file_obj.read(1)

                    data_size = int.from_bytes(file_obj.read(4), "big")
                    data_start = file_obj.tell()

                    if resource_id == 0x03ED and data_size >= 16:
                        h_res_fixed = int.from_bytes(file_obj.read(4), "big")
                        h_res_unit = int.from_bytes(file_obj.read(2), "big")
                        _width_unit = int.from_bytes(file_obj.read(2), "big")

                        v_res_fixed = int.from_bytes(file_obj.read(4), "big")
                        v_res_unit = int.from_bytes(file_obj.read(2), "big")
                        _height_unit = int.from_bytes(file_obj.read(2), "big")

                        h_res = h_res_fixed / 65536.0
                        v_res = v_res_fixed / 65536.0

                        if h_res_unit == 2:
                            h_res *= 2.54
                        if v_res_unit == 2:
                            v_res *= 2.54

                        break

                    file_obj.seek(data_start + data_size)
                    if data_size % 2 != 0:
                        file_obj.read(1)

                return [h_res, v_res]

        except Exception:
            return [None, None]

    def handle_psd_file(
        self, image_path: Path, filename: str, file_size_mb: float
    ) -> Dict[str, object]:
        from PIL import Image

        result: Dict[str, object] = {
            "File Name": filename,
            "Document Type": "PSD image",
            "File Size": f"{file_size_mb:.1f} MB",
            "_extraction_log": "PSD processing",
        }

        system_data = self.try_system_extraction(image_path)
        psd_h_res, psd_v_res = self.read_psd_resolution(image_path)

        pillow_data: Dict[str, object] = {}
        try:
            with Image.open(image_path) as img:
                pillow_data["width"] = img.size[0]
                pillow_data["height"] = img.size[1]
                pillow_data["mode"] = img.mode

                if "dpi" in img.info:
                    dpi_info = img.info["dpi"]
                    if isinstance(dpi_info, tuple):
                        pillow_data["dpi_x"], pillow_data["dpi_y"] = dpi_info
                    else:
                        pillow_data["dpi_x"] = pillow_data["dpi_y"] = dpi_info
        except Exception:
            pass

        exif_data = self.try_exifread_extraction(image_path)

        width = height = None
        if "width" in system_data and "height" in system_data:
            width, height = system_data["width"], system_data["height"]
        elif "width" in pillow_data:
            width, height = pillow_data["width"], pillow_data["height"]

        result["Image Size"] = f"{width} x {height} pixels" if width else "Unknown"

        dpi_x = dpi_y = None
        dpi_source: Optional[str] = None

        if psd_h_res and psd_v_res and psd_h_res > 0:
            dpi_x, dpi_y = self._coerce_number(psd_h_res), self._coerce_number(psd_v_res)
            dpi_source = "PSD file structure"
        elif "dpi_x" in system_data and "dpi_y" in system_data:
            dpi_x, dpi_y = (
                self._coerce_number(system_data["dpi_x"]),
                self._coerce_number(system_data["dpi_y"]),
            )
            dpi_source = "macOS (Preview)"
        elif "dpi_x" in exif_data:
            dpi_x, dpi_y = (
                self._coerce_number(exif_data["dpi_x"]),
                self._coerce_number(exif_data["dpi_y"]),
            )
            dpi_source = "EXIF"
        elif "dpi_x" in pillow_data:
            dpi_x, dpi_y = (
                self._coerce_number(pillow_data["dpi_x"]),
                self._coerce_number(pillow_data["dpi_y"]),
            )
            dpi_source = "PSD metadata"

        if dpi_x and dpi_y and dpi_x > 0:
            result["Original DPI"] = f"{dpi_x:.0f} pixels/inch ({dpi_source})"
            if width and height:
                width_at_300 = (width / 300) * 2.54
                height_at_300 = (height / 300) * 2.54
                result["Dimensions at 300 DPI"] = (
                    f"{width_at_300:.1f} x {height_at_300:.1f} cm"
                )
        else:
            result["Original DPI"] = "72 pixels/inch (assumed - no DPI metadata found)"
            if width:
                width_at_300 = (width / 300) * 2.54
                height_at_300 = (height / 300) * 2.54
                result["Dimensions at 300 DPI"] = (
                    f"{width_at_300:.1f} x {height_at_300:.1f} cm"
                )

        if "color_model" in system_data:
            result["Color Model"] = system_data["color_model"]
        elif "mode" in pillow_data:
            mode_map = {"RGB": "RGB", "RGBA": "RGBA", "CMYK": "CMYK", "L": "Grayscale"}
            result["Color Model"] = mode_map.get(
                pillow_data["mode"], pillow_data["mode"]
            )
        else:
            result["Color Model"] = "Unknown"

        methods: List[str] = []
        if psd_h_res:
            methods.append("PSD parser")
        if system_data and "dpi_x" in system_data:
            methods.append("macOS")
        if exif_data and "dpi_x" in exif_data:
            methods.append("EXIF")
        if pillow_data:
            methods.append("Pillow")
        result["_extraction_log"] = (
            "PSD + " + " + ".join(methods) if methods else "PSD basic"
        )

        return result

    def handle_vector_file(
        self, image_path: Path, filename: str, file_size_mb: float
    ) -> Dict[str, object]:
        file_ext = os.path.splitext(filename)[1].upper().replace(".", "")

        result: Dict[str, object] = {
            "File Name": filename,
            "Document Type": f"{file_ext} vector document",
            "File Size": f"{file_size_mb:.1f} MB",
            "Image Size": "Vector (scalable)",
            "Color Model": "Vector graphics",
            "_extraction_log": "Vector file processing",
        }

        if file_ext in ["AI", "EPS"]:
            system_data = self.try_system_extraction(image_path)

            if "width" in system_data and "height" in system_data:
                width = system_data["width"]
                height = system_data["height"]
                result["Image Size"] = f"{width} x {height} pixels (from macOS)"

                if "dpi_x" in system_data and "dpi_y" in system_data:
                    dpi_x = system_data["dpi_x"]
                    dpi_y = system_data["dpi_y"]
                    if dpi_x > 0 and dpi_y > 0:
                        if dpi_x == dpi_y:
                            result["Original DPI"] = f"{dpi_x:.0f} pixels/inch (macOS)"
                        else:
                            result["Original DPI"] = (
                                f"{dpi_x:.0f} x {dpi_y:.0f} pixels/inch (macOS)"
                            )
                        result["Dimensions at 300 DPI"] = (
                            f"{(width / 300 * 2.54):.1f} x {(height / 300 * 2.54):.1f} cm"
                        )
                    else:
                        result["Original DPI"] = "Resolution independent"
                        result["Dimensions at 300 DPI"] = "Scalable to any size"
                else:
                    result["Original DPI"] = "Resolution independent"
                    result["Dimensions at 300 DPI"] = "Scalable to any size"

                result["_extraction_log"] = "Vector + macOS system data"
            else:
                result["Original DPI"] = "Resolution independent"
                result["Dimensions at 300 DPI"] = "Scalable to any size"
        else:
            result["Original DPI"] = "Resolution independent"
            result["Dimensions at 300 DPI"] = "Scalable to any size"

        return result

    @staticmethod
    def _parse_svg_length(value: Optional[str]) -> Optional[float]:
        if not value:
            return None

        cleaned = value.strip().lower()
        if not cleaned or cleaned.endswith("%"):
            return None

        units = {
            "cm": 96 / 2.54,
            "mm": 96 / 25.4,
            "in": 96.0,
            "pt": 96 / 72.0,
            "pc": 16.0,
            "px": 1.0,
        }

        for unit, factor in units.items():
            if cleaned.endswith(unit):
                try:
                    number = float(cleaned[: -len(unit)].strip())
                except ValueError:
                    return None
                return number * factor

        try:
            return float(cleaned)
        except ValueError:
            return None

    @staticmethod
    def _parse_viewbox(value: Optional[str]) -> Optional[List[float]]:
        if not value:
            return None

        try:
            parts = [float(x) for x in value.replace(",", " ").split() if x]
            if len(parts) == 4:
                return parts
        except Exception:
            return None

        return None

    def handle_svg_file(
        self, image_path: Path, filename: str, file_size_mb: float
    ) -> Dict[str, object]:
        result: Dict[str, object] = {
            "File Name": filename,
            "Document Type": "SVG vector document",
            "File Size": f"{file_size_mb:.1f} MB",
            "Image Size": "Vector (scalable)",
            "Color Model": "Vector graphics",
            "Original DPI": "Resolution independent",
            "Dimensions at 300 DPI": "Scalable to any size",
            "_extraction_log": "SVG parse",
        }

        try:
            tree = ET.parse(image_path)
            root = tree.getroot()
        except Exception as exc:
            result["_extraction_log"] = f"SVG parse error: {exc}"[:120]
            return result

        width_px = self._parse_svg_length(root.attrib.get("width"))
        height_px = self._parse_svg_length(root.attrib.get("height"))

        view_box = root.attrib.get("viewBox") or root.attrib.get(
            "{http://www.w3.org/2000/svg}viewBox"
        )
        viewbox_values = self._parse_viewbox(view_box)
        if viewbox_values:
            vb_width = viewbox_values[2]
            vb_height = viewbox_values[3]
            width_px = width_px or vb_width
            height_px = height_px or vb_height

        if width_px and height_px:
            result["Image Size"] = f"{int(width_px)} x {int(height_px)} units"
            width_cm = (width_px / 300) * 2.54
            height_cm = (height_px / 300) * 2.54
            result["Dimensions at 300 DPI"] = f"{width_cm:.1f} x {height_cm:.1f} cm"
            result["Original DPI"] = "Vector geometry (no fixed DPI)"
        else:
            result["Image Size"] = "Vector (scalable)"

        return result

    def handle_pdf_file(
        self, image_path: Path, filename: str, file_size_mb: float
    ) -> Dict[str, object]:
        result: Dict[str, object] = {
            "File Name": filename,
            "Document Type": "PDF document",
            "File Size": f"{file_size_mb:.1f} MB",
            "Image Size": "Unknown",
            "Color Model": "Depends on embedded content",
            "Original DPI": "Resolution independent",
            "Dimensions at 300 DPI": "Scalable to requested output",
            "_extraction_log": "PDF basic",
        }

        if not self.has_pypdf:
            result["_extraction_log"] = "PDF fallback (install pypdf for geometry)"
            return result

        try:
            from pypdf import PdfReader

            reader = PdfReader(str(image_path))
        except Exception as exc:
            result["_extraction_log"] = f"PDF read error: {exc}"[:120]
            return result

        num_pages = len(reader.pages)
        if num_pages == 0:
            result["_extraction_log"] = "PDF has no pages"
            return result

        first_page = reader.pages[0]
        try:
            width_pt = float(first_page.mediabox.width)
            height_pt = float(first_page.mediabox.height)
        except Exception:
            result["_extraction_log"] = "PDF missing mediabox"
            return result

        width_in = width_pt / 72.0
        height_in = height_pt / 72.0
        width_cm = width_in * 2.54
        height_cm = height_in * 2.54

        result["Document Type"] = (
            f"PDF document ({num_pages} page{'s' if num_pages != 1 else ''})"
        )
        result["Image Size"] = f"{width_in:.2f} x {height_in:.2f} in (page 1)"
        result["Dimensions at 300 DPI"] = f"{width_cm:.1f} x {height_cm:.1f} cm"
        result["Original DPI"] = "Vector/print document (points)"
        result["_extraction_log"] = "PDF (pypdf)"

        return result

    def handle_raw_file(
        self, image_path: Path, filename: str, file_size_mb: float
    ) -> Dict[str, object]:
        result: Dict[str, object] = {
            "File Name": filename,
            "Document Type": "RAW digital negative",
            "File Size": f"{file_size_mb:.1f} MB",
            "Image Size": "Unknown",
            "Color Model": "RAW sensor data",
            "Original DPI": "Not embedded (RAW)",
            "Dimensions at 300 DPI": "Depends on conversion",
            "_extraction_log": "RAW basic",
        }

        system_data = self.try_system_extraction(image_path)
        exif_data = self.try_exifread_extraction(image_path)

        raw_metadata: Dict[str, object] = {}

        if self.has_rawpy:
            try:
                import rawpy

                with rawpy.imread(str(image_path)) as raw:
                    width = getattr(raw.sizes, "raw_width", None) or getattr(
                        raw.sizes, "width", None
                    )
                    height = getattr(raw.sizes, "raw_height", None) or getattr(
                        raw.sizes, "height", None
                    )

                    if width and height:
                        raw_metadata["width"] = width
                        raw_metadata["height"] = height
                        raw_metadata["color_model"] = "RAW sensor data"
                        raw_metadata["source"] = "rawpy"

            except Exception as exc:
                result["_extraction_log"] = f"RAW read error: {exc}"[:120]
        else:
            result["_extraction_log"] = "RAW fallback (install rawpy for demosaic)"

        self.combine_metadata(result, exif_data, raw_metadata, {}, system_data)

        log = result.get("_extraction_log", "")
        if raw_metadata and "ImageIO" in log:
            result["_extraction_log"] = log.replace("ImageIO", "RAW (rawpy)")
        elif not raw_metadata and "ImageIO" in log:
            result["_extraction_log"] = log.replace(" + ImageIO", "")

        if not raw_metadata and "Image Size" not in result:
            result["Image Size"] = "Unknown"

        return result

    def combine_metadata(
        self,
        result: Dict[str, object],
        exif_data: Dict[str, object],
        imageio_data: Dict[str, object],
        pillow_data: Dict[str, object],
        system_data: Dict[str, object],
    ) -> None:
        width = height = None

        for source in [system_data, imageio_data, pillow_data]:
            if "width" in source and "height" in source:
                width, height = source["width"], source["height"]
                break

        if width and height:
            result["Image Size"] = f"{width} x {height} pixels"

        dpi_x = dpi_y = None
        dpi_source = "Not found"

        for source, name in [
            (exif_data, "EXIF"),
            (system_data, "macOS"),
            (pillow_data, "PIL"),
        ]:
            if "dpi_x" in source and "dpi_y" in source:
                dpi_x = self._coerce_number(source["dpi_x"])
                dpi_y = self._coerce_number(source["dpi_y"])
                dpi_source = source.get("dpi_source", name)
                break

        if dpi_x and dpi_y:
            if dpi_x <= 1 or dpi_y <= 1:
                dpi_x = dpi_y = 72
                result["Original DPI"] = (
                    f"72 pixels/inch (fixed invalid DPI from {dpi_source})"
                )
            elif dpi_x > 5000 or dpi_y > 5000:
                dpi_x = dpi_y = 300
                result["Original DPI"] = (
                    f"300 pixels/inch (fixed unrealistic DPI from {dpi_source})"
                )
            else:
                if dpi_x == dpi_y:
                    result["Original DPI"] = f"{dpi_x:.0f} pixels/inch ({dpi_source})"
                else:
                    result["Original DPI"] = (
                        f"{dpi_x:.0f} x {dpi_y:.0f} pixels/inch ({dpi_source})"
                    )
        else:
            dpi_x = dpi_y = 72
            result["Original DPI"] = "72 pixels/inch (assumed - no DPI metadata found)"

        if width and height and dpi_x and dpi_y:
            width_at_300 = (width / 300) * 2.54
            height_at_300 = (height / 300) * 2.54
            result["Dimensions at 300 DPI"] = (
                f"{width_at_300:.1f} x {height_at_300:.1f} cm"
            )

        color_model = None

        if "color_model" in system_data:
            color_model = system_data["color_model"]
        elif "color_model" in imageio_data:
            color_model = imageio_data["color_model"]
        elif "mode" in pillow_data:
            mode = pillow_data["mode"]
            if mode == "RGB":
                color_model = "RGB"
            elif mode == "RGBA":
                color_model = "RGBA"
            elif mode == "CMYK":
                color_model = "CMYK"
            elif mode == "L":
                color_model = "Grayscale"
            elif mode == "1":
                if "color_model" in system_data:
                    color_model = system_data["color_model"]
                else:
                    color_model = "Monochrome"
            else:
                color_model = mode

        if color_model:
            result["Color Model"] = color_model

        methods_used: List[str] = []
        if not any("error" in key for key in exif_data.keys()) and exif_data:
            methods_used.append("EXIF")
        if not any("error" in key for key in imageio_data.keys()) and imageio_data:
            methods_used.append("ImageIO")
        if not any("error" in key for key in pillow_data.keys()) and pillow_data:
            methods_used.append("Pillow")
        if system_data and system_data.get("source"):
            methods_used.append("macOS")

        if methods_used:
            result["_extraction_log"] = " + ".join(methods_used)
        else:
            result["_extraction_log"] = "Basic file info only"
