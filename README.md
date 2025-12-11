# PhotoMDE - Photo Metadata Extractor

A comprehensive macOS application for extracting detailed metadata from image files and exporting to Excel format. Built for photographers, designers, publishers, and anyone needing to archive or analyse image collections.

## Overview

PhotoMDE extracts essential metadata from virtually any image format, including dimensions, resolution, colour profiles, and file specifications. The application uses multiple extraction methods to ensure accurate data retrieval, even when metadata is incomplete or inconsistent.

## Features

- **Universal format support**: Handles standard images (JPG, PNG, TIFF, BMP, GIF, WebP), RAW files (CR2, NEF, ARW, DNG, RAF, RW2, ORF), vector graphics (SVG, EPS, AI), PSDs, and PDFs
- **Multi-source extraction**: Combines data from EXIF tags, PIL/Pillow, macOS system metadata (mdls), and format-specific parsers
- **Intelligent fallbacks**: Automatically selects the best available extraction method for each file type
- **Print-ready calculations**: Calculates dimensions at 300 DPI and flags images under 10cm
- **Excel export**: Outputs comprehensive metadata reports in .xlsx format
- **Batch processing**: Process entire folders of images in a single operation

## Extracted Metadata

PhotoMDE extracts the following information for each image:

- **File Name**: Original filename with extension
- **Document Type**: Image format classification
- **File Size**: Size in megabytes
- **Image Size**: Pixel dimensions (width × height)
- **Original DPI**: Embedded resolution with source attribution
- **Colour Model**: RGB, RGBA, CMYK, Grayscale, or format-specific data
- **Dimensions at 300 DPI**: Print dimensions in centimetres
- **Under 10cm Flag**: True/False indicator for images smaller than 10cm at 300 DPI

## Technical Implementation

PhotoMDE employs sophisticated extraction logic:

### Standard Images
- Attempts EXIF metadata extraction first
- Falls back to PIL/Pillow for embedded DPI and colour information
- Uses macOS `mdls` for system-level metadata when available
- Validates and corrects unrealistic DPI values (fixes values <1 or >5000)

### RAW Files
- Uses `rawpy` library when available for sensor data
- Extracts raw dimensions and colour information
- Falls back to EXIF and system metadata when rawpy is unavailable

### PSD Files
- Custom binary parser for Photoshop resolution data
- Reads image resource blocks for accurate DPI
- Extracts colour mode and layer information
- Combines multiple sources for complete metadata

### Vector Files (SVG, EPS, AI)
- XML parsing for SVG geometry and viewBox data
- Unit conversion (cm, mm, in, pt, pc, px to pixels)
- macOS metadata integration for EPS/AI files
- Resolution-independent handling with print dimension estimates

### PDF Documents
- Uses `pypdf` for page geometry extraction
- Reports number of pages and first page dimensions
- Converts PostScript points to inches and centimetres
- Handles multi-page documents

## System Requirements

- **Operating System**: macOS 10.13 or later (any current and supported macOS version)
- **Python**: 3.11.14 (for development/building)
- **Minimum Hardware**: Intel i5, 4GB RAM, 100MB storage
- **Recommended Hardware**: Intel i9 or Apple Silicon (M1+), 8GB RAM, 100MB storage

## Building from Source

PhotoMDE is built using py2app for macOS distribution:

```bash
# Install dependencies
pip install -r requirements.txt

# Build standalone application
python setup.py py2app
```

### Optional Libraries

For enhanced functionality, install these optional dependencies:

- `exifread` - Enhanced EXIF tag extraction
- `imageio` - Additional image format support
- `rawpy` - RAW file demosaicing and processing
- `pypdf` - PDF geometry extraction

PhotoMDE gracefully degrades when optional libraries are unavailable, using built-in alternatives.

## Usage

1. **Launch PhotoMDE** - First launch may take up to a minute to initialise
2. **Select folder** - Click Browse and choose a folder containing images
3. **Start extraction** - Click Start Extraction and wait for processing to complete
4. **Save report** - Choose save location and filename for your Excel report
5. **Review data** - Open the generated .xlsx file to review extracted metadata

### Tips

- **Batch processing**: Place all images in a single folder for efficient processing
- **Performance**: Processing time varies with machine specifications and file count
- **Background operation**: PhotoMDE can run idle without affecting other applications

## Output Format

Excel spreadsheet with one row per image, containing all extracted metadata fields. Ideal for:

- Image asset management and cataloguing
- Print production workflows and pre-flight checks
- Digital archive documentation
- Client deliverable specifications
- Quality assurance and compliance verification

## License

Proprietary. All rights reserved.

## Support

For bug reports, feature requests, or technical issues, please contact the developer with:
- Your name and contact number
- Detailed description of the issue
- Screenshots if applicable

## Development

Built with Python 3.11.14 using:
- PIL/Pillow for image processing
- pandas for data manipulation
- tkinter for GUI
- py2app for macOS packaging

---

**PhotoMDE** - Professional metadata extraction for the modern creative workflow.