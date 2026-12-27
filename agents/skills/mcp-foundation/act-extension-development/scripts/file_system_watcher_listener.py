# -*- coding: utf-8 -*-
"""
FileSystemWatcher async event listener module (IronPython / .NET).
Uses System.IO.FileSystemWatcher for 0% CPU async file monitoring,
and WPF Dispatcher to safely invoke ANSYS ExtAPI / Mechanical on the UI thread.
"""
import os
import threading
try:
    import clr
    clr.AddReference("System")
    clr.AddReference("PresentationFramework")
    from System.IO import FileSystemWatcher, NotifyFilters
    from System.Windows import Application as WpfApp
    from System import Action
except Exception as e:
    print("Note: Full load requires .NET / IronPython environment ({})".format(e))

class SafeFileSystemListener(object):
    def __init__(self, watch_dir, filter_pattern="*.json"):
        self.watch_dir = watch_dir
        self.filter_pattern = filter_pattern
        self.watcher = None
        self._processed_lock = threading.Lock()
        self._processed_ids = set()

    def start(self, callback_fn):
        """Start async file monitoring."""
        if not os.path.exists(self.watch_dir):
            os.makedirs(self.watch_dir)
            
        self.watcher = FileSystemWatcher()
        self.watcher.Path = self.watch_dir
        self.watcher.Filter = self.filter_pattern
        self.watcher.NotifyFilter = NotifyFilters.FileName | NotifyFilters.LastWrite
        
        def _on_event(sender, args):
            file_path = args.FullPath
            # Deduplicate events with a lock
            with self._processed_lock:
                if file_path in self._processed_ids:
                    return
                self._processed_ids.add(file_path)
            
            # Marshal back to UI / ExtAPI thread via WPF Dispatcher
            try:
                app = WpfApp.Current
                if app is not None and app.Dispatcher is not None:
                    app.Dispatcher.Invoke(Action(lambda: callback_fn(file_path)))
                else:
                    callback_fn(file_path)
            except Exception as ex:
                print("Dispatcher execution error: {}".format(ex))

        self.watcher.Created += _on_event
        self.watcher.Changed += _on_event
        self.watcher.EnableRaisingEvents = True
        print("FileSystemWatcher started, watching: {}".format(self.watch_dir))

    def stop(self):
        if self.watcher is not None:
            self.watcher.EnableRaisingEvents = False
            self.watcher.Dispose()
            print("FileSystemWatcher stopped.")

if __name__ == "__main__":
    print("FileSystemWatcher async listener example module.")
