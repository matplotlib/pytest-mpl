import json
from types import SimpleNamespace

from pytest_mpl.plugin import ImageComparison

from pathlib import Path
from unittest.mock import Mock

def test_generate_summary_json(tmp_path):
    """Test generating a JSON summary in a regular run."""
    config = SimpleNamespace()

    plugin = ImageComparison(config)
    plugin.results_dir = tmp_path
    plugin._test_results = {
        "test_example": {"status": "passed"}
    }

    result = plugin.generate_summary_json()

    assert result == tmp_path / "results.json"
    assert result.exists()

    with result.open() as fp:
        assert json.load(fp) == plugin._test_results

def test_generate_summary_json_xdist_worker(tmp_path, monkeypatch):
    """Test generating a JSON summary in an xdist worker."""
    config = SimpleNamespace(
        workerinput={},
        pytest_mpl_uid="test-uid",
    )

    monkeypatch.setenv("PYTEST_XDIST_WORKER", "gw0")

    plugin = ImageComparison(config)
    plugin.results_dir = tmp_path
    plugin._test_results = {
        "test_example": {"status": "failed"}
    }

    result = plugin.generate_summary_json()

    expected_path = tmp_path / "results-xdist-test-uid-gw0.json"

    assert result == expected_path
    assert result.exists()

    with result.open() as fp:
        assert json.load(fp) == plugin._test_results

def test_generate_hash_library_json(tmp_path):
    """Test generating a hash library in a regular run."""
    config = SimpleNamespace(rootdir=tmp_path)

    plugin = ImageComparison(
        config,
        generate_hash_library="hashes/library.json",
    )
    plugin.results_dir = tmp_path / "results"
    plugin._generated_hash_library = {
        "test_example": "abc123"
    }

    result = plugin.generate_hash_library_json()

    expected_path = tmp_path / "hashes" / "library.json"

    assert result == expected_path
    assert result.exists()

    with result.open() as fp:
        assert json.load(fp) == plugin._generated_hash_library

def test_generate_hash_library_json_xdist_worker(tmp_path, monkeypatch):
    """Test generating a hash library in an xdist worker."""
    config = SimpleNamespace(
        workerinput={},
        pytest_mpl_uid="test-uid",
    )

    monkeypatch.setenv("PYTEST_XDIST_WORKER", "gw0")

    plugin = ImageComparison(config)
    plugin.results_dir = tmp_path
    plugin._generated_hash_library = {
        "test_example": "abc123"
    }

    result = plugin.generate_hash_library_json()

    expected_path = tmp_path / "generated-hashes-xdist-test-uid-gw0.json"

    assert result == expected_path
    assert result.exists()

    with result.open() as fp:
        assert json.load(fp) == plugin._generated_hash_library

def test_compare_image_to_baseline_missing(tmp_path, monkeypatch):
    """Test comparison when the baseline image is missing."""
    import pytest_mpl.plugin as plugin_module

    result_dir = tmp_path / "results"
    result_dir.mkdir()

    comparison = ImageComparison(
        SimpleNamespace(),
    )
    comparison.results_dir = tmp_path

    item = Mock()
    item.name = "test_example"

    monkeypatch.setattr(plugin_module, "get_compare",
                        lambda item: SimpleNamespace(kwargs={}))

    monkeypatch.setattr(comparison, "_file_extension", lambda item: "png")
    monkeypatch.setattr(comparison, "save_figure", lambda item, fig, path: path.touch())
    monkeypatch.setattr(comparison, "obtain_baseline_image", lambda item: None)

    summary = {}

    error = comparison.compare_image_to_baseline(
        item, None, result_dir, summary
    )

    assert error is not None
    assert "Could not download the baseline image" in error
    assert summary["status"] == "failed"
    assert summary["image_status"] == "missing"
    assert "status_msg" in summary
    assert (result_dir / "result.png").exists()

def test_compare_image_to_baseline_shape_mismatch(tmp_path, monkeypatch):
    """Test comparison when baseline and result image sizes differ."""
    import pytest_mpl.plugin as plugin_module

    result_dir = tmp_path / "results"
    result_dir.mkdir()

    baseline_image = tmp_path / "baseline.png"
    baseline_image.touch()

    comparison = ImageComparison(SimpleNamespace())
    comparison.results_dir = tmp_path

    item = Mock()
    item.name = "test_example"

    monkeypatch.setattr(plugin_module, "get_compare",
                        lambda item: SimpleNamespace(kwargs={"tolerance": 0.1}))
    monkeypatch.setattr(comparison, "_file_extension", lambda item: "png")
    monkeypatch.setattr(comparison, "save_figure",
                        lambda item, fig, path: path.touch())
    monkeypatch.setattr(comparison, "obtain_baseline_image",
                        lambda item: baseline_image)

    monkeypatch.setattr(
        plugin_module.shutil, "copyfile",
        lambda source, destination: Path(destination).touch()
    )

    shapes = iter([
        SimpleNamespace(shape=(100, 100, 3)),
        SimpleNamespace(shape=(200, 200, 3)),
    ])

    monkeypatch.setattr(
        "matplotlib.image.imread",
        lambda path: next(shapes)
    )

    summary = {}

    error = comparison.compare_image_to_baseline(
        item, None, result_dir, summary
    )

    assert error is not None
    assert summary["status"] == "failed"
    assert summary["image_status"] == "diff"
    assert "SHAPE_MISMATCH_ERROR" in error or "shape" in error.lower()
    assert "status_msg" in summary

def test_compare_image_to_baseline_match(tmp_path, monkeypatch):
    """Test successful image comparison."""
    import pytest_mpl.plugin as plugin_module

    result_dir = tmp_path / "results"
    result_dir.mkdir()

    baseline_image = tmp_path / "baseline.png"
    baseline_image.touch()

    comparison = ImageComparison(SimpleNamespace())
    comparison.results_dir = tmp_path

    item = Mock()

    monkeypatch.setattr(
        plugin_module, "get_compare",
        lambda item: SimpleNamespace(kwargs={"tolerance": 0.1})
    )
    monkeypatch.setattr(comparison, "_file_extension", lambda item: "png")
    monkeypatch.setattr(
        comparison, "save_figure",
        lambda item, fig, path: path.touch()
    )
    monkeypatch.setattr(
        comparison, "obtain_baseline_image",
        lambda item: baseline_image
    )
    monkeypatch.setattr(
        plugin_module.shutil, "copyfile",
        lambda source, destination: Path(destination).touch()
    )
    monkeypatch.setattr(
        "matplotlib.image.imread",
        lambda path: SimpleNamespace(shape=(100, 100, 3))
    )
    monkeypatch.setattr(
        "matplotlib.testing.compare.compare_images",
        lambda *args, **kwargs: None
    )

    summary = {}

    error = comparison.compare_image_to_baseline(
        item, None, result_dir, summary
    )

    assert error is None
    assert summary["status"] == "passed"
    assert summary["image_status"] == "match"
    assert summary["tolerance"] == 0.1
    assert summary["status_msg"] == "Image comparison passed."

def test_compare_image_to_baseline_diff(tmp_path, monkeypatch):
    """Test image comparison when images differ."""
    import pytest_mpl.plugin as plugin_module

    result_dir = tmp_path / "results"
    result_dir.mkdir()

    baseline_image = tmp_path / "baseline.png"
    baseline_image.touch()

    diff_image = result_dir / "diff.png"
    diff_image.touch()

    comparison = ImageComparison(SimpleNamespace())
    comparison.results_dir = tmp_path

    item = Mock()

    monkeypatch.setattr(
        plugin_module, "get_compare",
        lambda item: SimpleNamespace(kwargs={"tolerance": 0.1})
    )
    monkeypatch.setattr(comparison, "_file_extension", lambda item: "png")
    monkeypatch.setattr(
        comparison, "save_figure",
        lambda item, fig, path: path.touch()
    )
    monkeypatch.setattr(
        comparison, "obtain_baseline_image",
        lambda item: baseline_image
    )
    monkeypatch.setattr(
        plugin_module.shutil, "copyfile",
        lambda source, destination: Path(destination).touch()
    )
    monkeypatch.setattr(
        "matplotlib.image.imread",
        lambda path: SimpleNamespace(shape=(100, 100, 3))
    )

    monkeypatch.setattr(
        "matplotlib.testing.compare.compare_images",
        lambda *args, **kwargs: {
            "rms": 0.25,
            "diff": str(diff_image),
            "expected": str(baseline_image),
            "actual": str(result_dir / "result.png"),
            "tol": 0.1,
        }
    )

    summary = {}

    error = comparison.compare_image_to_baseline(
        item, None, result_dir, summary
    )

    assert error is not None
    assert summary["status"] == "failed"
    assert summary["image_status"] == "diff"
    assert summary["tolerance"] == 0.1
    assert summary["rms"] == 0.25
    assert summary["diff_image"] == "results/diff.png"
    assert "Image files did not match" in error

def test_download_file_success(tmp_path, monkeypatch):
    """Test successful file download."""
    import pytest_mpl.plugin as plugin_module

    class MockResponse:
        def read(self):
            return b"image content"

    monkeypatch.setattr(
        plugin_module,
        "urlopen",
        lambda url: MockResponse()
    )

    comparison = ImageComparison(SimpleNamespace())

    result = comparison._download_file(
        "https://example.com/",
        "baseline.png"
    )

    assert result.exists()
    assert result.read_bytes() == b"image content"

def test_download_file_mirror(tmp_path, monkeypatch):
    """Test downloading from the second URL when the first fails."""
    import pytest_mpl.plugin as plugin_module

    monkeypatch.setattr(
        plugin_module.ImageComparison,
        "get_logger",
        lambda self: Mock()
    )

    comparison = ImageComparison(SimpleNamespace())

    requested_urls = []

    class MockResponse:
        def read(self):
            return b"image content"

    def mock_urlopen(url):
        requested_urls.append(url)

        if "first.example.com" in url:
            raise OSError("Connection failed")

        return MockResponse()

    monkeypatch.setattr(plugin_module, "urlopen", mock_urlopen)

    comparison = ImageComparison(SimpleNamespace())

    result = comparison._download_file(
        "https://first.example.com/,https://second.example.com/",
        "baseline.png"
    )

    assert result.exists()
    assert result.read_bytes() == b"image content"
    assert requested_urls == [
        "https://first.example.com/baseline.png",
        "https://second.example.com/baseline.png",
    ]

def test_download_file_all_urls_failed(monkeypatch):
    """Test download failure when all URLs are unavailable."""
    import pytest_mpl.plugin as plugin_module

    monkeypatch.setattr(
        plugin_module.ImageComparison,
        "get_logger",
        lambda self: Mock()
    )

    comparison = ImageComparison(SimpleNamespace())

    requested_urls = []

    def mock_urlopen(url):
        requested_urls.append(url)
        raise OSError("Connection failed")

    monkeypatch.setattr(plugin_module, "urlopen", mock_urlopen)

    comparison = ImageComparison(SimpleNamespace())

    result = comparison._download_file(
        "https://first.example.com/,https://second.example.com/",
        "baseline.png"
    )

    assert result is None
    assert len(requested_urls) == 2
