#!/usr/bin/env python3

# Use this to split into parts

import pypdf
from itertools import chain
import argparse
import logging

def parse_arguments():
    parser = argparse.ArgumentParser(description="Process a complete set of score and parts.")
    parser.add_argument("input_pdf", type=str, help="Path to the input PDF file.")
    parser.add_argument("ranges", type=int, nargs='+', help="Specify sections. The pdf needs to be in score order.\n0 0 16 28 35 45 48 55 60\nThis is an example where there is no score, then the order is\n cornets horns bari trombones euph tuba perc")
    parser.add_argument("--score", action='store_true',
                        help="Whether or not the file also contains the score")
    parser.add_argument("--dry-run", action='store_true',
                        help="If true the script won't create new files")
    return parser.parse_args()

def get_partnames(ranges, pdf_reader_object, include_score=False):
    """
    Take the human readable input of what page each section starts on.
    Figures out what the last page is.

    ranges should be either:
        Without --score (default):
        cornet start
        horn start
        baritone start
        trombone start
        euphonium start
        tuba start
        percussion start

        exemple:
            1 4 7 12 15 18 20
    """
    if not include_score:
        cornets_range = range(ranges[0]-1, ranges[1]-1)
        horns_range = range(ranges[1]-1, ranges[2]-1)
        baritone_range = range(ranges[2]-1, ranges[3]-1)
        trombone_range = range(ranges[3]-1, ranges[4]-1)
        euphonium_range = range(ranges[4]-1, ranges[5]-1)
        tuba_range = range(ranges[5]-1, ranges[6]-1)
        percussion_range = range(ranges[6]-1, len(pdf_reader_object.pages))

    if include_score:
        score_range      = range(ranges[0]-1, ranges[1]-1)                      
        cornets_range    = range(ranges[1]-1, ranges[2]-1)                      
        horns_range      = range(ranges[2]-1, ranges[3]-1)                      
        baritone_range   = range(ranges[3]-1, ranges[4]-1)                      
        trombone_range   = range(ranges[4]-1, ranges[5]-1)                      
        euphonium_range  = range(ranges[5]-1, ranges[6]-1)                      
        tuba_range       = range(ranges[6]-1, ranges[7]-1) 
        percussion_range = range(ranges[7]-1, len(pdf_reader_object.pages)) 

    partnames = {
        'cornets'    : cornets_range,
        'horns'      : horns_range,
        'euphbari'   : chain(baritone_range, euphonium_range),
        'trombones'  : trombone_range,
        'tubas'      : tuba_range,
        'percussion' : percussion_range
    }

    if include_score:
        partnames['score']  = score_range

    print(f"Using partnames: {partnames}")
    return partnames

def new_pdf_from_range(pdf_reader_object, output_pdf_name, page_range):

    # create a new empty pdf
    pdf_writer = pypdf.PdfWriter()

    for page in page_range:
        page_obj = pdf_reader_object.get_page(page)

        # add the page object to pdf writer
        pdf_writer.add_page(page_obj)

    # new pdf file object
    new_file = open(output_pdf_name, 'wb')

    # writing pages to new file
    pdf_writer.write(new_file)

    # closing the new pdf file object
    new_file.close()

def strip_annotations(input_path, output_path):
    reader = pypdf.PdfReader(input_path)
    writer = pypdf.PdfWriter()
    
    for page in reader.pages:
        # Remove annotations if they exist
        if '/Annots' in page:
            del page['/Annots']
        writer.add_page(page)
    
    with open(output_path, 'wb') as output_file:
        writer.write(output_file)

# Usage

def main():

    logging.getLogger("pypdf").setLevel(logging.ERROR)
    args = parse_arguments()

    print(f"Processingt PDF: {args.input_pdf}")
    print(f"Using section ranges: {args.ranges}")
    
    # strip out annotaions that cause issues with pypdf
    strip_annotations(args.input_pdf, args.input_pdf)

    # read the original file
    pdf_file_object = open(args.input_pdf, 'rb')

    # create a pdf Reader object
    pdf_reader_object = pypdf.PdfReader(pdf_file_object)
    
    # get the partnames based on the ranges supplied
    partnames = get_partnames(args.ranges, pdf_reader_object, args.score)

    if not args.dry_run:
        for part in partnames:
            output_pdf = args.input_pdf.replace('-parts-', f"-{part}-")
            print(output_pdf)
            new_pdf_from_range(pdf_reader_object, output_pdf, partnames[part])
    
    # closing the original pdf file object
    pdf_file_object.close()

if __name__ == "__main__":
    main()

