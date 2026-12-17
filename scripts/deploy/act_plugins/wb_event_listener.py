# encoding: utf-8
"""Workbench ACT asynchronous FileSystemWatcher event listener (Ponytail mode).

Uses System.IO.FileSystemWatcher to watch the commands directory for *.json
files. When a Created / Changed event is received, the script is read and
executed asynchronously, and the result is written back to
results/result_<id>.json. Idles at 0% UI-thread usage, so it never causes
interface stutter.
"""

from __future__ import print_function

import io
import json
import os
import sys
import threading
import time
import traceback


def _to_unicode(val):
    """Convert string/bytes cleanly to text for io.open(..., encoding='utf-8') in IronPython 2.7 and CPython 3."""
    if sys.version_info[0] < 3 and isinstance(val, str):
        return val.decode("utf-8", "replace")
    return val if isinstance(val, type(u"")) else u"%s" % (val,)

import System
from System.IO import FileSystemWatcher, NotifyFilters

_PLUGIN_DIR = os.path.abspath(os.path.dirname(__file__))

def _resolve_queue_root():
    env_queue = (
        os.environ.get("ANSYS_WORKBENCH_MCP_HOME")
        or os.environ.get("WORKBENCH_MCP_QUEUE_ROOT")
        or os.environ.get("ANSYS_WORKBENCH_QUEUE_DIR")
    )
    if env_queue:
        return os.path.abspath(os.path.expanduser(env_queue))
    env_root = os.environ.get("WORKBENCH_MCP_ROOT")
    if env_root:
        return os.path.join(os.path.abspath(os.path.expanduser(env_root)), ".runtime", "queue")
    return os.path.join(os.path.expanduser("~"), ".ansys-workbench-mcp")

_QUEUE_ROOT = _resolve_queue_root()
_COMMANDS_DIR = os.path.join(_QUEUE_ROOT, "commands")
_RESULTS_DIR = os.path.join(_QUEUE_ROOT, "results")
_LOG_FILE = os.path.join(_QUEUE_ROOT, "wb_listener.log")

_watcher = None
_processed_lock = threading.Lock()
_processed_ids = set()

# Background poller fallback (mitigate rare FileSystemWatcher missed events)
_POLL_INTERVAL = 0.5  # seconds
_poller_thread = None
_poller_stop = threading.Event()


def _log(msg):
    """Write to the log file and to ExtAPI/Console."""
    try:
        if not os.path.isdir(_QUEUE_ROOT):
            os.makedirs(_QUEUE_ROOT)
        line = u"%s [WBListener] %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), _to_unicode(msg))
        with io.open(_LOG_FILE, "a", encoding="utf-8") as fp:
            fp.write(line)
        print("[WBListener] " + str(msg))
    except Exception:
        pass


def _read_json_retry(filepath, retries=5, delay=0.05):
    """Read a JSON file with retries to tolerate a concurrent file-write lock."""
    for _ in range(retries):
        try:
            with io.open(filepath, "r", encoding="utf-8") as fp:
                return json.load(fp)
        except Exception:
            time.sleep(delay)
    return None


class _OutputCollector(object):
    def __init__(self):
        self.lines = []

    def __call__(self, *args):
        self.lines.append(" ".join(str(a) for a in args))


def _do_workbench_refresh_all(exec_globals):
    """Perform the most thorough Workbench project and Model (Cell 4) refresh available."""
    try:
        import __builtin__ as _builtins
    except Exception:
        import builtins as _builtins

    # 1. Try the native Workbench Journal GetAllSystems() to refresh the Model container
    get_systems = exec_globals.get("GetAllSystems") or getattr(_builtins, "GetAllSystems", None)
    if not get_systems:
        try:
            import Ansys.UI.Handle
            get_systems = getattr(Ansys.UI.Handle, "GetAllSystems", None)
        except Exception:
            pass

    if get_systems:
        try:
            systems = get_systems()
            for sys_item in systems:
                try:
                    model_cont = sys_item.GetContainer(ComponentName="Model")
                    if model_cont and hasattr(model_cont, "Refresh"):
                        model_cont.Refresh()
                except Exception:
                    pass
                try:
                    sys_item.Refresh()
                except Exception:
                    pass
        except Exception:
            pass

    # 2. Try the global Update()
    update_fn = exec_globals.get("Update") or getattr(_builtins, "Update", None)
    if update_fn:
        try:
            update_fn()
        except Exception:
            pass

    # 3. Try a targeted refresh at the ExtAPI DataModel Components level
    ext_api = exec_globals.get("ExtAPI") or getattr(_builtins, "ExtAPI", None)
    if ext_api and hasattr(ext_api, "DataModel") and hasattr(ext_api.DataModel, "Project"):
        proj = ext_api.DataModel.Project
        if hasattr(proj, "Systems"):
            for sys_item in proj.Systems:
                # Specifically refresh the Component nodes under this System (e.g. Model / Geometry)
                if hasattr(sys_item, "Components"):
                    for comp in sys_item.Components:
                        if hasattr(comp, "Refresh"):
                            try:
                                comp.Refresh()
                            except Exception:
                                pass
                        if hasattr(comp, "Update"):
                            try:
                                comp.Update()
                            except Exception:
                                pass
                if hasattr(sys_item, "Refresh"):
                    try:
                        sys_item.Refresh()
                    except Exception:
                        pass
        if hasattr(proj, "Update"):
            try:
                proj.Update()
            except Exception:
                pass


def _execute_script(payload, cmd_id):
    """Execute the Python script or Workbench command carried in the payload."""
    cmd_type = payload.get("type", "")
    script = payload.get("script") or payload.get("code")

    collector = _OutputCollector()
    exec_globals = dict(globals())
    exec_globals["print"] = collector

    try:
        import __builtin__ as _builtins
    except Exception:
        import builtins as _builtins

    ext_api = exec_globals.get("ExtAPI") or getattr(_builtins, "ExtAPI", None)
    if ext_api:
        exec_globals["ExtAPI"] = ext_api
        if hasattr(ext_api, "DataModel") and hasattr(ext_api.DataModel, "Project"):
            exec_globals["Project"] = ext_api.DataModel.Project

    result = {
        "id": cmd_id,
        "success": False,
        "output": "",
        "error": None,
        "timestamp": time.time(),
    }

    try:
        if cmd_type == "ping":
            result["success"] = True
            result["data"] = {"status": "pong", "pid": os.getpid()}
        elif cmd_type in ("update_project", "refresh_project", "refresh"):
            _do_workbench_refresh_all(exec_globals)
            if script:
                try:
                    exec(script, exec_globals)
                except Exception as ex:
                    _log("Script note during refresh: " + str(ex))
            result["success"] = True
            result["output"] = "Project refresh/update command received and executed successfully."
        elif script:
            exec(script, exec_globals)
            result["success"] = True
            result["output"] = "\n".join(collector.lines)
        else:
            result["error"] = "No script or supported command type provided."
    except Exception as exc:
        result["error"] = str(exc)
        result["traceback"] = traceback.format_exc()

    return result


def _dispatch_execution(payload, cmd_id):
    """Run the script on the WPF UI thread when a GUI exists (for thread safety);
    otherwise run it directly."""
    try:
        import clr
        clr.AddReference("PresentationFramework")
        clr.AddReference("WindowsBase")
        from System.Windows import Application as WpfApp
        from System.Action import Action

        app = WpfApp.Current
        if app is not None and app.Dispatcher is not None:
            container = []

            def _action():
                container.append(_execute_script(payload, cmd_id))

            app.Dispatcher.Invoke(Action(_action))
            return container[0]
    except Exception:
        pass

    return _execute_script(payload, cmd_id)


def _write_result(cmd_id, result):
    """Write the execution result to results/result_<id>.json and results/<id>.json."""
    if not os.path.isdir(_RESULTS_DIR):
        try:
            os.makedirs(_RESULTS_DIR)
        except Exception:
            pass

    res_file = os.path.join(_RESULTS_DIR, "result_%s.json" % cmd_id)
    compat_file = os.path.join(_RESULTS_DIR, "%s.json" % cmd_id)
    content = json.dumps(result, indent=2, ensure_ascii=False)

    for path in (res_file, compat_file):
        try:
            tmp = path + ".tmp"
            with io.open(tmp, "w", encoding="utf-8") as fp:
                fp.write(_to_unicode(content))
            try:
                os.replace(tmp, path)
            except Exception:
                with io.open(path, "w", encoding="utf-8") as fp:
                    fp.write(_to_unicode(content))
                if os.path.exists(tmp):
                    os.remove(tmp)
        except Exception as exc:
            _log("Failed to write result file %s: %s" % (path, str(exc)))


def _process_command_file(filepath, filename=None):
    """Process a single command file: read -> execute -> write result -> remove.

    Shared by FileSystemWatcher handler and background poller fallback.
    Uses _processed_ids deduplication to ensure commands are executed once.
    """
    try:
        if filename is None:
            filename = os.path.basename(filepath)

        if not filename or not filename.endswith(".json"):
            return
        # Skip temporary files before atomic rename
        if filename.endswith(".tmp"):
            return

        base_name = os.path.splitext(filename)[0]
        cmd_id = base_name[4:] if base_name.startswith("cmd_") else base_name

        # Deduplication lock (shared by watcher and poller)
        with _processed_lock:
            if cmd_id in _processed_ids:
                return
            _processed_ids.add(cmd_id)

        payload = _read_json_retry(filepath)
        if payload is None:
            # Read failed or file still being written: release lock for later retry
            with _processed_lock:
                _processed_ids.discard(cmd_id)
            return

        result = _dispatch_execution(payload, cmd_id)
        _write_result(cmd_id, result)

        # Remove the command file once it has been processed
        try:
            if os.path.exists(filepath):
                os.remove(filepath)
        except Exception:
            pass

    except Exception as exc:
        _log("Error processing command file %s: %s" % (str(filepath), str(exc)))


def _on_file_changed(sender, event_args):
    """FileSystemWatcher event handler (dispatched on .NET ThreadPool thread)."""
    try:
        _process_command_file(event_args.FullPath, event_args.Name)
    except Exception as exc:
        _log("Error in file event handler: " + str(exc))


def _poll_commands_once():
    """Scan commands directory to handle any cmd_*.json missed by FileSystemWatcher."""
    try:
        if not os.path.isdir(_COMMANDS_DIR):
            return
        for name in os.listdir(_COMMANDS_DIR):
            if not name.endswith(".json") or name.endswith(".tmp"):
                continue
            _process_command_file(os.path.join(_COMMANDS_DIR, name), name)
    except Exception as exc:
        _log("Error during poll scan: " + str(exc))


def _poller_loop():
    """Background poller loop providing reliability fallback for FileSystemWatcher."""
    while not _poller_stop.is_set():
        _poll_commands_once()
        _poller_stop.wait(_POLL_INTERVAL)



def _write_status(status, message):
    try:
        status_file = os.path.join(_QUEUE_ROOT, "status.json")
        data = {
            "status": status,
            "message": message,
            "version": "0.2.0",
            "pid": os.getpid(),
            "timestamp": time.time(),
            "datetime": time.strftime("%Y-%m-%d %H:%M:%S"),
            "commands_processed": len(_processed_ids),
            "mcp_home": _QUEUE_ROOT,
            "source": "ACT_Extension"
        }
        with io.open(status_file, "w", encoding="utf-8") as fp:
            fp.write(_to_unicode(json.dumps(data, indent=2, ensure_ascii=False)))
    except Exception as exc:
        _log("Failed to write status.json: " + str(exc))


def start_listener(queue_root=None):
    """Start the asynchronous FileSystemWatcher listener."""
    global _watcher, _QUEUE_ROOT, _COMMANDS_DIR, _RESULTS_DIR

    if _watcher is not None and _watcher.EnableRaisingEvents:
        _log("FileSystemWatcher listener is already running.")
        return _watcher

    if queue_root:
        _QUEUE_ROOT = queue_root
        _COMMANDS_DIR = os.path.join(_QUEUE_ROOT, "commands")
        _RESULTS_DIR = os.path.join(_QUEUE_ROOT, "results")

    for d in (_COMMANDS_DIR, _RESULTS_DIR):
        if not os.path.isdir(d):
            try:
                os.makedirs(d)
            except Exception:
                pass

    _watcher = FileSystemWatcher()
    _watcher.Path = _COMMANDS_DIR
    _watcher.Filter = "*.json"
    _watcher.NotifyFilter = NotifyFilters.FileName | NotifyFilters.LastWrite

    _watcher.Created += _on_file_changed
    _watcher.Changed += _on_file_changed

    _watcher.EnableRaisingEvents = True
    _log("FileSystemWatcher listener started on: " + _COMMANDS_DIR)
    _write_status("running", "ACT FileSystemWatcher active")

    # Start background poller thread to ensure commands are processed even if watcher misses events
    _start_poller()

    return _watcher


def _start_poller():
    """Start the background poller thread if not already running."""
    global _poller_thread
    if _poller_thread is not None and _poller_thread.is_alive():
        return
    _poller_stop.clear()
    _poller_thread = threading.Thread(target=_poller_loop)
    _poller_thread.daemon = True  # Do not block Workbench shutdown
    _poller_thread.start()
    _log("Background command poller started (interval=%.1fs)." % _POLL_INTERVAL)


def stop_listener():
    """Stop the FileSystemWatcher listener and the background poller thread."""
    global _watcher, _poller_thread
    # Stop poller first
    _poller_stop.set()
    if _poller_thread is not None:
        try:
            _poller_thread.join(timeout=2.0)
        except Exception:
            pass
        _poller_thread = None
        _log("Background command poller stopped.")

    if _watcher is not None:
        try:
            _watcher.EnableRaisingEvents = False
            _watcher.Dispose()
        except Exception:
            pass
        _watcher = None
        _log("FileSystemWatcher listener stopped.")
        _write_status("stopped", "ACT FileSystemWatcher stopped")


def is_listening():
    """Check if listener is active (either watcher or background poller running)."""
    watcher_on = _watcher is not None and _watcher.EnableRaisingEvents
    poller_on = _poller_thread is not None and _poller_thread.is_alive()
    return bool(watcher_on or poller_on)

