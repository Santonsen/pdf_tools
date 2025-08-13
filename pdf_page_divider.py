#!/usr/bin/env python3

import pypdf
import argparse
import os
import sys

def split_a3_to_a4(input_pdf_path, horizontal=False):
    # Generate output filename
    base_name = os.path.splitext(input_pdf_path)[0]
    output_pdf_path = f"{base_name}_split_a4.pdf"
    
    # Open and read the input PDF
    with open(input_pdf_path, 'rb') as input_file:
        reader = pypdf.PdfReader(input_file)
        writer = pypdf.PdfWriter()
        
        # Process each page
        for page_num, page in enumerate(reader.pages):
            # Get the original page dimensions
            original_width = float(page.mediabox.width)
            original_height = float(page.mediabox.height)
            
            if horizontal:
                # Split horizontally (top and bottom)
                half_height = original_height / 2
                
                # Create bottom half - get fresh copy of the page
                bottom_page = reader.pages[page_num]
                bottom_page.cropbox.lower_left = (0, 0)
                bottom_page.cropbox.upper_right = (original_width, half_height)
                
                # Create top half - get another fresh copy
                with open(input_pdf_path, 'rb') as temp_file:
                    temp_reader = pypdf.PdfReader(temp_file)
                    top_page = temp_reader.pages[page_num]
                    top_page.cropbox.lower_left = (0, half_height)
                    top_page.cropbox.upper_right = (original_width, original_height)
                
                # Add both pages to the output
                writer.add_page(bottom_page)
                writer.add_page(top_page)
            
            else:
                # Split vertically (left and right) - default behavior
                half_width = original_width / 2
                
                # Create left half (first page)
                left_page = pypdf.PageObject.create_blank_page(
                    width=half_width, 
                    height=original_height
                )
                # Copy content from original page, cropped to left half
                page_copy_left = pypdf.PageObject.create_blank_page(
                    width=original_width, 
                    height=original_height
                )
                page_copy_left.merge_page(page)
                page_copy_left.mediabox.upper_right = (half_width, original_height)
                page_copy_left.mediabox.lower_left = (0, 0)
                left_page.merge_page(page_copy_left)
                
                # Create right half (second page)
                right_page = pypdf.PageObject.create_blank_page(
                    width=half_width, 
                    height=original_height
                )
                # Copy content from original page, cropped to right half
                page_copy_right = pypdf.PageObject.create_blank_page(
                    width=original_width, 
                    height=original_height
                )
                page_copy_right.merge_page(page)
                page_copy_right.mediabox.lower_left = (half_width, 0)
                page_copy_right.mediabox.upper_right = (original_width, original_height)
                # Translate the content to start at x=0
                page_copy_right.add_transformation(pypdf.Transformation().translate(tx=-half_width, ty=0))
                right_page.merge_page(page_copy_right)
                
                # Add both pages to the output
                writer.add_page(left_page)
                writer.add_page(right_page)
    
        # Write the output PDF
        with open(output_pdf_path, 'wb') as output_file:
            writer.write(output_file)
    
    print(f"Successfully split PDF into: {output_pdf_path}")
    return output_pdf_path

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description='Split double A3 pages into A4 pages')
    parser.add_argument('input_pdf', help='Input PDF file path')
    parser.add_argument('--horizontal', action='store_true', 
                       help='Split horizontally (top/bottom) instead of vertically (left/right)')
    
    args = parser.parse_args()
    
    if not os.path.exists(args.input_pdf):
        print(f"Error: File '{args.input_pdf}' not found.")
        sys.exit(1)
    
    try:
        split_a3_to_a4(args.input_pdf, horizontal=args.horizontal)
    except Exception as e:
        print(f"Error processing PDF: {e}")
        sys.exit(1)