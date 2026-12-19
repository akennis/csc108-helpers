# csc108-helpers

Helpers that every CSC108 notebook uses to run the Flask servers students write.
A notebook cell can't run a server and keep going, so the server runs as a separate
background process.

## Use in a notebook

```python
%pip install -q git+https://github.com/akennis/csc108-helpers@v1.0.0
from csc108 import workdir, start_server, stop_server, show_log, open_in_browser, check
workdir()
```

| Function | What it does |
|---|---|
| `workdir()` | Creates `./csc108-work/` and moves into it, so every file the notebook writes lands there |
| `start_server(script="app.py", port=5000)` | Runs `python app.py` in the background and waits until the port accepts connections. If the server crashes, it prints the log |
| `stop_server(port=None)` | Stops the server on `port`, or every server if no port is given. It also stops one left over from before a kernel restart |
| `show_log(log="server.log", lines=20)` | Prints the end of the server's log |
| `open_in_browser(port=5000, path="/")` | In Colab, opens the server in a browser tab |
| `check(label, test)` | Runs one lab self-check, prints ✅ or ❌, and records the result in `selfcheck_results.json` for the autograder |

Use `help(start_server)` in a notebook to read any function's description. The code is all in
[`src/csc108/__init__.py`](src/csc108/__init__.py), and it uses only the standard library.

## Versions

Notebooks install a tag (`@v1.0.0`), so a change here never alters a notebook that's already
handed out. To release a change, update `__version__` in `src/csc108/__init__.py` and
`version` in `pyproject.toml`, commit, tag `vX.Y.Z` and push the tag. Then point the course
build at the new tag.
