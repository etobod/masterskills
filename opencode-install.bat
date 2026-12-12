@rem Installs or updates the OpenCode version of masterskills: upgrades OpenCode itself with winget, then builds origin/main, never the branch checked out here, into the OpenCode config directory.
@setlocal
@cd /d "%~dp0"
@rem No winget, no newer version or a running OpenCode holding the file: the plugin is installed anyway.
@where winget >nul 2>nul && winget upgrade --id SST.opencode -e --silent --accept-source-agreements --accept-package-agreements --disable-interactivity
@git fetch origin main
@if errorlevel 1 (
  @echo masterskills: git fetch failed, nothing installed.
  @exit /b 1
)
@rem A detached worktree of origin/main in tmp\ (ignored), so the branch and the files checked out here stay as they are.
@if exist "tmp\opencode-main\.git" (
  @git -C "tmp\opencode-main" checkout --detach --force origin/main
) else (
  @git worktree prune
  @git worktree add --detach --force "tmp\opencode-main" origin/main
)
@if errorlevel 1 (
  @echo masterskills: could not check out origin/main, nothing installed.
  @exit /b 1
)
@git -C "tmp\opencode-main" clean -fdxq
@where python >nul 2>nul && (set "PY=python") || (set "PY=py -3")
@%PY% -B "tmp\opencode-main\opencode\build.py" --install --source "%~dp0."
@exit /b %ERRORLEVEL%
