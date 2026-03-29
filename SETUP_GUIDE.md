# Media Organizer - Setup & Usage Guide

## How It Works

**IMPORTANT: The script operates on the DRIVE you specify in the code, NOT where the script file is stored!**

Example:
- Script file location: `C:\Users\You\Documents\media_organizer.py`
- Organization target: `D:\` (as specified in code)
- Result: D: drive gets organized, C: is unaffected

---

## What This Script Does

✅ **Scans your D: drive recursively** - Finds all media files in all folders
✅ **Groups similar photos** - Uses perceptual hashing to find duplicate/similar images
✅ **Organizes by date** - Creates Year/Month/Day folder structures
✅ **Handles multiple formats:**
   - Photos: JPG, PNG, GIF, BMP, WebP, TIFF
   - Videos: MP4, AVI, MOV, MKV, FLV, WMV, WebM
   - PDFs: PDF documents
   - Spreadsheets: XLSX, XLS, CSV

✅ **100% API-FREE** - Everything runs locally on your computer
✅ **Safe dry-run mode** - Preview changes before committing

---

## Installation

### Step 1: Install Python (if not already installed)
1. Download from: https://www.python.org/downloads/
2. During installation, **CHECK** "Add Python to PATH"
3. Verify installation by opening Command Prompt and typing:
   ```
   python --version
   ```

### Step 2: Install Required Packages
1. Open Command Prompt (Win+R, type `cmd`, press Enter)
2. Copy and paste this command:
   ```
   pip install pillow opencv-python imagehash exifread openpyxl pdfplumber
   ```
3. Wait for installation to complete (may take 2-5 minutes)

### Step 3: Place the Script
1. Save the `media_organizer.py` file
2. Place it in a folder you can easily access (e.g., `C:\Users\YourName\Documents\`)

---

## How to Use

### First Time: DRY RUN (Safe Preview)

1. Open Command Prompt
2. Navigate to where you saved the script:
   ```
   cd C:\Users\YourName\Documents\
   ```
3. Run the script:
   ```
   python media_organizer.py
   ```

**What happens:**
- Script scans your D: drive
- Shows what it WOULD do
- Creates a log file: `media_organizer.log`
- Creates a report: `organization_report.json`
- **NO FILES ARE MOVED** - it's just a preview!

4. Review the output and log file
5. Check the suggested folder structure

### Second Time: ACTUAL ORGANIZATION

Once you're happy with the plan:

1. Open the `media_organizer.py` file in a text editor (Notepad++)
2. Find the bottom section (around line 485):
   ```python
   if __name__ == "__main__":
       # IMPORTANT: This script will organize files on the DRIVE specified below
       # It does NOT matter where the script file is stored!
       
       print("="*60)
       print("MEDIA ORGANIZER - WINDOWS DRIVE ORGANIZATION")
       print("="*60)
       print("\nIMPORTANT: Script operates on the drive specified (D:)")
       print("It does NOT depend on where this .py file is located!\n")
       
       SOURCE_DRIVE = "D:"
       
       SKIP_PATHS = [
           r"D:\GG Wedding",
           r"D:\drive-download-20250909T152310Z-1-001.zip"
       ]
       
       print(f"Source Drive: {SOURCE_DRIVE}")
       print(f"Skip Paths: {SKIP_PATHS}")
       print("\n" + "="*60)
       print("Step 1: Running DRY RUN (no files will be moved)...\n")
       
       organizer = MediaOrganizer(source_drive=SOURCE_DRIVE, dry_run=True, skip_paths=SKIP_PATHS)
       organizer.run()
       
       # After reviewing, uncomment below to actually run it
       # print("\n" + "="*60)
       # print("Step 2: Running actual organization...\n")
       # organizer = MediaOrganizer(source_drive=SOURCE_DRIVE, dry_run=False, skip_paths=SKIP_PATHS)
       # organizer.run()
   ```

3. **UNCOMMENT the last 4 lines** (remove the `#`):
   ```python
   # After reviewing, uncomment below to actually run it
   print("\n" + "="*60)
   print("Step 2: Running actual organization...\n")
   organizer = MediaOrganizer(source_drive=SOURCE_DRIVE, dry_run=False, skip_paths=SKIP_PATHS)
   organizer.run()
   ```

4. Save the file
5. Run it again:
   ```
   python media_organizer.py
   ```

**Now it will actually organize your files!**

---

## What Gets Created

Your D: drive will have a new folder called `ORGANIZED_MEDIA`:

```
D:\ORGANIZED_MEDIA\
├── 01_PHOTOS\
│   ├── 2024\
│   │   ├── 01_January\
│   │   │   └── Similar_vacation_photo\
│   │   │       ├── photo1.jpg
│   │   │       ├── photo2.jpg
│   │   │       └── photo3.jpg
│   │   ├── 02_February\
│   │   │   └── Similar_birthday_party\
│   │   │       └── ...
│   ├── 2023\
│   └── No_Date\
│
├── 02_VIDEOS\
│   ├── 2024\
│   │   ├── 01_January\
│   │   │   └── video1.mp4
│   │   │   └── video2.mp4
│   │   └── 02_February\
│   └── No_Date\
│
├── 03_PDFS\
│   ├── 2024\
│   │   ├── 01_January\
│   │   ├── 02_February\
│
└── 04_SPREADSHEETS\
    ├── xlsx\
    ├── csv\
    └── xls\
```

**Note:** Folders in SKIP_PATHS (like `D:\GG Wedding`) will NOT be scanned or moved!

---

## Customization Options

If you want to customize the script, edit the bottom section (around line 480):

### Skip folders/files (MOST IMPORTANT):
Find this section:
```python
SOURCE_DRIVE = "D:"

SKIP_PATHS = [
    r"D:\GG Wedding",
    r"D:\drive-download-20250909T152310Z-1-001.zip"
]
```

To add more folders to skip:
```python
SKIP_PATHS = [
    r"D:\GG Wedding",
    r"D:\drive-download-20250909T152310Z-1-001.zip",
    r"D:\My Important Folder",  # Add more here
    r"D:\Do_Not_Touch.zip"
]
```

**IMPORTANT:** Always use `r` before the path (raw string) so backslashes work correctly!

### Change source drive:
Just change this line:
```python
SOURCE_DRIVE = "D:"
```
To use E: instead:
```python
SOURCE_DRIVE = "E:"
```

### Change similarity threshold (how "similar" images need to be):
Find this line (~line 37):
```python
self.similarity_threshold = 5  # Lower = more strict, Higher = more lenient
```
- `3` = Very strict (only near-duplicates)
- `5` = Default (good for most cases)
- `10` = Lenient (groups somewhat similar photos)

### Skip certain file types:
Comment out the organize functions you don't need:
```python
# self.organize_videos()  # Skip video organization
self.organize_pdfs()
self.organize_spreadsheets()
```

---

## Important Notes

⚠️ **Backups:**
- It's ALWAYS good practice to backup your drive before running
- But you can test with dry-run first!

⚠️ **Permissions:**
- Make sure you have read/write permissions to D: drive
- Close any programs accessing files on D: drive

⚠️ **Time:**
- Scanning thousands of files may take 10-30 minutes depending on:
  - Number of files
  - File sizes
  - Hard drive speed

✅ **Progress:**
- The script prints progress every 100 files
- Check `media_organizer.log` for detailed logs

---

## Troubleshooting

### "Module not found" error
Run this command again:
```
pip install pillow opencv-python imagehash exifread openpyxl pdfplumber
```

### "D: drive not found"
- Make sure D: drive is connected
- Check that it appears in File Explorer
- Edit the script to use the correct drive letter

### Script is slow
- This is normal for thousands of files
- Image hashing is CPU-intensive
- Be patient - progress updates every 100 files

### Some files not organized
- Check the log: `media_organizer.log`
- Files with unrecognized types go to "other" folder
- Corrupted files are skipped with a warning

### Want to move organized files elsewhere
Edit the output path:
```python
self.organized_root = Path(source_drive) / "ORGANIZED_MEDIA"
```
Change to:
```python
self.organized_root = Path("D:/My Organized Media")
```

---

## Report & Statistics

After running, you'll get:
- `media_organizer.log` - Detailed log of all operations
- `organization_report.json` - Statistics summary:
  ```json
  {
    "timestamp": "2024-01-15T14:23:45",
    "source_drive": "D:",
    "statistics": {
      "images": 2543,
      "videos": 156,
      "pdfs": 89,
      "spreadsheets": 34
    },
    "organized_to": "D:\\ORGANIZED_MEDIA"
  }
  ```

---

## Questions?

If something goes wrong:
1. Check `media_organizer.log` for detailed errors
2. Try with a smaller subset first
3. Use dry-run to preview changes
4. All operations are reversible!

Happy organizing! 🎉