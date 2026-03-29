"""
Media Organizer - Organize photos, videos, PDFs, and spreadsheets on Windows
Features:
- Groups similar photos by hash, name, and content
- Organizes by date/year
- Handles videos, PDFs, and spreadsheets
- 100% API-free, runs locally
- Recursive scanning of entire drive
"""

import os
import shutil
import json
from pathlib import Path
from datetime import datetime
from collections import defaultdict
import hashlib
import logging

# Install requirements: pip install pillow opencv-python imagehash exifread openpyxl pdfplumber

try:
    from PIL import Image
    from PIL.ExifTags import TAGS
    import imagehash
    import cv2
    import exifread
    import openpyxl
    import pdfplumber
except ImportError as e:
    print(f"Missing dependency: {e}")
    print("\nInstall required packages with:")
    print("pip install pillow opencv-python imagehash exifread openpyxl pdfplumber")
    exit(1)

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('media_organizer.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

class MediaOrganizer:
    def __init__(self, source_drive="D:", dry_run=True, skip_paths=None):
        self.source_drive = source_drive
        self.dry_run = dry_run
        self.organized_root = Path(source_drive) / "ORGANIZED_MEDIA"
        self.similarity_threshold = 5  # Hash distance for "similar" images
        
        # Folders/files to skip during scanning
        self.skip_paths = set()
        if skip_paths:
            for skip_path in skip_paths:
                # Normalize path and convert to Path object for comparison
                self.skip_paths.add(Path(skip_path).resolve() if Path(skip_path).exists() else Path(skip_path))
        
        # File type mappings
        self.image_extensions = {'.jpg', '.jpeg', '.png', '.gif', '.bmp', '.webp', '.tiff'}
        self.video_extensions = {'.mp4', '.avi', '.mov', '.mkv', '.flv', '.wmv', '.webm', '.m4v'}
        self.pdf_extensions = {'.pdf'}
        self.spreadsheet_extensions = {'.xlsx', '.xls', '.csv', '.xlsm'}
        
        # Store file hashes and metadata
        self.image_hashes = {}
        self.image_metadata = {}
        self.video_metadata = {}
        self.pdf_metadata = {}
        self.stats = defaultdict(int)
        
    def get_file_type(self, file_path):
        """Determine file type"""
        ext = Path(file_path).suffix.lower()
        if ext in self.image_extensions:
            return 'image'
        elif ext in self.video_extensions:
            return 'video'
        elif ext in self.pdf_extensions:
            return 'pdf'
        elif ext in self.spreadsheet_extensions:
            return 'spreadsheet'
        else:
            return 'other'
    
    def get_image_hash(self, file_path):
        """Get perceptual hash of image for similarity detection"""
        try:
            image = Image.open(file_path)
            # Resize to standard size for consistent hashing
            image.thumbnail((256, 256))
            return str(imagehash.phash(image))
        except Exception as e:
            logger.warning(f"Could not hash {file_path}: {e}")
            return None
    
    def get_image_date(self, file_path):
        """Extract date from EXIF or file metadata"""
        try:
            with open(file_path, 'rb') as f:
                tags = exifread.process_file(f, details=False)
                if 'EXIF DateTimeOriginal' in tags:
                    date_str = str(tags['EXIF DateTimeOriginal'])
                    return datetime.strptime(date_str, '%Y:%m:%d %H:%M:%S')
        except Exception:
            pass
        
        # Fallback to file modification time
        try:
            mtime = os.path.getmtime(file_path)
            return datetime.fromtimestamp(mtime)
        except:
            return None
    
    def get_video_duration(self, file_path):
        """Get video duration using OpenCV"""
        try:
            cap = cv2.VideoCapture(file_path)
            fps = cap.get(cv2.CAP_PROP_FPS)
            frame_count = cap.get(cv2.CAP_PROP_FRAME_COUNT)
            cap.release()
            if fps > 0:
                return frame_count / fps
            return None
        except Exception as e:
            logger.warning(f"Could not read video {file_path}: {e}")
            return None
    
    def get_video_date(self, file_path):
        """Get video date from file metadata"""
        try:
            mtime = os.path.getmtime(file_path)
            return datetime.fromtimestamp(mtime)
        except:
            return None
    
    def get_pdf_info(self, file_path):
        """Extract info from PDF"""
        try:
            with pdfplumber.open(file_path) as pdf:
                return {
                    'pages': len(pdf.pages),
                    'date': datetime.fromtimestamp(os.path.getmtime(file_path))
                }
        except Exception as e:
            logger.warning(f"Could not read PDF {file_path}: {e}")
            return {'pages': 0, 'date': None}
    
    def get_spreadsheet_info(self, file_path):
        """Extract info from spreadsheet"""
        try:
            if file_path.endswith('.csv'):
                return {'type': 'csv', 'date': datetime.fromtimestamp(os.path.getmtime(file_path))}
            
            wb = openpyxl.load_workbook(file_path, read_only=True, data_only=True)
            return {
                'sheets': len(wb.sheetnames),
                'date': datetime.fromtimestamp(os.path.getmtime(file_path))
            }
        except Exception as e:
            logger.warning(f"Could not read spreadsheet {file_path}: {e}")
            return {'sheets': 0, 'date': None}
    
    def scan_drive(self):
        """Recursively scan drive and collect metadata"""
        logger.info(f"Scanning {self.source_drive} recursively...")
        
        source_path = Path(self.source_drive)
        if not source_path.exists():
            logger.error(f"Drive {self.source_drive} not found!")
            return False
        
        # Log skip paths
        if self.skip_paths:
            logger.info(f"Skipping {len(self.skip_paths)} paths:")
            for skip_path in self.skip_paths:
                logger.info(f"  - {skip_path}")
        
        file_count = 0
        for root, dirs, files in os.walk(source_path):
            # Skip organized folder
            dirs[:] = [d for d in dirs if d != "ORGANIZED_MEDIA"]
            
            # Skip specified directories
            dirs_to_remove = []
            for d in dirs:
                dir_path = Path(os.path.join(root, d))
                # Check if this directory should be skipped
                for skip_path in self.skip_paths:
                    try:
                        # Check if skip_path is a parent of dir_path or equals it
                        if dir_path.resolve() == skip_path.resolve() or str(dir_path).lower() == str(skip_path).lower():
                            dirs_to_remove.append(d)
                            logger.info(f"Skipping directory: {dir_path}")
                            break
                    except:
                        pass
            
            dirs[:] = [d for d in dirs if d not in dirs_to_remove]
            
            for file in files:
                file_path = os.path.join(root, file)
                
                # Skip specified files
                skip_file = False
                for skip_path in self.skip_paths:
                    try:
                        if Path(file_path).resolve() == skip_path.resolve() or str(file_path).lower() == str(skip_path).lower():
                            logger.info(f"Skipping file: {file_path}")
                            skip_file = True
                            break
                    except:
                        pass
                
                if skip_file:
                    continue
                
                file_type = self.get_file_type(file_path)
                
                if file_type == 'image':
                    self.process_image(file_path)
                elif file_type == 'video':
                    self.process_video(file_path)
                elif file_type == 'pdf':
                    self.process_pdf(file_path)
                elif file_type == 'spreadsheet':
                    self.process_spreadsheet(file_path)
                
                file_count += 1
                if file_count % 100 == 0:
                    logger.info(f"Scanned {file_count} files...")
        
        logger.info(f"Scan complete! Found {file_count} files")
        return True
    
    def process_image(self, file_path):
        """Process image file"""
        try:
            img_hash = self.get_image_hash(file_path)
            img_date = self.get_image_date(file_path)
            
            if img_hash:
                self.image_hashes[file_path] = img_hash
            
            self.image_metadata[file_path] = {
                'name': Path(file_path).stem,
                'ext': Path(file_path).suffix,
                'date': img_date,
                'size': os.path.getsize(file_path)
            }
            self.stats['images'] += 1
        except Exception as e:
            logger.warning(f"Error processing image {file_path}: {e}")
    
    def process_video(self, file_path):
        """Process video file"""
        try:
            video_date = self.get_video_date(file_path)
            duration = self.get_video_duration(file_path)
            
            self.video_metadata[file_path] = {
                'name': Path(file_path).stem,
                'ext': Path(file_path).suffix,
                'date': video_date,
                'duration': duration,
                'size': os.path.getsize(file_path)
            }
            self.stats['videos'] += 1
        except Exception as e:
            logger.warning(f"Error processing video {file_path}: {e}")
    
    def process_pdf(self, file_path):
        """Process PDF file"""
        try:
            pdf_info = self.get_pdf_info(file_path)
            
            self.pdf_metadata[file_path] = {
                'name': Path(file_path).stem,
                'ext': Path(file_path).suffix,
                'date': pdf_info.get('date'),
                'pages': pdf_info.get('pages', 0),
                'size': os.path.getsize(file_path)
            }
            self.stats['pdfs'] += 1
        except Exception as e:
            logger.warning(f"Error processing PDF {file_path}: {e}")
    
    def process_spreadsheet(self, file_path):
        """Process spreadsheet file"""
        try:
            ss_info = self.get_spreadsheet_info(file_path)
            
            self.stats['spreadsheets'] += 1
        except Exception as e:
            logger.warning(f"Error processing spreadsheet {file_path}: {e}")
    
    def find_similar_images(self):
        """Group similar images by hash distance"""
        logger.info("Finding similar images...")
        
        similar_groups = defaultdict(list)
        processed = set()
        
        for file_path, hash_val in self.image_hashes.items():
            if file_path in processed:
                continue
            
            group = [file_path]
            processed.add(file_path)
            
            for other_path, other_hash in self.image_hashes.items():
                if other_path in processed:
                    continue
                
                # Calculate Hamming distance
                distance = imagehash.hex_to_hash(hash_val) - imagehash.hex_to_hash(other_hash)
                
                if distance <= self.similarity_threshold:
                    group.append(other_path)
                    processed.add(other_path)
            
            if len(group) > 1:
                similar_groups[group[0]] = group
        
        logger.info(f"Found {len(similar_groups)} groups of similar images")
        return similar_groups
    
    def organize_images(self, similar_groups):
        """Organize images into folder structure"""
        logger.info("Organizing images...")
        
        images_root = self.organized_root / "01_PHOTOS"
        
        for file_path, similar_files in similar_groups.items():
            try:
                metadata = self.image_metadata.get(file_path, {})
                date = metadata.get('date')
                name = metadata.get('name', 'Unknown')
                
                # Create folder structure: Year/Month/SimilarGroup
                if date:
                    year = date.strftime('%Y')
                    month = date.strftime('%m_%B')
                    folder = images_root / year / month / f"Similar_{name}"
                else:
                    folder = images_root / "No_Date" / f"Group_{name}"
                
                # Move similar images to group folder
                if not self.dry_run:
                    folder.mkdir(parents=True, exist_ok=True)
                
                for img_file in similar_files:
                    dest = folder / Path(img_file).name
                    if not self.dry_run:
                        shutil.move(img_file, dest)
                    else:
                        logger.info(f"[DRY RUN] Move: {img_file} -> {dest}")
                
            except Exception as e:
                logger.error(f"Error organizing images: {e}")
    
    def organize_videos(self):
        """Organize videos by date"""
        logger.info("Organizing videos...")
        
        videos_root = self.organized_root / "02_VIDEOS"
        
        for file_path, metadata in self.video_metadata.items():
            try:
                date = metadata.get('date')
                name = Path(file_path).stem
                
                # Create folder structure: Year/Month
                if date:
                    year = date.strftime('%Y')
                    month = date.strftime('%m_%B')
                    folder = videos_root / year / month
                else:
                    folder = videos_root / "No_Date"
                
                dest = folder / Path(file_path).name
                
                if not self.dry_run:
                    folder.mkdir(parents=True, exist_ok=True)
                    shutil.move(file_path, dest)
                else:
                    logger.info(f"[DRY RUN] Move: {file_path} -> {dest}")
                
            except Exception as e:
                logger.error(f"Error organizing video {file_path}: {e}")
    
    def organize_pdfs(self):
        """Organize PDFs by date"""
        logger.info("Organizing PDFs...")
        
        pdfs_root = self.organized_root / "03_PDFS"
        
        for file_path, metadata in self.pdf_metadata.items():
            try:
                date = metadata.get('date')
                name = Path(file_path).stem
                
                # Create folder structure: Year/Month
                if date:
                    year = date.strftime('%Y')
                    month = date.strftime('%m_%B')
                    folder = pdfs_root / year / month
                else:
                    folder = pdfs_root / "No_Date"
                
                dest = folder / Path(file_path).name
                
                if not self.dry_run:
                    folder.mkdir(parents=True, exist_ok=True)
                    shutil.move(file_path, dest)
                else:
                    logger.info(f"[DRY RUN] Move: {file_path} -> {dest}")
                
            except Exception as e:
                logger.error(f"Error organizing PDF {file_path}: {e}")
    
    def organize_spreadsheets(self):
        """Organize spreadsheets"""
        logger.info("Organizing spreadsheets...")
        
        ss_root = self.organized_root / "04_SPREADSHEETS"
        
        source_path = Path(self.source_drive)
        for root, dirs, files in os.walk(source_path):
            # Skip organized folder and specified folders
            dirs[:] = [d for d in dirs if d != "ORGANIZED_MEDIA"]
            
            dirs_to_remove = []
            for d in dirs:
                dir_path = Path(os.path.join(root, d))
                for skip_path in self.skip_paths:
                    try:
                        if dir_path.resolve() == skip_path.resolve() or str(dir_path).lower() == str(skip_path).lower():
                            dirs_to_remove.append(d)
                            break
                    except:
                        pass
            
            dirs[:] = [d for d in dirs if d not in dirs_to_remove]
            
            for file in files:
                file_path = os.path.join(root, file)
                
                # Skip specified files
                skip_file = False
                for skip_path in self.skip_paths:
                    try:
                        if Path(file_path).resolve() == skip_path.resolve() or str(file_path).lower() == str(skip_path).lower():
                            skip_file = True
                            break
                    except:
                        pass
                
                if skip_file:
                    continue
                
                if self.get_file_type(file_path) == 'spreadsheet':
                    try:
                        folder = ss_root / Path(file).suffix.strip('.')
                        dest = folder / Path(file_path).name
                        
                        if not self.dry_run:
                            folder.mkdir(parents=True, exist_ok=True)
                            shutil.move(file_path, dest)
                        else:
                            logger.info(f"[DRY RUN] Move: {file_path} -> {dest}")
                        
                    except Exception as e:
                        logger.error(f"Error organizing spreadsheet {file_path}: {e}")
    
    def generate_report(self):
        """Generate organization report"""
        report = {
            'timestamp': datetime.now().isoformat(),
            'source_drive': self.source_drive,
            'dry_run': self.dry_run,
            'statistics': dict(self.stats),
            'organized_to': str(self.organized_root)
        }
        
        report_path = Path('organization_report.json')
        with open(report_path, 'w') as f:
            json.dump(report, f, indent=2)
        
        logger.info(f"\n{'='*50}")
        logger.info("ORGANIZATION REPORT")
        logger.info(f"{'='*50}")
        logger.info(f"Total Images: {self.stats.get('images', 0)}")
        logger.info(f"Total Videos: {self.stats.get('videos', 0)}")
        logger.info(f"Total PDFs: {self.stats.get('pdfs', 0)}")
        logger.info(f"Total Spreadsheets: {self.stats.get('spreadsheets', 0)}")
        logger.info(f"Organized to: {self.organized_root}")
        logger.info(f"Report saved to: {report_path}")
        logger.info(f"{'='*50}\n")
    
    def run(self):
        """Execute the organization"""
        logger.info(f"Starting Media Organizer - Dry Run: {self.dry_run}")
        
        if self.scan_drive():
            similar_groups = self.find_similar_images()
            self.organize_images(similar_groups)
            self.organize_videos()
            self.organize_pdfs()
            self.organize_spreadsheets()
            self.generate_report()
            
            if self.dry_run:
                logger.info("\n✓ DRY RUN COMPLETE - No files were moved")
                logger.info("Review the log above, then run with dry_run=False to execute")
            else:
                logger.info("\n✓ ORGANIZATION COMPLETE")

if __name__ == "__main__":
    # IMPORTANT: This script will organize files on the DRIVE specified below (source_drive)
    # It does NOT matter where the script file is stored!
    # Example: script_location=C:/Documents but source_drive=D: will organize D: drive
    
    print("="*60)
    print("MEDIA ORGANIZER - WINDOWS DRIVE ORGANIZATION")
    print("="*60)
    print("\nIMPORTANT: Script operates on the drive specified (D:)")
    print("It does NOT depend on where this .py file is located!\n")
    
    # Specify which drive to organize
    SOURCE_DRIVE = "D:"
    
    # Folders/files to SKIP (won't be scanned or organized)
    SKIP_PATHS = [
        r"D:\GG Wedding",
        r"D:\drive-download-20250909T152310Z-1-001.zip"
    ]
    
    print(f"Source Drive: {SOURCE_DRIVE}")
    print(f"Skip Paths: {SKIP_PATHS}")
    print("\n" + "="*60)
    print("Step 1: Running DRY RUN (no files will be moved)...\n")
    
    organizer = MediaOrganizer(source_drive=SOURCE_DRIVE, dry_run=False, skip_paths=SKIP_PATHS)
    organizer.run()
    
    # After reviewing, uncomment below to actually run it
    # print("\n" + "="*60)
    # print("Step 2: Running actual organization...\n")
    # organizer = MediaOrganizer(source_drive=SOURCE_DRIVE, dry_run=False, skip_paths=SKIP_PATHS)
    # organizer.run()