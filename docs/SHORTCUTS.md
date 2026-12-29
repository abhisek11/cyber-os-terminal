# Passing arguments through shell shortcuts

The Bash/zsh and PowerShell shortcuts keep their documented positional arguments and forward
additional arguments to the underlying Python CLI without splitting quoted values.

```sh
cyber-kill 8000                # SIGTERM first on POSIX; forced taskkill in PowerShell
cyber-kill 8000 --force        # SIGKILL on POSIX; /F remains the PowerShell default
cyber-ports localhost 22,80 --help
cyber-find "some file" "directory with spaces" --help
```

On POSIX the tool sends SIGTERM first, but currently escalates to SIGKILL after 0.15 seconds;
see #4 for the separate graceful-shutdown work. PowerShell keeps `--force` by default because
plain Windows `taskkill` often refuses to terminate Node/Python console servers. Explicit
`--force` is forwarded once, and additional arguments still pass through.

`cyber-ports` still defaults to `127.0.0.1` and the `common` port range; pass the target and
range before extra flags. `cyber-find` likewise takes a query and directory before extra flags.
Other fixed-positional tools such as `cyber-hash` take their value before extra flags.
Forwarded flags must be supported by the underlying CLI; this does not add `--json` or `--timeout`.

The multi-word query shortcuts (`cyber-search`, `cyber-history`, `cyber-web`) join the rest of
the line into one query on every shell, so `cyber-search langgraph agents` works without quotes
in PowerShell too (fixed in #50). Each still applies its default query (`cyber`, `recent`,
`cybersecurity`) when called with no arguments.

Run `python -m unittest discover -s tests -v` to verify argument forwarding. Tests source the
profiles in installed Bash, zsh, or PowerShell instances and record Python arguments. They do
not scan remote hosts or stop any processes. Tests for unavailable shell families are skipped;
run on both a POSIX host and Windows for coverage of all profiles.
