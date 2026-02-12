"""
Tests for filter_bottom_tiff_files utility.
"""

from document_splitting_service.utils.image_utils import filter_bottom_tiff_files


def test_filter_bottom_tiff_files_removes_bottom():
    files = [
        "0001_0001_TOP.tif",
        "0001_0001_BOTTOM.tif",
        "scan_bottom.tiff",
        "invoice.tif",
    ]
    filtered, removed = filter_bottom_tiff_files(files)

    assert removed == 2
    assert "0001_0001_BOTTOM.tif" not in filtered
    assert "scan_bottom.tiff" not in filtered
    assert "0001_0001_TOP.tif" in filtered
    assert "invoice.tif" in filtered


def test_filter_bottom_tiff_files_case_insensitive():
    files = ["Page_BOTTOM.TIF", "Page_Top.tif"]
    filtered, removed = filter_bottom_tiff_files(files)

    assert removed == 1
    assert "Page_BOTTOM.TIF" not in filtered
    assert "Page_Top.tif" in filtered
