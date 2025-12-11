import math
import sys
import types
from pathlib import Path

import pytest

from photomde.extraction import MetadataExtractionService


@pytest.fixture
def service() -> MetadataExtractionService:
    return MetadataExtractionService()


def base_result() -> dict[str, object]:
    return {
        "Image Size": "Unknown",
        "Original DPI": "Unknown",
        "Color Model": "Unknown",
        "Dimensions at 300 DPI": "Cannot calculate",
        "_extraction_log": "Failed",
    }


def test_combine_metadata_prefers_system_and_exif(service: MetadataExtractionService) -> None:
    result = base_result()
    exif_data = {"dpi_x": 600, "dpi_y": 600}
    imageio_data = {"width": 1000, "height": 500, "color_model": "RGBA"}
    pillow_data = {"width": 800, "height": 400, "mode": "CMYK"}
    system_data = {
        "width": 1200,
        "height": 600,
        "color_model": "XYZ",
        "source": "macOS mdls",
        "dpi_x": 300,
        "dpi_y": 300,
    }

    service.combine_metadata(result, exif_data, imageio_data, pillow_data, system_data)

    assert result["Image Size"] == "1200 x 600 pixels"
    assert result["Original DPI"] == "600 pixels/inch (EXIF)"
    assert result["Dimensions at 300 DPI"] == "10.2 x 5.1 cm"
    assert result["Color Model"] == "XYZ"
    assert result["_extraction_log"] == "EXIF + ImageIO + Pillow + macOS"


def test_combine_metadata_defaults_invalid_dpi_to_72(service: MetadataExtractionService) -> None:
    result = base_result()
    exif_data = {"dpi_x": 0, "dpi_y": 0}
    imageio_data: dict[str, object] = {}
    pillow_data = {"width": 1200, "height": 600, "mode": "RGB"}
    system_data: dict[str, object] = {}

    service.combine_metadata(result, exif_data, imageio_data, pillow_data, system_data)

    assert result["Original DPI"] == "72 pixels/inch (assumed - no DPI metadata found)"
    assert result["Dimensions at 300 DPI"] == "10.2 x 5.1 cm"
    assert result["_extraction_log"] == "EXIF + Pillow"


def test_combine_metadata_color_priority(service: MetadataExtractionService) -> None:
    result = base_result()
    exif_data: dict[str, object] = {}
    imageio_data = {"width": 600, "height": 300, "color_model": "RGB"}
    pillow_data = {"mode": "CMYK"}
    system_data = {"color_model": "Grayscale", "source": "macOS mdls"}

    service.combine_metadata(result, exif_data, imageio_data, pillow_data, system_data)

    assert result["Image Size"] == "600 x 300 pixels"
    assert result["Color Model"] == "Grayscale"
    # 600 / 300 * 2.54 = 5.08 -> rounded to one decimal
    assert math.isclose(float(str(result["Dimensions at 300 DPI"]).split()[0]), 5.1, rel_tol=1e-2)
    assert result["_extraction_log"] == "ImageIO + Pillow + macOS"


def test_combine_metadata_clamps_extreme_dpi(service: MetadataExtractionService) -> None:
    result = base_result()
    exif_data = {"dpi_x": 10000, "dpi_y": 10000}
    imageio_data: dict[str, object] = {}
    pillow_data = {"width": 600, "height": 300, "mode": "RGB"}
    system_data: dict[str, object] = {}

    service.combine_metadata(result, exif_data, imageio_data, pillow_data, system_data)

    assert result["Original DPI"] == "300 pixels/inch (fixed unrealistic DPI from EXIF)"
    assert result["Dimensions at 300 DPI"] == "5.1 x 2.5 cm"
    assert result["_extraction_log"] == "EXIF + Pillow"


def test_vector_file_mac_system_data(monkeypatch: pytest.MonkeyPatch, service: MetadataExtractionService) -> None:
    def fake_system_extraction(path):
        return {"width": 1200, "height": 600, "dpi_x": 150, "dpi_y": 150}

    monkeypatch.setattr(service, "try_system_extraction", fake_system_extraction)
    result = service.handle_vector_file(
        image_path=Path("sample.ai"), filename="sample.ai", file_size_mb=2.5
    )

    assert result["Image Size"] == "1200 x 600 pixels (from macOS)"
    assert result["Original DPI"] == "150 pixels/inch (macOS)"
    assert result["Dimensions at 300 DPI"] == "10.2 x 5.1 cm"
    assert result["_extraction_log"] == "Vector + macOS system data"


def test_error_keys_are_excluded_from_method_log(service: MetadataExtractionService) -> None:
    result = base_result()
    exif_data = {"exif_error": "bad exif"}
    imageio_data = {"width": 900, "height": 450, "color_model": "RGB"}
    pillow_data = {"pillow_error": "bad pillow"}
    system_data: dict[str, object] = {}

    service.combine_metadata(result, exif_data, imageio_data, pillow_data, system_data)

    assert result["Image Size"] == "900 x 450 pixels"
    assert result["Original DPI"] == "72 pixels/inch (assumed - no DPI metadata found)"
    assert result["Dimensions at 300 DPI"] == "7.6 x 3.8 cm"
    assert result["_extraction_log"] == "ImageIO"


def test_all_error_sources_fall_back_to_basic(service: MetadataExtractionService) -> None:
    result = base_result()
    exif_data = {"exif_error": "bad exif"}
    imageio_data = {"imageio_error": "bad imageio"}
    pillow_data = {"pillow_error": "bad pillow"}
    system_data = {"system_error": "bad system"}

    service.combine_metadata(result, exif_data, imageio_data, pillow_data, system_data)

    assert result["Image Size"] == "Unknown"
    assert result["Original DPI"] == "72 pixels/inch (assumed - no DPI metadata found)"
    assert result["Dimensions at 300 DPI"] == "Cannot calculate"
    assert result["_extraction_log"] == "Basic file info only"


def test_handle_psd_file_uses_psd_resolution_and_pillow(monkeypatch: pytest.MonkeyPatch, service: MetadataExtractionService) -> None:
    dummy_image = type(
        "DummyImage",
        (),
        {
            "__enter__": lambda self: self,
            "__exit__": lambda self, exc_type, exc_val, exc_tb: False,
            "size": (3000, 1500),
            "mode": "RGB",
            "info": {"dpi": (72, 72)},
        },
    )()

    dummy_pil = types.ModuleType("PIL")
    dummy_pil_image = types.ModuleType("PIL.Image")
    dummy_pil_image.open = lambda path: dummy_image
    dummy_pil.Image = dummy_pil_image

    monkeypatch.setitem(sys.modules, "PIL", dummy_pil)
    monkeypatch.setitem(sys.modules, "PIL.Image", dummy_pil_image)

    monkeypatch.setattr(service, "read_psd_resolution", lambda path: [300.0, 300.0])
    monkeypatch.setattr(service, "try_system_extraction", lambda path: {})
    monkeypatch.setattr(service, "try_exifread_extraction", lambda path: {})

    result = service.handle_psd_file(
        image_path=Path("sample.psd"), filename="sample.psd", file_size_mb=5.0
    )

    assert result["File Name"] == "sample.psd"
    assert result["Document Type"] == "PSD image"
    assert result["Image Size"] == "3000 x 1500 pixels"
    assert result["Original DPI"] == "300 pixels/inch (PSD file structure)"
    assert result["Dimensions at 300 DPI"] == "25.4 x 12.7 cm"
    assert result["Color Model"] == "RGB"
    assert result["_extraction_log"] == "PSD + PSD parser + Pillow"
