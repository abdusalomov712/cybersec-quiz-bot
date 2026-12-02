"""Install or remove Cybersecurit Quiz as a background task for this account."""
import argparse
import base64
import getpass
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
NAME = "cybersecurit-quiz.service"

WINDOWS = r"""
$ErrorActionPreference = 'Stop'
$name = 'Cybersecurit Quiz'
$root = $env:CYBERQUIZ_PROJECT
if ($env:CYBERQUIZ_ACTION -eq 'status') {
    Get-ScheduledTask -TaskName $name | Select-Object TaskName,State
    Get-ScheduledTaskInfo -TaskName $name | Select-Object LastRunTime,LastTaskResult
    exit
}
if ($env:CYBERQUIZ_ACTION -eq 'remove') {
    Stop-ScheduledTask -TaskName $name
    Unregister-ScheduledTask -TaskName $name -Confirm:$false
    exit
}
$account = [Security.Principal.WindowsIdentity]::GetCurrent().Name
$principal = New-Object Security.Principal.WindowsPrincipal([Security.Principal.WindowsIdentity]::GetCurrent())
if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    throw 'CMD oynasini Run as administrator orqali oching.'
}
$cred = Get-Credential -UserName $account -Message 'Avtomatik ishga tushirish uchun Windows hisobingiz parolini kiriting (PIN emas).'
if (!$cred -or $cred.UserName -ne $account) { throw 'Joriy Windows hisobi talab qilinadi.' }
$action = New-ScheduledTaskAction -Execute $env:CYBERQUIZ_PYTHON -Argument 'background.py' -WorkingDirectory $root
$trigger = New-ScheduledTaskTrigger -AtStartup
$settings = New-ScheduledTaskSettingsSet -ExecutionTimeLimit ([TimeSpan]::Zero) -RestartCount 999 -RestartInterval (New-TimeSpan -Minutes 1) -MultipleInstances IgnoreNew -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable
Register-ScheduledTask -TaskName $name -Action $action -Trigger $trigger -Settings $settings -User $account -Password $cred.GetNetworkCredential().Password -RunLevel Limited -Force | Out-Null
Start-ScheduledTask -TaskName $name
Get-ScheduledTask -TaskName $name | Select-Object TaskName,State
"""


def unit_arg(path, command=False):
    text = str(path)
    if any(ord(c) < 32 for c in text):
        raise ValueError("Papka nomida boshqaruv belgisi bor.")
    text = text.replace("%", "%%").replace("\\", "\\\\").replace('"', '\\"')
    if command:
        text = text.replace("$", "$$")
    return '"' + text + '"'


def unit(python, root):
    return (
        "[Unit]\nDescription=Cybersecurit Quiz Telegram bot\n\n"
        "[Service]\nType=simple\n"
        f"ExecStart={unit_arg(python, True)} {unit_arg(root / 'background.py', True)}\n"
        "Restart=on-failure\nRestartSec=15\nUMask=0077\n\n"
        "[Install]\nWantedBy=default.target\n"
    )


def linux(action, python):
    if not shutil.which("systemctl"):
        raise SystemExit("Bu avtomatik rejim systemd bilan ishlaydi.")
    ctl = ["systemctl", "--user"]
    path = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "systemd/user" / NAME
    if action == "status":
        subprocess.run([*ctl, "status", NAME, "--no-pager"], check=True)
    elif action == "remove":
        subprocess.run([*ctl, "disable", "--now", NAME], check=True)
        path.unlink(missing_ok=True)
        subprocess.run([*ctl, "daemon-reload"], check=True)
    else:
        account = getpass.getuser()
        linger = subprocess.check_output(["loginctl", "show-user", account, "-p", "Linger", "--value"], text=True).strip()
        if linger != "yes":
            subprocess.run(["loginctl", "enable-linger", account], check=True)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(unit(python, ROOT), encoding="utf-8")
        subprocess.run([*ctl, "daemon-reload"], check=True)
        subprocess.run([*ctl, "enable", "--now", NAME], check=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["install", "status", "remove"])
    action = parser.parse_args().action
    python = ROOT / (".venv/Scripts/python.exe" if os.name == "nt" else ".venv/bin/python")
    if action == "install":
        if not python.is_file():
            raise SystemExit("Avval loyiha papkasida .venv yarating va requirements.txt ni o‘rnating.")
        subprocess.run([str(python), "-c",
                        "import aiogram; from config import TOKEN; from aiogram import Bot; "
                        "assert TOKEN, '.env: BOT_TOKEN kerak'; Bot(TOKEN)"], cwd=ROOT, check=True)
        subprocess.run([str(python), "main.py", "init"], cwd=ROOT, check=True)
    if os.name == "nt":
        env = dict(os.environ, CYBERQUIZ_PROJECT=str(ROOT), CYBERQUIZ_PYTHON=str(python), CYBERQUIZ_ACTION=action)
        script = "try {\n" + WINDOWS + "\n} catch { Write-Error $_; exit 1 }"
        encoded = base64.b64encode(script.encode("utf-16le")).decode("ascii")
        subprocess.run(["powershell.exe","-NoProfile","-EncodedCommand",encoded],env=env,check=True)
    elif sys.platform.startswith("linux"):
        linux(action, python)
    else:
        raise SystemExit("Windows yoki systemd bilan Linux kerak.")


if __name__ == "__main__":
    main()
