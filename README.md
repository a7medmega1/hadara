    HADARA FOUM - Desktop (PyQt5)

    This is a standalone PyQt5 desktop application that uses SQLite for storage.


    Features included:
- Products management
- Customers management
- Cart and checkout (cash/credit)
- Generate invoice PDF via ReportLab
- Reports (top products, sales by day)
- Backup database

Build EXE (Windows):
1. Create and activate a virtualenv
2. pip install -r requirements.txt
3. Run build_windows.bat (will call PyInstaller)

After building, dist\hadara_foum_desktop.exe will be created.
