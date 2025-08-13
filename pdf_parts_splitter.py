#!/usr/bin/env python3
import fitz  # PyMuPDF
import pytesseract
from PIL import Image
import pypdf
import io
import sys
import argparse
import os
import re
from itertools import chain
from collections import defaultdict

def extract_top_section_text(pdf_path, top_percentage=0.1, dpi=300):
    """Extract text from the top portion of each page in a PDF using OCR."""
    results = {}
    
    try:
        doc = fitz.open(pdf_path)
        print(f"Processing PDF: {pdf_path}")
        print(f"Total pages: {len(doc)}")
        print(f"Extracting text from top {top_percentage*100}% of each page")
        print("-" * 50)
        
        for page_num in range(len(doc)):
            page = doc[page_num]
            rect = page.rect
            page_width = rect.width
            page_height = rect.height
            
            crop_height = page_height * top_percentage
            crop_rect = fitz.Rect(0, 0, page_width, crop_height)
            
            mat = fitz.Matrix(dpi/72, dpi/72)
            pix = page.get_pixmap(matrix=mat, clip=crop_rect)
            
            img_data = pix.tobytes("png")
            img = Image.open(io.BytesIO(img_data))
            
            try:
                text = pytesseract.image_to_string(img, config='--psm 6')
                text = text.strip()
                results[page_num + 1] = text
                
                if text:
                    print(f"Page {page_num + 1}: {repr(text[:60])}{'...' if len(text) > 60 else ''}")
                
            except Exception as e:
                print(f"Page {page_num + 1}: OCR error - {e}")
                results[page_num + 1] = ""
        
        doc.close()
        
    except Exception as e:
        print(f"Error processing PDF: {e}")
        return {}
    
    return results

def classify_pages(text_results):
    """
    Classify each page based on instrument keywords found in the text.
    Returns a dictionary with page classifications.
    """
    # Define instrument patterns with priority (higher number = higher priority)
    instrument_patterns = {
        'score': {
            'patterns': [r'score', r'full\s*score', r'conductor'],
            'priority': 10
        },
        'cornets': {
            'patterns': [
                r'soprano.*cornet', r'solo\s*cornet', r'repiano', 
                r'cornet\s*1', r'1st\s*cornet', r'cornet\s*2', r'2nd\s*cornet', 
                r'cornet\s*3', r'3rd\s*cornet', r'principal\s*cornet', r'cornet'
            ],
            'priority': 8
        },
        'horns': {
            'patterns': [
                r'horn', r'french\s*horn', r'f\s*horn', r'tenor\s*horn',
                r'eb\s*horn', r'e♭\s*horn', r'flugel', r'flugelhorn',
                r'flugel\s*horn'
            ],
            'priority': 7
        },
        'euphbari': {
            'patterns': [
                r'euphonium', r'euph', r'baritone', r'bari', r'bb\s*baritone',
                r'b♭\s*baritone', r'bb\s*euphonium', r'b♭\s*euphonium'
            ],
            'priority': 6
        },
        'trombones': {
            'patterns': [
                r'trombone', r'1st\s*trombone', r'2nd\s*trombone', r'3rd\s*trombone',
                r'bass\s*trombone', r'tenor\s*trombone', r'tbn'
            ],
            'priority': 5
        },
        'tubas': {
            'patterns': [
                r'tuba', r'bb\s*tuba', r'b♭\s*tuba', r'eb\s*tuba', r'e♭\s*tuba',
                r'bass\s*tuba', r'string\s*bass', r'double\s*bass', r'bass'
            ],
            'priority': 4
        },
        'percussion': {
            'patterns': [
                r'percussion', r'perc', r'drums', r'timpani', r'timp',
                r'snare', r'bass\s*drum', r'cymbals', r'triangle'
            ],
            'priority': 3
        }
    }
    
    page_classifications = {}
    
    for page_num, text in text_results.items():
        if not text:
            page_classifications[page_num] = {'section': 'unknown', 'confidence': 0}
            continue
        
        text_lower = text.lower()
        best_match = {'section': 'unknown', 'priority': 0, 'confidence': 0}
        
        for section, info in instrument_patterns.items():
            for pattern in info['patterns']:
                matches = re.findall(pattern, text_lower, re.IGNORECASE)
                if matches:
                    confidence = len(matches) * info['priority']
                    if confidence > best_match['confidence']:
                        best_match = {
                            'section': section,
                            'priority': info['priority'],
                            'confidence': confidence,
                            'matched_pattern': pattern,
                            'matches': matches
                        }
        
        page_classifications[page_num] = best_match
        
        # Add red X for unknown pages
        if best_match['section'] == 'unknown':
            print(f"Page {page_num}: ❌ {best_match['section']} (confidence: {best_match['confidence']})")
        else:
            print(f"Page {page_num}: {best_match['section']} (confidence: {best_match['confidence']})")
            
        if best_match['section'] != 'unknown':
            print(f"  Matched: {best_match.get('matches', [])} with pattern '{best_match.get('matched_pattern', '')}'")
    
    return page_classifications

def determine_section_ranges(page_classifications):
    """
    Convert page classifications into continuous ranges for each section.
    """
    # Group pages by section
    section_pages = defaultdict(list)
    for page_num, classification in page_classifications.items():
        if classification['section'] != 'unknown':
            section_pages[classification['section']].append(page_num)
    
    # Sort pages for each section by page number
    for section in section_pages:
        section_pages[section].sort()
    
    print("\n" + "="*50)
    print("DETECTED SECTIONS")
    print("="*50)
    
    # Determine ranges
    section_ranges = {}
    for section in ['score', 'cornets', 'horns', 'euphbari', 'trombones', 'tubas', 'percussion']:
        pages = section_pages.get(section, [])
        if pages:
            # Find continuous ranges
            ranges = []
            start = pages[0]
            end = pages[0]
            
            for i in range(1, len(pages)):
                if pages[i] == end + 1:  # Continuous
                    end = pages[i]
                else:  # Gap found, start new range
                    ranges.append(range(start - 1, end))
                    start = pages[i]
                    end = pages[i]
            
            # Add final range
            ranges.append(range(start - 1, end))
            section_ranges[section] = ranges
            
            # Debug output
            print(f"{section.upper()}: pages {pages} -> ranges {[f'{r.start+1}-{r.stop}' for r in ranges]}")
            
        else:
            section_ranges[section] = []
            print(f"{section.upper()}: No pages detected")
    
    return section_ranges

def new_pdf_from_ranges(input_pdf_name, output_pdf_name, page_ranges):
    """Create a new PDF from multiple page ranges."""
    if not page_ranges:
        print(f"  Skipping {output_pdf_name} - no pages found")
        return False
    
    try:
        with open(input_pdf_name, 'rb') as pdf_file_object:
            pdf_reader = pypdf.PdfReader(pdf_file_object)
            pdf_writer = pypdf.PdfWriter()
            
            total_pages = 0
            added_pages = set()  # Track pages to prevent duplicates
            
            for page_range in page_ranges:
                for page_idx in page_range:
                    if 0 <= page_idx < len(pdf_reader.pages) and page_idx not in added_pages:
                        page_obj = pdf_reader.pages[page_idx]
                        
                        # Remove problematic annotations to prevent pypdf bugs
                        if "/Annots" in page_obj:
                            del page_obj["/Annots"]
                        
                        pdf_writer.add_page(page_obj)
                        added_pages.add(page_idx)
                        total_pages += 1
            
            if total_pages > 0:
                with open(output_pdf_name, 'wb') as new_file:
                    pdf_writer.write(new_file)
                print(f"  Created: {output_pdf_name} ({total_pages} pages)")
                return True
            else:
                print(f"  Skipping {output_pdf_name} - no valid pages")
                return False
        
    except Exception as e:
        print(f"  Error creating {output_pdf_name}: {e}")
        return False

def split_pdf_by_instruments(input_pdf, section_ranges, output_prefix=None):
    """Split the PDF into separate files for each instrument section."""
    if output_prefix is None:
        base_name = os.path.splitext(input_pdf)[0]
        output_prefix = base_name
    
    print("\n" + "="*50)
    print("CREATING SPLIT PDF FILES")
    print("="*50)
    
    created_files = []
    
    # Handle euphbari specially as it might need combined ranges
    section_order = ['score', 'cornets', 'horns', 'euphbari', 'trombones', 'tubas', 'percussion']
    
    for section in section_order:
        ranges = section_ranges.get(section, [])
        if ranges:
            if section == 'euphbari':
                # For euphbari, we might want to combine baritone and euphonium ranges
                output_pdf = f"{output_prefix}_{section}.pdf"
            else:
                output_pdf = f"{output_prefix}_{section}.pdf"
            
            success = new_pdf_from_ranges(input_pdf, output_pdf, ranges)
            if success:
                created_files.append(output_pdf)
    
    return created_files

def main():
    parser = argparse.ArgumentParser(description='Automatically split brass band PDF into instrument parts using OCR')
    parser.add_argument('input_pdf', help='Path to the input PDF file')
    parser.add_argument('--top-percent', type=float, default=0.1, 
                       help='Percentage of page height to process for OCR (default: 0.1 for 10%%)')
    parser.add_argument('--dpi', type=int, default=300, 
                       help='DPI for rendering pages (default: 300)')
    parser.add_argument('--output-prefix', type=str, 
                       help='Prefix for output files (default: input filename without extension)')
    parser.add_argument('--dry-run', action='store_true',
                       help='Show what would be done without creating files')
    
    args = parser.parse_args()
    
    # Check if input file exists
    if not os.path.exists(args.input_pdf):
        print(f"Error: Input file '{args.input_pdf}' not found")
        sys.exit(1)
    
    # Set output prefix
    if args.output_prefix is None:
        args.output_prefix = os.path.splitext(args.input_pdf)[0]
    
    print("BRASS BAND PDF AUTOMATIC SPLITTER")
    print("="*50)
    
    # Step 1: Extract text from PDF
    print("\nStep 1: Extracting text using OCR...")
    text_results = extract_top_section_text(args.input_pdf, args.top_percent, args.dpi)
    
    if not text_results:
        print("Error: Could not extract text from PDF")
        sys.exit(1)
    
    # Step 2: Classify pages
    print(f"\nStep 2: Classifying pages by instrument...")
    page_classifications = classify_pages(text_results)
    
    # Check for unknown pages
    unknown_pages = [page_num for page_num, classification in page_classifications.items() 
                    if classification['section'] == 'unknown']
    
    if unknown_pages:
        print(f"\n❌ ERROR: Found {len(unknown_pages)} unknown pages: {unknown_pages}")
        print("Some pages could not be classified. Try increasing --top-percent (e.g., --top-percent 0.15)")
        sys.exit(1)
    
    # Step 3: Determine section ranges
    section_ranges = determine_section_ranges(page_classifications)
    
    # Step 4: Split PDF (or show what would be done)
    if args.dry_run:
        print(f"\nDRY RUN - Would create the following files:")
        for section, ranges in section_ranges.items():
            if ranges:
                output_pdf = f"{args.output_prefix}_{section}.pdf"
                total_pages = sum(len(r) for r in ranges)
                print(f"  {output_pdf} ({total_pages} pages)")
    else:
        created_files = split_pdf_by_instruments(args.input_pdf, section_ranges, args.output_prefix)
        
        print(f"\n✅ SUCCESS! Created {len(created_files)} files:")
        for file in created_files:
            print(f"  📄 {file}")

if __name__ == "__main__":
    # Check if Tesseract is available
    try:
        pytesseract.get_tesseract_version()
    except Exception as e:
        print("Error: Tesseract OCR is not installed or not found in PATH")
        print("Please install Tesseract OCR:")
        print("  - Windows: Download from https://github.com/UB-Mannheim/tesseract/wiki")
        print("  - macOS: brew install tesseract")
        print("  - Linux: apt-get install tesseract-ocr")
        sys.exit(1)
    
    main()