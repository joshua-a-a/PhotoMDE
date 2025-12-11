import json
import os
import shutil
from pathlib import Path

import pytest

pytest.importorskip("PIL", reason="Pillow is required for integration image generation")
from PIL import Image

from photomde.extraction import MetadataExtractionService


FIXTURE_ENV_VAR = "PHOTOMDE_FIXTURES_DIR"
DEFAULT_FIXTURE_DIR = Path(__file__).parent / "fixtures"


@pytest.fixture
def service() -> MetadataExtractionService:
    svc = MetadataExtractionService()
    svc.check_libraries()
    return svc


@pytest.mark.slow
@pytest.mark.parametrize(
    ("ext", "mode", "color", "dpi"),
    [
        (".jpg", "RGB", (200, 100, 50), (144, 144)),
        (".png", "RGBA", (50, 150, 200, 255), (300, 300)),
        (".tif", "CMYK", (0, 100, 0, 0), (150, 150)),
    ],
)
def test_extract_enhanced_metadata_on_generated_rasters(
    tmp_path: Path,
    service: MetadataExtractionService,
    ext: str,
    mode: str,
    color: tuple[int, ...],
    dpi: tuple[int, int],
) -> None:
    image_path = tmp_path / f"sample{ext}"
    Image.new(mode, (120, 60), color=color).save(image_path, dpi=dpi)

    result = service.extract_enhanced_metadata(image_path)

    assert result["File Name"] == image_path.name
    assert result["Document Type"] == f"{ext.upper().replace('.', '')} image"
    assert result["Image Size"] == "120 x 60 pixels"
    assert str(dpi[0]) in str(result["Original DPI"])
    assert result["Color Model"] == ("Grayscale" if mode == "L" else mode)
    assert "cm" in str(result["Dimensions at 300 DPI"])
    assert result["_extraction_log"]


def _find_fixture_root() -> Path | None:
    env_path = os.environ.get(FIXTURE_ENV_VAR)
    if env_path:
        path = Path(env_path).expanduser()
        if path.is_dir():
            return path

    if DEFAULT_FIXTURE_DIR.exists() and any(DEFAULT_FIXTURE_DIR.iterdir()):
        return DEFAULT_FIXTURE_DIR

    return None


def _load_expectations(fixture_root: Path) -> dict[str, dict[str, object]]:
    manifest = fixture_root / "expectations.json"
    if not manifest.exists():
        return {}

    try:
        return json.loads(manifest.read_text())
    except Exception:
        return {}


@pytest.mark.slow
@pytest.mark.parametrize("pattern", ["*.psd", "*.ai", "*.eps", "*.pdf", "*.tif", "*.tiff", "*.png", "*.jpg", "*.jpeg"])
def test_extract_enhanced_metadata_on_user_fixtures(
    tmp_path: Path, service: MetadataExtractionService, pattern: str
) -> None:
    fixture_root = _find_fixture_root()
    if not fixture_root:
        pytest.skip(
            f"No fixtures found. Add files under {DEFAULT_FIXTURE_DIR} or set {FIXTURE_ENV_VAR} to a directory with samples."
        )

    matches = sorted(fixture_root.glob(pattern))
    if not matches:
        pytest.skip(f"No files matching {pattern} in {fixture_root}")

    source_file = matches[0]
    working_copy = tmp_path / source_file.name
    shutil.copy(source_file, working_copy)

    result = service.extract_enhanced_metadata(working_copy)

    assert result["File Name"] == source_file.name
    assert result["_extraction_log"]

    expectations = _load_expectations(fixture_root).get(source_file.name, {})
    for key, expected_value in expectations.items():
        assert result.get(key) == expected_value
