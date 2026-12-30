"""İşletim sistemine bağlı kısımlar: pencere güvenliği, dosya açma, ekran görüntüsü. Windows: WebView2, macOS: WebKit, Linux: Qt."""
import base64
import json
import os
import re
import subprocess
import sys
import threading
from pathlib import Path

WINDOWS, MAC, LINUX = sys.platform == "win32", sys.platform == "darwin", sys.platform.startswith("linux")
BLOCKED = {
    "tr": "Bu Linux sistemi tarayıcı korumasını (sandbox) kısıtlıyor. Program korumasız açılmaz.\n\nÇözüm: programı .deb paketiyle kur. Program root olarak çalıştırılmamalı.",
    "en": "This Linux system restricts the browser sandbox. The program will not open without that protection.\n\nSolution: install the program with the .deb package. Do not run it as root.",
    "ku": "Ev pergala Linuxê parastina gerokê (sandbox) sînordar dike. Bername bê parastin venabe.\n\nÇareserî: bernameyê bi pakêta .deb saz bike. Bernameyê wek root nexebitîne."}


def prepare():
    """İlk iş çağrılır. Program dosyaları yalnızca bu kullanıcıya açık olur; dışarıda açılan programlar paketin kitaplıklarını kullanmaz."""
    if WINDOWS:
        return
    os.umask(0o077)
    if getattr(sys, "frozen", False):
        for name in ("LD_LIBRARY_PATH", "DYLD_LIBRARY_PATH"):
            original = os.environ.pop(name + "_ORIG", None)
            os.environ.pop(name, None)
            if original:
                os.environ[name] = original
    if not os.environ.get("SSL_CERT_FILE"):  # macOS'un cert.pem dosyasında bazı güncel kökler yok; paketteki liste kullanılır
        import certifi
        os.environ["SSL_CERT_FILE"] = certifi.where()


def open_path(path):
    if WINDOWS:
        os.startfile(path)
    else:
        subprocess.Popen(["open" if MAC else "xdg-open", str(path)], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def sandbox_blocked():
    """Ubuntu 23.10 ve sonrası, AppArmor profili olmayan programlarda Chromium korumasını engeller."""
    if not LINUX:
        return False
    if os.geteuid() == 0:
        return True
    try:
        restricted = Path("/proc/sys/kernel/apparmor_restrict_unprivileged_userns").read_text().strip() == "1"
        return restricted and Path("/proc/self/attr/current").read_text().strip("\0\n ") == "unconfined"
    except OSError:
        return False


def explain_blocked(lang):
    text = BLOCKED.get(lang) or "\n\n".join(BLOCKED.values())
    print(text, file=sys.stderr)
    from PyQt6.QtWidgets import QApplication, QMessageBox
    app = QApplication(sys.argv)
    QMessageBox.warning(None, "Beginner OSINT", text)
    del app


def may_open(url, trusted, home):
    """Pencerenin gidebileceği adresler. trusted: programın işlevlerine erişen ana pencere; yalnızca kendi arayüzünde kalır."""
    url = str(url)
    if trusted:
        return url == "about:blank" or bool(home) and url.startswith(home)
    return url == "about:blank" or re.match(r"https?://", url, re.I) is not None


def allowed(window, url):
    from webview import http
    return may_open(url, window._js_api is not None, http.global_server.address if http.global_server else None)


def harden():
    """Yabancı sayfaları sınırlar: ana pencereye sürüklenen bağlantı açılmaz, incelenen site file:// veya ağ
    paylaşımı açtıramaz (Windows oturum özeti sızardı) ve programa ileti gönderemez."""
    if WINDOWS:
        _harden_edge()
    elif MAC:
        _harden_cocoa()
    else:
        os.environ["PYWEBVIEW_GUI"], os.environ["QT_API"] = "qt", "pyqt6"
        _harden_qt()


def _only_own_calls(module):
    original = module.js_bridge_call

    def js_bridge_call(window, *arguments):
        if window._js_api is not None:
            return original(window, *arguments)
    module.js_bridge_call = js_bridge_call


def _harden_edge():
    from webview.platforms.edgechromium import EdgeChrome

    start, notify, new = EdgeChrome.on_navigation_start, EdgeChrome.on_script_notify, EdgeChrome.on_new_window_request

    def on_navigation_start(self, sender, args):
        if allowed(self.pywebview_window, args.Uri):
            start(self, sender, args)
        else:
            args.Cancel = True

    def on_script_notify(self, sender, args):
        if self.pywebview_window._js_api is not None:
            notify(self, sender, args)

    def on_new_window_request(self, sender, args):
        if self.pywebview_window._js_api is not None or not may_open(args.Uri, False, None):
            args.Handled = True
        else:
            new(self, sender, args)

    EdgeChrome.on_navigation_start, EdgeChrome.on_script_notify = on_navigation_start, on_script_notify
    EdgeChrome.on_new_window_request = on_new_window_request


def _harden_qt():
    from webview.platforms import qt

    _only_own_calls(qt)
    view, page, handler = qt.BrowserView, qt.BrowserView.WebPage, qt.BrowserView.NavigationHandler
    init, api = page.__init__, view._set_js_api

    def __init__(self, parent=None, profile=None):
        self._owner = parent.pywebview_window
        init(self, parent, profile)

    def accept(self, url, kind, main_frame):
        return not main_frame or allowed(self._owner, url.toString())

    def create_window(self, kind):
        return None if self._owner._js_api is not None else self.nav_handler

    def follow(self, url, kind, main_frame):  # yeni sekme isteği aynı inceleme penceresinde açılır
        if may_open(url.toString(), False, None):
            self._parent().setUrl(url)
        return False

    def deny(self, url, feature):  # pywebview kamera ve mikrofonu sormadan açıyordu
        self.setFeaturePermission(url, feature, page.PermissionPolicy.PermissionDeniedByUser)

    def set_api(self):  # yabancı sayfaya program köprüsü hiç bağlanmaz
        if self.pywebview_window._js_api is not None:
            api(self)
        else:
            qt.inject_pywebview(qt.renderer, self.pywebview_window)

    def handler_init(self, owner):
        super(handler, self).__init__(owner.profile())
        self._parent = lambda: owner

    page.__init__, page.acceptNavigationRequest, page.createWindow, page.onFeaturePermissionRequested = __init__, accept, create_window, deny
    handler.__init__, handler.acceptNavigationRequest, view._set_js_api = handler_init, follow, set_api


def _harden_cocoa():
    import objc
    import WebKit
    from webview.platforms import cocoa

    _only_own_calls(cocoa)
    delegate = cocoa.BrowserView.BrowserDelegate
    name = "webView_decidePolicyForNavigationAction_decisionHandler_"
    new_name = "webView_createWebViewWithConfiguration_forNavigationAction_windowFeatures_"
    decide, create = delegate.__dict__[name], delegate.__dict__[new_name]

    def owner(webview):
        return cocoa.BrowserView.get_instance("webview", webview).pywebview_window

    def webView_decidePolicyForNavigationAction_decisionHandler_(self, webview, action, handler):
        frame = action.targetFrame()
        if (frame is None or frame.isMainFrame()) and not allowed(owner(webview), action.request().URL().absoluteString()):
            handler(WebKit.WKNavigationActionPolicyCancel)
        else:
            decide.callable(self, webview, action, handler)

    def webView_createWebViewWithConfiguration_forNavigationAction_windowFeatures_(self, webview, config, action, features):
        url = action.request().URL()
        if owner(webview)._js_api is None and url and may_open(url.absoluteString(), False, None):
            return create.callable(self, webview, config, action, features)
        return None

    for old, function in ((decide, webView_decidePolicyForNavigationAction_decisionHandler_),
                          (create, webView_createWebViewWithConfiguration_forNavigationAction_windowFeatures_)):
        objc.classAddMethod(delegate, old.selector, objc.selector(function, selector=old.selector, signature=old.signature))


def screenshot(window):
    """İnceleme penceresindeki sayfanın PNG görüntüsü; alınamazsa None (kanıt yine sayfa kopyasıyla saklanır)."""
    try:
        box, ready = [], threading.Event()
        (_shot_edge if WINDOWS else _shot_cocoa if MAC else _shot_qt)(window, box, ready)
        ready.wait(15)
        return box[0] if box else None
    except Exception:  # noqa: BLE001
        return None


def _shot_edge(window, box, ready):
    from System import Action, Func, Object, String
    from System.Threading.Tasks import Task

    view = window.native.browser.webview

    def finished(task):
        try:
            box.append(base64.b64decode(json.loads(task.Result)["data"]))
        except Exception:  # noqa: BLE001
            pass
        ready.set()
    view.Invoke(Func[Object](lambda: view.CoreWebView2.CallDevToolsProtocolMethodAsync(
        "Page.captureScreenshot", '{"format":"png"}').ContinueWith(Action[Task[String]](finished))))


def _shot_qt(window, box, ready):
    from PyQt6.QtCore import QBuffer

    def grab():
        try:
            buffer = QBuffer()
            buffer.open(QBuffer.OpenModeFlag.WriteOnly)
            if window.native.webview.grab().save(buffer, "PNG"):
                box.append(bytes(buffer.data()))
        finally:
            ready.set()
    window.native.create_window_trigger.emit(grab)


def _shot_cocoa(window, box, ready):
    import AppKit
    from PyObjCTools import AppHelper
    from webview.platforms import cocoa

    def finished(image, error):
        try:
            if image is not None:
                bitmap = AppKit.NSBitmapImageRep.imageRepWithData_(image.TIFFRepresentation())
                box.append(bytes(bitmap.representationUsingType_properties_(AppKit.NSBitmapImageFileTypePNG, {})))
        finally:
            ready.set()
    AppHelper.callAfter(lambda: cocoa.BrowserView.instances[window.uid].webview.takeSnapshotWithConfiguration_completionHandler_(None, finished))
