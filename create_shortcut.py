import subprocess
import sys
from pathlib import Path
from PySide6.QtWidgets import QApplication
from reminders import _build_terracotta_tray_icon


def main():
    app = QApplication(sys.argv)

    # 1. Generate the Terracotta 'A' icon inside data/adment.ico
    data_dir = Path("data")
    data_dir.mkdir(exist_ok=True)
    ico_path = (data_dir / "adment.ico").resolve()
    _build_terracotta_tray_icon().pixmap(64, 64).save(str(ico_path), "ICO")

    # 2. Point to pythonw.exe (silent launch with no black terminal window)
    pyw_path = Path(sys.executable).with_name("pythonw.exe")
    target = str(pyw_path if pyw_path.exists() else sys.executable)
    workdir = str(Path.cwd().resolve())

    # 3. Create ADMENT.lnk directly on your Windows Desktop
    ps_script = f"""
    $ws = New-Object -ComObject WScript.Shell
    $desktop = [Environment]::GetFolderPath('Desktop')
    $s = $ws.CreateShortcut("$desktop\\ADMENT.lnk")
    $s.TargetPath = '{target}'
    $s.Arguments = 'main.py'
    $s.WorkingDirectory = '{workdir}'
    $s.IconLocation = '{ico_path}'
    $s.Description = 'ADMENT — Academic Work & Scheduling Assistant'
    $s.Save()
    """
    subprocess.run(["powershell", "-NoProfile", "-Command", ps_script], check=True)
    print(f"Created ADMENT Desktop shortcut using icon: {ico_path}")


if __name__ == "__main__":
    main()