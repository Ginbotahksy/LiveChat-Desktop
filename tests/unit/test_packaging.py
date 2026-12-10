"""Règles d'allègement de packaging/livechat-desktop.spec : on retire ce qui est inutile, jamais ce qui sert."""
import os

import pytest

SPEC = os.path.join(os.path.dirname(__file__), "..", "..", "packaging", "livechat-desktop.spec")


@pytest.fixture(scope="module")
def is_needed():
    with open(SPEC, encoding="utf-8") as f:
        rules = f.read().split("a = Analysis(")[0]  # seulement les règles, pas le build
    namespace = {"SPECPATH": os.path.dirname(SPEC)}
    exec(rules, namespace)
    return lambda path: namespace["is_needed"]((path, path, "BINARY"))


KEPT = [
    r"PyQt6\Qt6\bin\Qt6WebEngineCore.dll", r"PyQt6\Qt6\bin\Qt6Quick.dll", r"PyQt6\Qt6\bin\Qt6Qml.dll",
    r"PyQt6\Qt6\bin\Qt6Positioning.dll", r"PyQt6\Qt6\bin\Qt6WebChannel.dll", r"PyQt6\Qt6\bin\Qt6Multimedia.dll",
    r"PyQt6\Qt6\bin\avcodec-61.dll", r"PyQt6\Qt6\bin\QtWebEngineProcess.exe",
    r"PyQt6\Qt6\resources\qtwebengine_resources.pak", r"PyQt6\Qt6\resources\icudtl.dat",
    r"PyQt6\Qt6\translations\qtwebengine_locales\fr.pak", r"PyQt6\Qt6\translations\qtwebengine_locales\en-US.pak",
    r"PyQt6\Qt6\plugins\imageformats\qwebp.dll", r"PyQt6\Qt6\plugins\imageformats\qjpeg.dll",
    r"PyQt6\Qt6\plugins\platforms\qwindows.dll", r"PyQt6\Qt6\plugins\platforms\qoffscreen.dll",
    r"PyQt6\Qt6\plugins\multimedia\ffmpegmediaplugin.dll",
    "PyQt6/Qt6/lib/libQt6WebEngineCore.so.6", "PyQt6/Qt6/lib/libQt6XcbQpa.so.6",
    "PyQt6/Qt6/plugins/platforms/libqxcb.so", "PyQt6/Qt6/plugins/xcbglintegrations/libqxcb-glx-integration.so",
    "PyQt6/Qt6/lib/QtWebEngineCore.framework/Versions/A/QtWebEngineCore",
    "PyQt6/Qt6/lib/QtWebEngineCore.framework/Versions/A/Resources/qtwebengine_locales/en-US.pak",
    "PyQt6/Qt6/plugins/platforms/libqcocoa.dylib",
]

DROPPED = [
    r"PyQt6\Qt6\bin\Qt6Quick3D.dll", r"PyQt6\Qt6\bin\Qt6QuickControls2Basic.dll", r"PyQt6\Qt6\bin\Qt6Test.dll",
    r"PyQt6\Qt6\bin\Qt6TextToSpeech.dll", r"PyQt6\Qt6\bin\Qt6Pdf.dll",
    r"PyQt6\Qt6\resources\qtwebengine_devtools_resources.pak",
    r"PyQt6\Qt6\translations\qtwebengine_locales\de.pak", r"PyQt6\Qt6\translations\qt_fr.qm",
    r"PyQt6\Qt6\plugins\imageformats\qpdf.dll", r"PyQt6\Qt6\qml\QtQuick\Controls\qmldir",
    "PyQt6/Qt6/lib/libQt6Quick3D.so.6", "PyQt6/Qt6/plugins/platforms/libqwayland-egl.so",
    "PyQt6/Qt6/plugins/platforms/libqeglfs.so",
    "PyQt6/Qt6/lib/QtQuick3D.framework/Versions/A/QtQuick3D",
    "PyQt6/Qt6/lib/QtWebEngineCore.framework/Versions/A/Resources/qtwebengine_locales/ja.pak",
]


@pytest.mark.parametrize("path", KEPT)
def test_needed_files_are_kept(is_needed, path):
    assert is_needed(path)


@pytest.mark.parametrize("path", DROPPED)
def test_unused_files_are_dropped(is_needed, path):
    assert not is_needed(path)
